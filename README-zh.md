<h1 align="center">觅思文档开源版</h1>

<p align="center">开源知识库系统，面向个人与中小团队，支持私有化部署、团队协作、文档发布与 AI 知识库问答。</p>

<p align="center">
<a href="./README-zh.md">中文介绍</a> |
<a href="./README.md">English Description</a> 
</p>


<p align="center">
<a href='https://gitee.com/zmister/MrDoc/stargazers'><img src='https://gitee.com/zmister/MrDoc/badge/star.svg?theme=gvp' alt='star'></img></a>
<a href='https://github.com/zmister2016/MrDoc/stargazers'><img alt="GitHub Repo stars" src="https://img.shields.io/github/stars/zmister2016/MrDoc?style=flat&logo=github"></a>
<a href='https://atomgit.com/zmister/MrDoc/stargazers'><img src='https://atomgit.com/zmister/MrDoc/star/badge.svg' alt='star'></img></a>
<img src="https://img.shields.io/badge/MrDoc-v1.1.2-brightgreen.svg" title="MrDoc" />
<img src="https://img.shields.io/badge/MrDocPro-v1.7.2-brightgreen.svg" title="MrDoc专业版" />
<img src="https://img.shields.io/badge/Python-3.9+-blue.svg" title="Python" />
<img src="https://img.shields.io/badge/Django-v4.2-important.svg" title="Django" />
<a href="https://hellogithub.com/repository/6494f041e00d4b8481ed1114a0bd33c1" target="_blank"><img src="https://api.hellogithub.com/v1/widgets/recommend.svg?rid=6494f041e00d4b8481ed1114a0bd33c1&claim_uid=3IU9mFeOVT0cXyw&theme=small" alt="Featured｜HelloGitHub" /></a>
</p>

<p align="center">
<a href="https://mrdoc.io">English</a> | 
<a href="https://mrdoc.pro">官网</a> | 
<a href="http://mrdoc.zmister.com/">演示站点</a> |
<a href="https://mrdoc.pro/p/deploy/">安装手册</a> | 
<a href="https://mrdoc.pro/p/user-guide/">使用手册</a> |
<a href="https://mrdoc.pro/p/example/">文档效果</a>
</p>

<p align="center">源码：<a href="https://gitee.com/zmister/MrDoc">Gitee</a> | 
<a href="https://github.com/zmister2016/MrDoc">GitHub</a> |
<a href="https://atomgit.com/zmister/MrDoc">AtomGit</a>
</p>

## 简介

MrDoc（觅思文档）是一款开源知识库系统，面向重视数据自主的个人与中小团队。

你可以使用 MrDoc 建立个人知识库或团队 Wiki，编写和组织文档，沉淀技术资料、项目经验与产品手册，并将知识库中的内容发布为在线文档站点。结合 AI 知识库问答，还可以基于已有文档检索和获取知识。

MrDoc 支持私有化部署，让知识库运行在你自己的服务器或指定环境中，由你自主管理文档与相关数据。

```
知识生产 → 文档沉淀 → 知识组织 → AI 应用 → 知识分享 → 持续迭代
```

如果你熟悉语雀，可以把 MrDoc 理解为一套支持自行部署的知识库系统：不按协作者人数收取软件使用费，既能用于个人知识沉淀，也能用于团队知识协作与文档发布。

支持 Web、浏览器扩展、桌面客户端、移动客户端及 Obsidian 同步插件，可用于个人知识库、团队知识库、产品文档等场景。

MrDoc 目前提供以下客户端及扩展：

- 🌐Web端：开源版、专业版，[版本对比](https://mrdoc.pro/doc/3441/)
- 💻浏览器扩展：主要用于网页剪藏、速记和AI知识库问答，支持 Chromium 系列浏览器、Firefox 浏览器，[下载地址](https://gitee.com/zmister/mrdoc-webclipper)/[Chrome应用商店](https://chromewebstore.google.com/detail/mrdoc-%E9%80%9F%E8%AE%B0/aenkcglddghpaemlhefmhkdnhfceflcj)/[Edge应用商店](https://microsoftedge.microsoft.com/addons/detail/dihimgafbjljdfanobikhnolpmjjhpic)/[Firefox扩展商店](https://addons.mozilla.org/zh-CN/firefox/addon/mrdoc-webclipper/)
- 🗔桌面客户端：主要用于文档编辑和文档导入，支持 Windows、macOS、Linux，[下载地址](https://mrdoc.pro/d/mrdoc-desktop-releases/)
- 📱移动客户端：主要用于个人知识库查看、文档编辑和AI知识库问答，支持 Android、iOS，[下载地址](https://mrdoc.pro/d/mobile-app-releases/)
- Obsidian 同步插件：主要用于Obsidian文档和MrDoc 文档之间的双向同步 [使用教程](https://mrdoc.pro/doc/45650/)
- 微信小程序：用于OEM客户，品牌定制构建团队自己的对外知识库，支持文档查看、分享和AI知识库问答。

## 适用场景

MrDoc 适用于个人、团队和组织的知识管理与文档协作场景，已被诸多个人用户、中小团队、企业、科研机构及组织用于知识管理和文档协作。

### 👤 个人知识管理

- 个人笔记与知识库
- 学习资料整理
- 技术文档沉淀
- 个人 Wiki

### 🏢 企业与团队知识管理

- 企业内部知识库
- 产品说明文档
- 技术研发文档
- 项目协作文档
- 员工培训资料
- 客户服务知识库

### 🔬 科研机构与实验室

- 科研项目资料管理
- 实验记录整理
- 研究成果沉淀
- 课题组内部知识共享

### 🏛️ 政府及公共机构

- 部门内部知识库
- 工作流程文档
- 业务资料管理
- 工作经验沉淀

### 🎓 教育机构

- 教学资料管理
- 课程文档共享
- 学术团队协作

### 🌐 产品与内容发布

- 产品文档站
- 在线帮助中心
- 开源项目文档
- 技术博客

## 功能概览

### 文档与知识管理

| 能力   | 详情                                                                                         |
| ---- | ------------------------------------------------------------------------------------------ |
| 文档编辑 | 支持 Markdown、富文本、表格文档，以及 Editor.md、Vditor、iceEditor 等编辑器；支持图片、附件、公式、音视频、思维导图、流程图、ECharts 图表 |
| 文档管理 | 支持文档层级、排序、标签、模板、历史版本及回收站                                                                   |
| 文集管理 | 支持文集创建、排序、导出、转让及协作成员管理                                                                     |
| 权限控制 | 支持公开、私密、指定用户及访问码等多种访问权限                                                                    |

### AI 能力

| 能力     | 详情                            |
| ------ |-------------------------------|
| AI 知识库 | 基于文档内容和权限进行 AI 问答，快速检索和理解知识   |
| AI 写作  | 支持 AI 文档写作、续写及文本润色            |
| AI 接口  | 支持通过 Token API 接入 AI 能力及第三方应用 |

**内置 RAG 智能问答是 MrDoc 的基础能力，开源版与专业版均支持，无需额外外挂 AI 知识库。**

### 阅读与发布

| 能力   | 详情                              |
| ---- | ------------------------------- |
| 文档阅读 | 两栏式阅读布局、三级目录、字体设置及日间/夜间模式，适配移动端 |
| 内容搜索 | 支持文档全文搜索及标签关系网络                 |
| 内容分享 | 支持文档分享码、收藏及 Markdown 下载         |
| 文集发布 | 支持 PDF、EPUB 生成下载及文集导出           |

### SEO 与 GEO

| 能力     | 详情                                              |
| ------ | ----------------------------------------------- |
| SEO 优化 | 支持搜索引擎收录优化、robots.txt、Canonical 及 JSON-LD 结构化数据 |
| GEO 优化 | 支持 llms.txt 等机制，为 AI 搜索及大语言模型提供网站内容入口          |

### 管理与部署

| 能力    | 详情                               |
| ----- |----------------------------------|
| 站点管理  | 提供用户、文集、文档、图片、附件及站点配置等统一管理能力     |
| 访问控制  | 支持注册邀请码、登录验证码、禁止注册及强制登录          |
| API   | 提供 Token API，支持通过 API 编辑、获取和搜索文档 |
| 私有化部署 | 支持个人电脑、NAS、服务器及企业内网部署，数据由用户自行掌控  |

完整更新记录详见：[CHANGES.md](./CHANGES.md)

除此之外，专业版在此基础上还支持附件预览、思维导图 / Office 文档 / 手绘图 / Drawio 图表等更多文档类型、品牌信息自定义，以及企业微信、钉钉、OIDC、LDAP 第三方登录对接、OnlyOffice 在线 Office 对接、第三方存储接入和更细粒度的权限控制（详见 [开源版与专业版对比](https://mrdoc.pro/doc/3441/)）。

开源版与专业版对比 - [https://mrdoc.pro/doc/3441/](https://mrdoc.pro/doc/3441/)

## 演示站点

开源版：[https://demo.mrdoc.pro](https://demo.mrdoc.pro)  专业版：[https://mrdoc.pro](https://mrdoc.pro)

用户名：test1  密码：123456

## Docker Compose 一键部署

### 1、部署
```
git clone https://gitee.com/zmister/mrdoc-install.git && cd mrdoc-install && chmod +x docker-install.sh && ./docker-install.sh
```

### 2、更新

如果有版本更新，直接在觅思文档项目目录下运行`docker-update.sh`脚本即可完成更新。

## Railway 一键部署

[![Deploy on Railway](https://railway.com/button.svg)](https://railway.com/deploy/mrdoc)

使用官方 `zmister/mrdoc` 镜像部署，SQLite 数据库、附件、备份和搜索索引保存在 `/data` 持久化卷中。每次部署都会自动生成 Django 密钥和管理员密码（服务变量 `DJANGO_SUPERUSER_PASSWORD`，用户名 `admin`），并默认关闭开放注册。

## Simafri 托管 VPS 部署

[![Self-host on Simafri](https://www.simafri.com/assets/img/self-host-on-simafri.svg)](https://www.simafri.com/en/guides/self-host-mrdoc/)

在托管 VPS 上部署的分步指南（英文）：使用官方 `zmister/mrdoc` 镜像和固定到发布标签的代码，通过 Docker Compose 运行；在站点对外开放前创建管理员并关闭开放注册，为 Caddy 反向代理下的 HTTPS 配置 `[csrf_origin]`，并包含 `config/db.sqlite3`、`config/secret.ini` 和 `media` 的备份，以及按标签升级。

## Windows 部署面板

没有 Linux 服务器、没有专门的技术人员，也可以在 Windows 上搭建自己的 MrDoc AI知识库。

可视化操作界面，无需额外安装任何环境和依赖，无需输入任何命令，支持 runserver/Waitress 模式运行，提供生产级部署能力。

使用文档：https://mrdoc.pro/d/windows-deploy-panel/
下载地址及更新动态：https://mrdoc.pro/d/windows-panel-log/

### 更多部署方式

详见部署文档：https://mrdoc.pro/doc/1362/

## 部署工具

- [Docker 官方镜像](https://hub.docker.com/r/zmister/mrdoc)
- [Docker Compose 一键部署](https://mrdoc.pro/doc/45758/)
- [Docker镜像 By jonnyan404 ](https://registry.hub.docker.com/r/jonnyan404/mrdoc-nginx)
- [~~Linux 一键部署脚本 By jonnyan404~~](https://gitee.com/jonnyan404/oh-my-mrdoc)
- [Windows 部署面板](https://mrdoc.pro/d/windows-deploy-panel/)
- [VirtualBox/VmWare 虚拟机镜像 By 无名](https://gitee.com/nicktf/tinycore-mrdoc)

## 文档导入工具
- [觅思文档桌面客户端](https://mrdoc.pro/doc/4031/)
- ~~[觅思文档导入工具箱](https://gitee.com/zmister/mrdoc-import-toolbox)~~

## 其他工具

- [本地文档同步工具 By Atyin](https://gitee.com/atyin/mrdocTools)

## 交流

<p>
<img src="https://mrdoc.pro/media/public/mrdoc_mp_qrcode.png" width="50%">
</p>

<p>
QQ群：954299482<br>
<img src="https://mrdoc.pro/media/public/mrdoc_qq_qrcode.jpg" width="50%">
</p>

## 依赖

MrDoc 基于 Python、Django、Layui、Vditor、Editor.md、ECharts 等开源项目开发，感谢所有开源项目及贡献者。

## 协议

<a href="./LICENSE">GPL-3.0</a>

开源版的使用者必须保留 MrDoc 和觅思文档相关版权标识，禁止对 MrDoc 和 觅思文档相关版权标识进行修改和删除。

如果违反，开发者保留对侵权者追究责任的权利。

### 免责协议与用户合规使用声明

《[MrDoc 免责声明与用户合规使用声明](https://mrdoc.pro/doc/45932/)》。

商业授权（专业版）请微信咨询：

<img src="https://mrdoc.pro/media/202212/wechatwork_qrcode_20221201165203490192.png" width="200px" />