import base64
import io
import json
import os
import shutil
import tempfile
import zipfile
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from app_api.token_auth import generate_token
from app_doc import report_html2pdf
from app_doc.models import Project, Doc, ProjectCollaborator, DocShare, Tag, DocTag, Image, ImageGroup
from app_doc.report_utils import ReportPDF
from app_doc.utils import normalize_allowed_usernames, get_project_allowed_usernames, check_user_project_view_role
from app_doc.util_upload_img import MAX_URL_REDIRECTS, url_img_upload


class _FakeResponse:
    """requests.get 的假响应，用于模拟重定向与图片响应"""

    def __init__(self, status_code=200, headers=None, content=b''):
        self.status_code = status_code
        self.headers = headers or {}
        self.content = content

    def close(self):
        pass


class DocSortAuthTest(TestCase):
    """文档排序/发布接口的越权防护回归测试"""

    def setUp(self):
        self.api_client = APIClient()  # 用于 DRF 接口，force_authenticate 可绕过 CSRF 强校验
        self.attacker = User.objects.create_user('attacker', password='pwd')
        self.victim = User.objects.create_user('victim', password='pwd')
        self.colla = User.objects.create_user('colla', password='pwd')

        self.pro_victim = Project.objects.create(name='victim-pro', intro='', create_user=self.victim)
        self.pro_attacker = Project.objects.create(name='attacker-pro', intro='', create_user=self.attacker)

        self.victim_draft = Doc.objects.create(
            name='victim-draft', top_doc=self.pro_victim.id,
            create_user=self.victim, status=0,
        )
        self.my_doc = Doc.objects.create(
            name='my-doc', top_doc=self.pro_attacker.id,
            create_user=self.attacker, status=0,
        )
        ProjectCollaborator.objects.create(project=self.pro_attacker, user=self.colla, role=0)

    def test_put_rejects_foreign_doc(self):
        """越权发布他人草稿必须被拒绝，且文档数据保持不变"""
        self.api_client.force_authenticate(self.attacker)
        resp = self.api_client.put(
            '/api/import_local_doc/',
            data={'sort_data': json.dumps([{'id': self.victim_draft.id}])},
        )
        self.assertEqual(resp.json().get('code'), 5)
        self.victim_draft.refresh_from_db()
        self.assertEqual(self.victim_draft.status, 0)
        self.assertEqual(self.victim_draft.parent_doc, 0)

    def test_put_allows_own_imported_docs(self):
        """正常导入发布流程不受影响"""
        self.api_client.force_authenticate(self.attacker)
        resp = self.api_client.put(
            '/api/import_local_doc/',
            data={'sort_data': json.dumps([{'id': self.my_doc.id}])},
        )
        self.assertEqual(resp.json().get('code'), 0)
        self.my_doc.refresh_from_db()
        self.assertEqual(self.my_doc.status, 1)

    def test_put_rejects_mixed_project_docs(self):
        """同一请求里混入其它文集的文档必须整单拒绝"""
        self.api_client.force_authenticate(self.attacker)
        resp = self.api_client.put(
            '/api/import_local_doc/',
            data={'sort_data': json.dumps(
                [{'id': self.my_doc.id, 'children': [{'id': self.victim_draft.id}]}]
            )},
        )
        self.assertEqual(resp.json().get('code'), 5)
        self.my_doc.refresh_from_db()
        self.victim_draft.refresh_from_db()
        self.assertEqual(self.my_doc.status, 0)
        self.assertEqual(self.victim_draft.status, 0)

    def test_put_rejects_cycle_and_duplicate(self):
        """自引用/重复 ID 按参数错误处理，不写入脏数据"""
        self.api_client.force_authenticate(self.attacker)
        bad = json.dumps([{'id': self.my_doc.id, 'children': [{'id': self.my_doc.id}]}])
        resp = self.api_client.put('/api/import_local_doc/', data={'sort_data': bad})
        self.assertEqual(resp.json().get('code'), 5)
        self.my_doc.refresh_from_db()
        self.assertEqual(self.my_doc.parent_doc, 0)

    def test_manage_sort_rejects_foreign_doc(self):
        """用自己的文集 ID 夹带他人文档必须被拒绝"""
        self.client.force_login(self.attacker)
        resp = self.client.post(
            f'/manage_pro_doc_sort/{self.pro_attacker.id}/',
            data={'pid': self.pro_attacker.id, 'sort_data': json.dumps([{'id': self.victim_draft.id}])},
        )
        self.assertFalse(resp.json().get('status'))
        self.victim_draft.refresh_from_db()
        self.assertEqual(self.victim_draft.status, 0)
        self.assertEqual(self.victim_draft.parent_doc, 0)

    def test_manage_sort_allows_project_owner(self):
        """文集创建者整理自己的文档树仍然可用"""
        self.client.force_login(self.attacker)
        resp = self.client.post(
            f'/manage_pro_doc_sort/{self.pro_attacker.id}/',
            data={'pid': self.pro_attacker.id, 'sort_data': json.dumps([{'id': self.my_doc.id}])},
        )
        self.assertTrue(resp.json().get('status'))
        self.my_doc.refresh_from_db()
        self.assertEqual(self.my_doc.sort, 10)


class ImportLocalDocAuthTest(TestCase):
    """本地文档导入接口的目标文集权限回归测试"""

    def setUp(self):
        self.api_client = APIClient()
        self.attacker = User.objects.create_user('attacker', password='pwd')
        self.victim = User.objects.create_user('victim', password='pwd')
        self.colla = User.objects.create_user('colla', password='pwd')

        self.pro_victim = Project.objects.create(name='victim-pro', intro='', create_user=self.victim)
        self.pro_attacker = Project.objects.create(name='attacker-pro', intro='', create_user=self.attacker)
        ProjectCollaborator.objects.create(project=self.pro_victim, user=self.colla, role=0)

    def _import(self, project_id, name='Injected.md'):
        return self.api_client.post(
            '/api/import_local_doc/',
            data={
                'project': project_id,
                'editor_mode': 1,
                'local_doc': SimpleUploadedFile(name, b'# Injected', content_type='text/markdown'),
            },
            format='multipart',
        )

    def test_post_rejects_non_collaborator(self):
        """非文集创建者/协作者导入必须被拒绝，且不产生文档"""
        self.api_client.force_authenticate(self.attacker)
        resp = self._import(self.pro_victim.id)
        self.assertEqual(resp.json().get('code'), 2)
        self.assertFalse(Doc.objects.filter(top_doc=self.pro_victim.id).exists())

    def test_post_allows_project_owner(self):
        """文集创建者可以正常导入"""
        self.api_client.force_authenticate(self.victim)
        resp = self._import(self.pro_victim.id)
        self.assertEqual(resp.json().get('code'), 0)
        self.assertTrue(
            Doc.objects.filter(top_doc=self.pro_victim.id, create_user=self.victim).exists()
        )

    def test_post_allows_collaborator(self):
        """协作者（role=0）可以正常导入"""
        self.api_client.force_authenticate(self.colla)
        resp = self._import(self.pro_victim.id)
        self.assertEqual(resp.json().get('code'), 0)
        self.assertTrue(
            Doc.objects.filter(top_doc=self.pro_victim.id, create_user=self.colla).exists()
        )

    def test_post_rejects_nonexistent_project(self):
        """不存在的文集同样拒绝，不创建无归属文档"""
        self.api_client.force_authenticate(self.attacker)
        resp = self._import(999999)
        self.assertEqual(resp.json().get('code'), 2)
        self.assertFalse(Doc.objects.filter(top_doc=999999).exists())


class ProjectSpecifiedUsernameAuthTest(TestCase):
    """指定用户可见文集的用户名精确匹配回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.allowed = User.objects.create_user('joann', password='pwd')
        self.attacker = User.objects.create_user('ann', password='pwd')
        self.unrelated = User.objects.create_user('mallory', password='pwd')
        self.project = Project.objects.create(
            name='specified-pro', intro='', create_user=self.owner,
            role=2, role_value='joann',
        )
        self.doc = Doc.objects.create(
            name='secret-doc', top_doc=self.project.id, create_user=self.owner,
            status=1, content='confidential-body', pre_content='confidential-body',
        )

    def test_normalize_allowed_usernames(self):
        """写入口归一化：去空格、去空项、去重"""
        self.assertEqual(normalize_allowed_usernames(' joann ,, joann, ann '), ['joann', 'ann'])
        self.assertEqual(get_project_allowed_usernames(self.project), {'joann'})

    def test_view_role_helper_uses_exact_username(self):
        """权限 helper 只认可完整用户名，不做子串匹配"""
        self.assertTrue(check_user_project_view_role(self.allowed.id, self.project.id))
        self.assertTrue(check_user_project_view_role(self.owner.id, self.project.id))
        self.assertFalse(check_user_project_view_role(self.attacker.id, self.project.id))
        self.assertFalse(check_user_project_view_role(self.unrelated.id, self.project.id))

    def test_doc_view_denies_substring_username(self):
        """ann 不能读取仅授权 joann 的文档"""
        self.client.force_login(self.attacker)
        resp = self.client.get(f'/doc/{self.doc.id}/')
        self.assertTemplateUsed(resp, '404.html')

    def test_doc_view_allows_listed_username(self):
        """被授权用户 joann 可以正常阅读文档"""
        self.client.force_login(self.allowed)
        resp = self.client.get(f'/doc/{self.doc.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'confidential-body')

    def test_doc_view_denies_unrelated_and_anonymous(self):
        """无关用户和匿名访客均被拒绝"""
        self.client.force_login(self.unrelated)
        self.assertTemplateUsed(self.client.get(f'/doc/{self.doc.id}/'), '404.html')
        self.client.logout()
        self.assertTemplateUsed(self.client.get(f'/doc/{self.doc.id}/'), '404.html')

    def test_project_view_denies_substring_username(self):
        """ann 不能访问仅授权 joann 的文集页"""
        self.client.force_login(self.attacker)
        resp = self.client.get(f'/project/{self.project.id}/', HTTP_USER_AGENT='test')
        self.assertTemplateUsed(resp, '404.html')

    def test_project_list_hides_specified_project(self):
        """文集列表不会把受限文集展示给子串用户名用户"""
        self.client.force_login(self.attacker)
        resp = self.client.get('/', HTTP_USER_AGENT='test')
        self.assertNotContains(resp, 'specified-pro')

        self.client.force_login(self.allowed)
        resp = self.client.get('/', HTTP_USER_AGENT='test')
        self.assertContains(resp, 'specified-pro')


class ShareDocAuthTest(TestCase):
    """文档分享接口权限及状态过滤回归测试"""

    def setUp(self):
        self.victim = User.objects.create_user('victim', password='pwd')
        self.colla = User.objects.create_user('colla', password='pwd')
        self.project = Project.objects.create(
            name='private-pro', intro='', create_user=self.victim, role=1,
        )
        self.doc = Doc.objects.create(
            name='secret-doc', top_doc=self.project.id, create_user=self.victim,
            status=1, content='secret-content', pre_content='secret-content',
        )
        ProjectCollaborator.objects.create(project=self.project, user=self.colla, role=0)

    def test_low_role_collaborator_cannot_share_foreign_doc(self):
        """低权限协作者不能分享同文集内他人创建的文档"""
        self.client.force_login(self.colla)
        resp = self.client.post('/share_doc/', {'id': self.doc.id, 'share_type': 0})
        self.assertFalse(resp.json().get('status'))
        self.assertFalse(DocShare.objects.filter(doc=self.doc).exists())

    def test_creator_can_share_and_deleted_doc_is_hidden(self):
        """文档创建者可以分享；文档进入回收站后分享链接不可再读取"""
        self.client.force_login(self.victim)
        resp = self.client.post('/share_doc/', {'id': self.doc.id, 'share_type': 0})
        self.assertTrue(resp.json().get('status'))
        share_token = resp.json()['data']['doc']
        self.client.logout()

        resp = self.client.get('/share_doc/', {'token': share_token})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'secret-content')

        Doc.objects.filter(id=self.doc.id).update(status=3)
        resp = self.client.get('/share_doc/', {'token': share_token})
        self.assertTemplateUsed(resp, '404.html')
        self.assertNotContains(resp, 'secret-content')


class TagDocRole4AuthTest(TestCase):
    """登录可见文集的标签文档页访问控制回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.reader = User.objects.create_user('reader', password='pwd')
        self.project = Project.objects.create(
            name='login-only-pro', intro='', create_user=self.owner, role=4,
        )
        self.doc = Doc.objects.create(
            name='login-doc', top_doc=self.project.id, create_user=self.owner,
            status=1, content='login-only-secret', pre_content='login-only-secret',
        )
        self.tag = Tag.objects.create(name='tag', create_user=self.owner)
        DocTag.objects.create(tag=self.tag, doc=self.doc)

    def test_anonymous_cannot_read_tag_doc(self):
        """匿名用户通过标签文档页不能读取登录可见文集文档"""
        resp = self.client.get(f'/tag_doc/{self.tag.id}/{self.doc.id}/')
        self.assertTemplateUsed(resp, '404.html')
        self.assertNotContains(resp, 'login-only-secret')

    def test_logged_in_user_can_read_tag_doc(self):
        """登录用户可正常访问登录可见文集文档"""
        self.client.force_login(self.reader)
        resp = self.client.get(f'/tag_doc/{self.tag.id}/{self.doc.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'login-only-secret')


class TagPageXssTest(TestCase):
    """标签关系页标签名/文档标题存储型XSS回归测试"""

    PAYLOAD = '</script><img src=x onerror=alert(1)>'

    def setUp(self):
        self.attacker = User.objects.create_user('attacker', password='pwd')
        self.project = Project.objects.create(
            name='xss-pro', intro='', create_user=self.attacker, role=0,
        )
        self.bad_tag = Tag.objects.create(name=self.PAYLOAD, create_user=self.attacker)
        self.other_tag = Tag.objects.create(name='other', create_user=self.attacker)
        self.doc = Doc.objects.create(
            name='plain-doc', top_doc=self.project.id, create_user=self.attacker,
            status=1, content='body', pre_content='body',
        )
        DocTag.objects.create(tag=self.bad_tag, doc=self.doc)
        DocTag.objects.create(tag=self.other_tag, doc=self.doc)

    def test_tag_page_does_not_emit_raw_tag_name(self):
        """标签名中的HTML不会原样输出到页面"""
        resp = self.client.get(f'/tag_docs/{self.bad_tag.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, self.PAYLOAD)
        # 原始名字仍保留在JSON数据块中，只是被转义
        self.assertContains(resp, r'\u003C/script\u003E')

    def test_tag_page_escapes_doc_title_in_links(self):
        """文档标题（tag_links_list）中的HTML不会原样输出到页面"""
        bad_doc = Doc.objects.create(
            name=self.PAYLOAD, top_doc=self.project.id, create_user=self.attacker,
            status=1, content='body', pre_content='body',
        )
        DocTag.objects.create(tag=self.bad_tag, doc=bad_doc)
        DocTag.objects.create(tag=self.other_tag, doc=bad_doc)
        resp = self.client.get(f'/tag_docs/{self.bad_tag.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, self.PAYLOAD)

    def test_create_doc_skips_invalid_tag(self):
        """创建文档时跳过含HTML字符的标签名，合法标签正常保存"""
        self.client.force_login(self.attacker)
        resp = self.client.post('/create_doc/', {
            'project': self.project.id, 'doc_name': 'new-doc',
            'content': 'body', 'pre_content': 'body',
            'doc_tag': f'{self.PAYLOAD},normal',
        })
        self.assertTrue(resp.json().get('status'))
        # 仅剩setUp中直接入库的脏标签，未新增含HTML字符的标签
        self.assertEqual(Tag.objects.filter(name__contains='<').count(), 1)
        self.assertTrue(Tag.objects.filter(name='normal', create_user=self.attacker).exists())

    def test_modify_doc_keeps_legacy_invalid_tag(self):
        """修改文档时保留已挂载的旧标签（即使原名不合法），仅拦截新增的非法标签"""
        self.client.force_login(self.attacker)
        resp = self.client.post(f'/modify_doc/{self.doc.id}/', {
            'doc_id': self.doc.id, 'project': self.project.id, 'doc_name': 'plain-doc',
            'content': 'body', 'pre_content': 'body',
            'doc_tag': f'{self.PAYLOAD},other,{self.PAYLOAD}',
        })
        self.assertTrue(resp.json().get('status'))
        names = set(DocTag.objects.filter(doc=self.doc).values_list('tag__name', flat=True))
        self.assertEqual(names, {self.PAYLOAD, 'other'})
        self.assertEqual(Tag.objects.filter(name__contains='<').count(), 1)

    def test_manage_doc_tag_validate(self):
        """标签管理接口创建/改名均校验标签名"""
        self.client.force_login(self.attacker)
        resp = self.client.post('/manage_doc_tag/', {'types': 0, 'tag_name': '新标签'})
        self.assertTrue(resp.json().get('status'))
        self.assertTrue(Tag.objects.filter(name='新标签', create_user=self.attacker).exists())
        resp = self.client.post('/manage_doc_tag/', {'types': 0, 'tag_name': self.PAYLOAD})
        self.assertFalse(resp.json().get('status'))
        resp = self.client.post('/manage_doc_tag/', {
            'types': 1, 'tag_id': self.other_tag.id, 'tag_name': self.PAYLOAD,
        })
        self.assertFalse(resp.json().get('status'))
        self.other_tag.refresh_from_db()
        self.assertEqual(self.other_tag.name, 'other')


class SearchStatusFilterTest(TestCase):
    """全局搜索与文集内搜索仅返回已发布文档的回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.project = Project.objects.create(
            name='public-pro', intro='', create_user=self.owner, role=0,
        )
        self.published = Doc.objects.create(
            name='SEARCHMARK_PUBLISHED', top_doc=self.project.id, create_user=self.owner,
            status=1, content='SEARCHMARK body', pre_content='SEARCHMARK body',
        )
        self.draft = Doc.objects.create(
            name='SEARCHMARK_DRAFT', top_doc=self.project.id, create_user=self.owner,
            status=0, content='SEARCHMARK body', pre_content='SEARCHMARK body',
        )
        self.deleted = Doc.objects.create(
            name='SEARCHMARK_DELETED', top_doc=self.project.id, create_user=self.owner,
            status=3, content='SEARCHMARK body', pre_content='SEARCHMARK body',
        )

    def test_global_search_hides_draft_and_recycled_docs(self):
        resp = self.client.get('/search/', {'type': 'doc', 'kw': 'SEARCHMARK'})
        self.assertContains(resp, 'SEARCHMARK_PUBLISHED')
        self.assertNotContains(resp, 'SEARCHMARK_DRAFT')
        self.assertNotContains(resp, 'SEARCHMARK_DELETED')

    def test_project_search_hides_draft_and_recycled_docs(self):
        resp = self.client.get(
            f'/project/{self.project.id}/', {'kw': 'SEARCHMARK'}, HTTP_USER_AGENT='test',
        )
        self.assertContains(resp, 'SEARCHMARK_PUBLISHED')
        self.assertNotContains(resp, 'SEARCHMARK_DRAFT')
        self.assertNotContains(resp, 'SEARCHMARK_DELETED')

    def test_tag_search_hides_draft_and_recycled_docs(self):
        tag = Tag.objects.create(name='TAGMARK', create_user=self.owner)
        DocTag.objects.create(tag=tag, doc=self.published)
        DocTag.objects.create(tag=tag, doc=self.draft)
        resp = self.client.get('/search/', {'type': 'tag', 'kw': 'TAGMARK'})
        self.assertContains(resp, 'SEARCHMARK_PUBLISHED')
        self.assertNotContains(resp, 'SEARCHMARK_DRAFT')


class GetProDocRole4Test(TestCase):
    """获取文集文档接口对登录可见文集的访问控制回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.reader = User.objects.create_user('reader', password='pwd')
        self.project = Project.objects.create(
            name='login-only-pro', intro='', create_user=self.owner, role=4,
        )
        self.doc = Doc.objects.create(
            name='login-doc', top_doc=self.project.id, create_user=self.owner,
            status=1, content='login-only-secret', pre_content='login-only-secret',
        )

    def test_anonymous_cannot_get_project_docs(self):
        resp = self.client.post('/get_pro_doc/', {'pro_id': self.project.id})
        self.assertFalse(resp.json().get('status'))
        self.assertNotContains(resp, 'login-doc')

    def test_logged_in_user_can_get_project_docs(self):
        self.client.force_login(self.reader)
        resp = self.client.post('/get_pro_doc/', {'pro_id': self.project.id})
        self.assertTrue(resp.json().get('status'))
        self.assertIn('login-doc', json.dumps(resp.json(), ensure_ascii=False))


class MoveDocCascadeAuthTest(TestCase):
    """移动文档接口禁止级联移动或拆离他人子文档的回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.colla = User.objects.create_user('colla', password='pwd')
        self.project = Project.objects.create(
            name='source-pro', intro='', create_user=self.owner, role=0,
        )
        self.target = Project.objects.create(
            name='target-pro', intro='', create_user=self.owner, role=0,
        )
        ProjectCollaborator.objects.create(project=self.project, user=self.colla, role=0)
        ProjectCollaborator.objects.create(project=self.target, user=self.colla, role=0)
        self.root = Doc.objects.create(
            name='colla-root', top_doc=self.project.id, create_user=self.colla,
            status=1, parent_doc=0,
        )
        self.child = Doc.objects.create(
            name='owner-child', top_doc=self.project.id, create_user=self.owner,
            status=1, parent_doc=self.root.id,
        )

    def test_collaborator_cannot_cascade_move_foreign_child(self):
        """低权限协作者移动自己的根文档时不能带走他人创建的下级文档"""
        self.client.force_login(self.colla)
        resp = self.client.post('/move_doc/', {
            'doc_id': self.root.id, 'pro_id': self.target.id,
            'move_type': '2', 'parent_id': '0',
        })
        self.assertFalse(resp.json().get('status'))
        self.root.refresh_from_db()
        self.child.refresh_from_db()
        self.assertEqual(self.root.top_doc, self.project.id)
        self.assertEqual(self.child.top_doc, self.project.id)
        self.assertEqual(self.child.parent_doc, self.root.id)

    def test_collaborator_cannot_detach_foreign_children(self):
        """低权限协作者移动根文档时不能拆离他人创建的下级文档"""
        self.client.force_login(self.colla)
        resp = self.client.post('/move_doc/', {
            'doc_id': self.root.id, 'pro_id': self.target.id,
            'move_type': '1', 'parent_id': '0',
        })
        self.assertFalse(resp.json().get('status'))
        self.child.refresh_from_db()
        self.assertEqual(self.child.parent_doc, self.root.id)

    def test_project_owner_can_cascade_move(self):
        """文集创建者仍可级联移动包含他人子文档的文档树"""
        self.client.force_login(self.owner)
        resp = self.client.post('/move_doc/', {
            'doc_id': self.root.id, 'pro_id': self.target.id,
            'move_type': '2', 'parent_id': '0',
        })
        self.assertTrue(resp.json().get('status'))
        self.root.refresh_from_db()
        self.child.refresh_from_db()
        self.assertEqual(self.root.top_doc, self.target.id)
        self.assertEqual(self.child.top_doc, self.target.id)


class DocNodeApiProjectAuthTest(TestCase):
    """文档节点移动/结构更新接口忽略请求 pro_id 的回归测试"""

    def setUp(self):
        self.attacker = User.objects.create_user('attacker', password='pwd')
        self.victim = User.objects.create_user('victim', password='pwd')
        self.pro_attacker = Project.objects.create(
            name='attacker-pro', intro='', create_user=self.attacker,
        )
        self.pro_victim = Project.objects.create(
            name='victim-pro', intro='', create_user=self.victim,
        )
        self.my_doc = Doc.objects.create(
            name='my-doc', top_doc=self.pro_attacker.id, create_user=self.attacker,
            status=1, sort=1,
        )
        self.victim_doc1 = Doc.objects.create(
            name='victim-doc1', top_doc=self.pro_victim.id, create_user=self.victim,
            status=1, sort=1,
        )
        self.victim_doc2 = Doc.objects.create(
            name='victim-doc2', top_doc=self.pro_victim.id, create_user=self.victim,
            status=1, sort=2,
        )

    def test_move_node_ignores_foreign_project_id(self):
        """篡改 pro_id 不能打乱其它文集的文档排序"""
        api = APIClient()
        api.force_authenticate(self.attacker)
        resp = api.post('/api/move_doc_node/', {
            'id': self.my_doc.id, 'parent_id': 0, 'pro_id': self.pro_victim.id,
        }, format='json')
        self.assertEqual(resp.json().get('code'), 0)
        self.victim_doc1.refresh_from_db()
        self.victim_doc2.refresh_from_db()
        self.assertEqual(self.victim_doc1.sort, 1)
        self.assertEqual(self.victim_doc2.sort, 2)

    def test_structure_update_rejects_foreign_parent(self):
        """篡改 pro_id 不能把文档挂到其它文集的文档下"""
        api = APIClient()
        api.force_authenticate(self.attacker)
        resp = api.post('/api/doc_structure_update/', {
            'id': self.my_doc.id, 'parent_id': self.victim_doc1.id,
            'sort': 5, 'pro_id': self.pro_victim.id,
        }, format='json')
        self.assertEqual(resp.json().get('code'), 4)
        self.my_doc.refresh_from_db()
        self.victim_doc1.refresh_from_db()
        self.assertEqual(self.my_doc.parent_doc, 0)
        self.assertEqual(self.victim_doc1.parent_doc, 0)


class DocRecycleStatusTest(TestCase):
    """回收站操作仅允许处理回收站中文档的回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.project = Project.objects.create(
            name='pro', intro='', create_user=self.owner,
        )
        self.doc = Doc.objects.create(
            name='published-doc', top_doc=self.project.id, create_user=self.owner, status=1,
        )

    def test_restore_rejects_non_recycled_doc(self):
        self.client.force_login(self.owner)
        resp = self.client.post('/doc_recycle/', {'doc_id': self.doc.id, 'type': 'restore'})
        self.assertFalse(resp.json().get('status'))
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.status, 1)

    def test_delete_rejects_non_recycled_doc(self):
        self.client.force_login(self.owner)
        resp = self.client.post('/doc_recycle/', {'doc_id': self.doc.id, 'type': 'del'})
        self.assertFalse(resp.json().get('status'))
        self.assertTrue(Doc.objects.filter(id=self.doc.id).exists())


class UploadSecurityTest(TestCase):
    """图片上传路径穿越、分组越权及 SSRF 防护回归测试"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.media_root = os.path.join(self.temp_dir, 'media')
        self.override = override_settings(MEDIA_ROOT=self.media_root)
        self.override.enable()
        self.uploader = User.objects.create_user('uploader', password='pwd')
        self.victim = User.objects.create_user('victim', password='pwd')
        self.victim_group = ImageGroup.objects.create(user=self.victim, group_name='victim-group')

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_upload_rejects_path_traversal_dirname(self):
        self.client.force_login(self.uploader)
        resp = self.client.post('/upload_doc_img/', {
            'editormd-image-file': SimpleUploadedFile('test.png', b'pngdata', content_type='image/png'),
            'dirname': '../../outside',
            'group_id': 0,
        })
        self.assertEqual(resp.json().get('success'), 0)
        self.assertFalse(os.path.exists(os.path.join(self.temp_dir, 'outside')))

    def test_upload_ignores_foreign_image_group(self):
        self.client.force_login(self.uploader)
        resp = self.client.post('/upload_doc_img/', {
            'manage_upload': SimpleUploadedFile('test.png', b'pngdata', content_type='image/png'),
            'dirname': 'image',
            'group_id': self.victim_group.id,
        })
        self.assertEqual(resp.json().get('success'), 1)
        image = Image.objects.filter(user=self.uploader).first()
        self.assertIsNotNone(image)
        self.assertIsNone(image.group)

    def test_url_upload_rejects_internal_address(self):
        self.client.force_login(self.uploader)
        with patch('app_doc.util_upload_img.requests.get') as mocked_get:
            resp = self.client.post('/upload_ice_img/', {
                'iceEditor-img': 'http://127.0.0.1/evil.png',
                'upload_type': '',
                'dirname': 'image',
            })
            mocked_get.assert_not_called()
        self.assertIn('无效', json.dumps(resp.json(), ensure_ascii=False))

    def test_url_upload_does_not_follow_redirect_to_internal_address(self):
        self.client.force_login(self.uploader)
        redirect_resp = _FakeResponse(302, {'Location': 'http://169.254.169.254/latest/meta-data/'})
        with patch('app_doc.util_upload_img.requests.get', return_value=redirect_resp) as mocked_get:
            resp = self.client.post('/upload_ice_img/', {
                'iceEditor-img': 'http://1.1.1.1/x.png',
                'upload_type': '',
                'dirname': 'image',
            })
            # 只请求了攻击者控制的公网地址，内网目标没有被请求
            self.assertEqual(mocked_get.call_count, 1)
            self.assertEqual(mocked_get.call_args[0][0], 'http://1.1.1.1/x.png')
            self.assertFalse(mocked_get.call_args[1].get('allow_redirects', True))
        self.assertIn('无效', json.dumps(resp.json(), ensure_ascii=False))
        self.assertEqual(Image.objects.count(), 0)

    def test_url_upload_follows_public_redirect_after_revalidation(self):
        self.client.force_login(self.uploader)
        redirect_resp = _FakeResponse(302, {'Location': '/y.png'})
        image_resp = _FakeResponse(200, {'Content-Type': 'image/png'}, b'pngdata')
        with patch('app_doc.util_upload_img.requests.get',
                   side_effect=[redirect_resp, image_resp]) as mocked_get:
            resp = self.client.post('/upload_ice_img/', {
                'iceEditor-img': 'http://1.1.1.1/x.png',
                'upload_type': '',
                'dirname': 'image',
            })
            self.assertEqual(mocked_get.call_count, 2)
            # 相对地址重定向被解析为绝对地址后再请求
            self.assertEqual(mocked_get.call_args_list[1][0][0], 'http://1.1.1.1/y.png')
        self.assertEqual(resp.json().get('error'), 0)
        self.assertEqual(Image.objects.count(), 1)

    def test_url_upload_rejects_redirect_loop(self):
        self.client.force_login(self.uploader)
        redirect_resp = _FakeResponse(302, {'Location': 'http://1.1.1.1/loop.png'})
        with patch('app_doc.util_upload_img.requests.get', return_value=redirect_resp) as mocked_get:
            resp = self.client.post('/upload_ice_img/', {
                'iceEditor-img': 'http://1.1.1.1/x.png',
                'upload_type': '',
                'dirname': 'image',
            })
            self.assertEqual(mocked_get.call_count, MAX_URL_REDIRECTS + 1)
        self.assertIn('无效', json.dumps(resp.json(), ensure_ascii=False))

    def test_url_upload_redirect_to_internal_address_rejected_via_url_img_upload(self):
        with patch('app_doc.util_upload_img.requests.get',
                   return_value=_FakeResponse(302, {'Location': 'http://127.0.0.1:6379/'})) as mocked_get:
            result = url_img_upload('http://1.1.1.1/x.png', '', self.uploader)
            self.assertEqual(mocked_get.call_count, 1)
            self.assertFalse(mocked_get.call_args[1].get('allow_redirects', True))
        self.assertEqual(result.get('code'), 1)
        self.assertEqual(Image.objects.count(), 0)


class ParentDocCrossProjectTest(TestCase):
    """创建/修改文档时禁止将 parent_doc 指向其它文集文档的回归测试"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='pwd')
        self.project = Project.objects.create(name='pro-a', intro='', create_user=self.owner)
        self.other_project = Project.objects.create(name='pro-b', intro='', create_user=self.owner)
        self.own_doc = Doc.objects.create(
            name='own-doc', top_doc=self.project.id, create_user=self.owner,
            status=1, content='own-content', pre_content='own-content',
        )
        self.foreign_doc = Doc.objects.create(
            name='foreign-doc', top_doc=self.other_project.id, create_user=self.owner,
            status=1, content='foreign-content', pre_content='foreign-content',
        )
        _, self.raw_token = generate_token(self.owner, scopes=['doc:write'])

    def test_web_create_rejects_foreign_parent(self):
        self.client.force_login(self.owner)
        resp = self.client.post('/create_doc/', {
            'project': self.project.id, 'doc_name': 'injected',
            'parent_doc': self.foreign_doc.id, 'content': 'x', 'pre_content': 'x',
            'sort': '10', 'editor_mode': 1, 'status': 1,
        })
        self.assertFalse(resp.json().get('status'))
        self.assertFalse(Doc.objects.filter(name='injected').exists())

    def test_web_modify_rejects_foreign_parent(self):
        self.client.force_login(self.owner)
        resp = self.client.post(f'/modify_doc/{self.own_doc.id}/', {
            'doc_id': self.own_doc.id, 'project': self.project.id,
            'parent_doc': self.foreign_doc.id, 'doc_name': 'changed',
            'content': 'changed', 'pre_content': 'changed',
            'sort': '10', 'editor_mode': 1, 'status': 1,
        })
        self.assertFalse(resp.json().get('status'))
        self.own_doc.refresh_from_db()
        self.assertEqual(self.own_doc.parent_doc, 0)

    def test_api_create_rejects_foreign_parent(self):
        resp = self.client.post(
            '/api/create_doc/',
            data=json.dumps({
                'pid': self.project.id, 'title': 'injected',
                'doc': 'x', 'parent_doc': self.foreign_doc.id, 'editor_mode': 1,
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Bearer ' + self.raw_token,
        )
        self.assertFalse(resp.json().get('status'))
        self.assertFalse(Doc.objects.filter(name='injected').exists())

    def test_api_modify_rejects_foreign_parent(self):
        resp = self.client.post(
            '/api/modify_doc/',
            data=json.dumps({
                'pid': self.project.id, 'did': self.own_doc.id,
                'title': 'changed', 'doc': 'changed',
                'parent_doc': self.foreign_doc.id,
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Bearer ' + self.raw_token,
        )
        self.assertFalse(resp.json().get('status'))
        self.own_doc.refresh_from_db()
        self.assertEqual(self.own_doc.parent_doc, 0)


class ReportPDFExportSecurityTest(TestCase):
    """文集PDF导出回归测试：导出页禁用内嵌框架、导出浏览器禁止联网、临时文件清理"""

    def setUp(self):
        self.user = User.objects.create_user('exporter', password='pwd')
        self.project = Project.objects.create(name='export-pro', intro='', create_user=self.user)

    def test_export_template_scrubs_frames_in_inert_document(self):
        """导出页须先在惰性文档中剔除 iframe 等内嵌框架，再把结果写入页面"""
        pdf = ReportPDF(project_id=self.project.id, user_id=self.user.id)
        page = pdf.editormd_html_str.format(
            title='export-pro',
            pre_content='&lt;iframe src="../../config/secret.ini"&gt;&lt;/iframe&gt;',
            project_name='export-pro',
            author='exporter',
            create_time='2026-12-22',
            generated_by='generated',
            author_label='author:',
            date_label='date:',
        )
        # 先在 DOMParser 惰性文档里清洗
        self.assertIn('new DOMParser().parseFromString(exportRawHtml, "text/html")', page)
        self.assertIn('querySelectorAll("iframe, frame, frameset, object, embed, applet")', page)
        # 不能再把 getHtml 结果直接写入页面（原漏洞点：传 id:'content' 直接 innerHTML）
        self.assertNotIn("id:'content'", page)
        # 清理后接管 #content，保证代码高亮、图表等后处理仍作用在正文上
        self.assertIn('exportContent.innerHTML = exportDoc.body.innerHTML;', page)
        self.assertIn('marked.el = exportContent;', page)
        self.assertTrue(page.rstrip().endswith('</html>'))

    @override_settings(CHROMIUM_DRIVER_PATH=None)
    def test_export_browser_loads_page_without_proxy(self):
        """导出浏览器不加代理限制（外链图片可加载），且仍以 file:// 加载导出页"""
        captured = {}

        class FakeExecutor:
            _url = 'http://fake-chromedriver'

            def _request(self, method, url, body=None):
                return {'value': {'data': base64.b64encode(b'%PDF-FAKE').decode()}}

        class FakeDriver:
            session_id = 'fake-session'

            def __init__(self, options=None):
                self.command_executor = FakeExecutor()
                self.options = options
                self.visited = None

            def get(self, path):
                self.visited = path

            def execute_script(self, script):
                return 0

            def quit(self):
                pass

        def fake_chrome(*args, **kwargs):
            driver = FakeDriver(kwargs.get('options'))
            captured['driver'] = driver
            return driver

        target_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, target_dir, True)
        target = os.path.join(target_dir, 'out.pdf')

        with patch.object(report_html2pdf.webdriver, 'Chrome', side_effect=fake_chrome):
            report_html2pdf.convert('file:///tmp/export.html', target, timeout=0)

        driver = captured['driver']
        self.assertFalse(any(a.startswith('--proxy-server') for a in driver.options.arguments))
        self.assertEqual(driver.visited, 'file:///tmp/export.html')
        with open(target, 'rb') as f:
            self.assertEqual(f.read(), b'%PDF-FAKE')

    def test_work_removes_temp_html_when_convert_fails(self):
        """转换失败时临时HTML也要删除，不能在 media 目录残留"""
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)

        with override_settings(MEDIA_ROOT=media_root):
            with patch('app_doc.report_utils.convert', side_effect=RuntimeError('boom')):
                result = ReportPDF(project_id=self.project.id, user_id=self.user.id).work()

        self.assertFalse(result)
        report_folder = os.path.join(media_root, 'report_pdf')
        self.assertEqual([n for n in os.listdir(report_folder) if n.endswith('.html')], [])

    def test_work_keeps_pdf_and_removes_temp_html(self):
        """转换成功时返回PDF路径，且不残留临时HTML"""
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)

        def fake_convert(source, target):
            with open(target, 'wb') as f:
                f.write(b'%PDF-FAKE')

        with override_settings(MEDIA_ROOT=media_root):
            with patch('app_doc.report_utils.convert', side_effect=fake_convert):
                pdf_path = ReportPDF(project_id=self.project.id, user_id=self.user.id).work()

        self.assertTrue(pdf_path and os.path.exists(pdf_path))
        report_folder = os.path.join(media_root, 'report_pdf')
        self.assertEqual([n for n in os.listdir(report_folder) if n.endswith('.html')], [])
        self.assertEqual(len([n for n in os.listdir(report_folder) if n.endswith('.pdf')]), 1)


class ImportWordProjectTest(TestCase):
    """导入Word文档为文集：包含外部媒体引用的文档要给出拒绝提示，而不是抛出500"""

    def setUp(self):
        self.user = User.objects.create_user('word-user', password='pwd')
        self.client.force_login(self.user)

    def test_docx_with_external_image_is_rejected(self):
        rels = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" TargetMode="External" Target="http://example.com/a.png" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"/>'
            '</Relationships>'
        )
        docx = io.BytesIO()
        with zipfile.ZipFile(docx, 'w') as docx_zip:
            docx_zip.writestr('word/_rels/document.xml.rels', rels)

        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, True)
        with override_settings(MEDIA_ROOT=media_root):
            resp = self.client.post('/import/word/project/', {
                'docx': SimpleUploadedFile('external.docx', docx.getvalue()),
            })

        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()['status'])
        self.assertIn('外部资源引用', resp.json()['data'])
        self.assertFalse(Project.objects.filter(name='external').exists())
        # 被拒绝的临时文件不能残留
        leftovers = [n for _, _, files in os.walk(media_root) for n in files]
        self.assertEqual(leftovers, [])
