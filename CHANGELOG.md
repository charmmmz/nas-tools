# Changelog

本文件记录所有对 NASTOOL 用户、部署者和维护者有意义的变更。

格式基于 [Keep a Changelog 1.1.0]，版本遵循 [Semantic Versioning 2.0.0]。
Git 提交记录描述实现过程；本文件只整理用户能够感知、部署时需要关注或升级时可能受影响的变化。

## [Unreleased]

### Changed

- Forgejo 在 `Release v*` 发布提交推送到 `main` 时不再重复构建开发镜像，
  只由随后推送的版本标签构建正式版本与 `latest`；普通 `main` 提交仍发布
  `edge` 和 Git SHA 镜像。

## [3.1.1] - 2026-07-27

### Added

- 字幕下载页新增按媒体服务器入库时间倒序排列电影并显示入库日期的选项；
  升级旧媒体库数据时会自动安排一次同步以回填排序时间。
- 顶部影视搜索栏新增输入时实时结果预览，支持 TMDB 与豆瓣来源切换、键盘操作，
  并优先按标题相关性、热度和评分可信度排列候选条目。
- “我的媒体库”首页新增馆内电影推荐抬头，展示简介和多来源评分，支持每日轮换、
  手动换片，并可显式选择 Emby/Jellyfin 用户以排除已看和进行中的电影。

### Fixed

- 修复登录页在浅色卡片中出现 Logo 与文字对比度不足的问题，并恢复每日海报背景；
  当 TMDB 壁纸暂时不可用时自动回退到 Bing，每次定时刷新会更新缓存而非继续复用旧图。

## [3.1.0] - 2026-07-26

### Changed

- Web 管理界面底座从 Tabler 1.0.0-beta16 升级至 1.4.0，并兼容保留现有的
  明暗主题偏好，改善现代浏览器、移动端和 Bootstrap 组件兼容性。
- 前端运行时升级至 jQuery 4.0.0，移除未使用的 Font Awesome 4.7 字体资源和
  旧式事件绑定；重构为深色品牌侧栏、命令式搜索顶栏和双栏登录页，统一卡片、
  表单、表格及弹窗的明暗主题视觉，增强动态页面组件和对话框可访问性，并将
  设置模块弹窗统一迁移到 Tabler 组件运行时，逐步移除设置页旧式 JavaScript
  链接和内联事件。
- 清理 README 中已失效的原项目徽章、Telegram 频道、Wiki、安装及 Release 链接，
  改为当前项目的 Release、镜像构建、GHCR 和源码入口，并标明 Windows 可执行文件
  尚未作为受支持发布物提供。
- 项目更新记录改用 Keep a Changelog 结构，并为后续 Agent 迭代建立统一维护规则。
- 镜像发布区分持续集成与正式版本：普通分支更新只生成 `edge`、`beta` 或 Git SHA
  标签，只有与 `version.py` 一致的 `v*` Git tag 才发布稳定版本标签和 `latest`，
  避免同一版本号在不同提交间被重复覆盖。

### Fixed

- 修复下载设置新增和编辑弹窗标题未随操作更新的问题。

## [3.0.1] - 2026-07-26

这是项目接手独立维护后基于 `v2.9.1` 的首次正式版本，汇总了此后 103 个提交和
243 个文件中的主要用户可见变化。

### Added

- 新增原生 iOS 客户端，覆盖登录与会话、首页、资源搜索、下载、订阅、设置和播放状态。
- 新增下载 WebSocket 更新、下载任务详情、媒体详情以及搜索和下载状态反馈。
- 新增 APNs 推送、下载 Live Activity 和 Widget，并支持通过环境变量持久化推送配置。
- 新增 Keychain 会话存储、Home 数据缓存、海报墙、AppIcon 和更稳定的前后台恢复体验。
- 新增 Trakt 推荐和推荐结果聚合缓存。
- 新增 MDBList 聚合评分，并在推荐卡片和媒体详情中展示 TMDB、IMDb、豆瓣、
  Rotten Tomatoes、Metacritic 和 Trakt 等来源。
- 新增 Up Next 发行时间线，支持按地区展示院线、数字和实体发行日期。
- 新增异步搜索历史、搜索时间、海报、删除与重新搜索，并保留“未搜索到资源”的记录。
- 新增 Assrt 字幕提供方、配置入口、搜索回退和候选字幕选择。
- 新增媒体库字幕下载页面，并支持媒体服务器路径映射。
- 新增订阅视频和音频质量筛选，并完善 Web 与 iOS 展示。
- 新增订阅日历中的 TMDB 数字发行日期和发行类型。
- 新增移动端 API、推送注册、下载完成通知、播放状态以及相关数据库迁移。
- 新增 GitHub Actions `linux/amd64`、`linux/arm64` 多平台镜像构建。
- 新增 Forgejo Actions 默认 `linux/amd64` 快速自用镜像构建，并保留手动选择
  ARM64 或多平台构建的能力。

### Changed

- 为每次搜索增加独立 `search_id` 和结果作用域，避免并发或连续搜索相互污染。
- 持久化下载媒体身份，使下载历史和 iOS 详情能够稳定关联 TMDB 媒体。
- 根据 Assrt 元数据生成 Emby 友好的语言文件名，支持简中、繁中和英文标记。
- 将 Emby 媒体库同步改为递归批量快照，并通过 Webhook 防抖触发增量对比，
  提升大型媒体库同步速度和删除识别可靠性。
- 为 TMDB 发行日期增加持久缓存和并发查询，并为 Up Next 增加渐进加载。
- 统一 Web 推荐卡片样式、评分徽标、详情页展示以及 Web 与 iOS 的评分平台图标。
- 项目镜像在构建阶段打包当前仓库代码，容器启动时不再从其他仓库覆盖项目改动。
- 为 Forgejo 增加注册表缓存、唯一构建标签、固定 Action 版本和更稳健的子模块重试。
- 统一稳定版镜像发布路径；部署项目镜像时需要保持 `NASTOOL_AUTO_UPDATE=false`。

### Fixed

- 修复豆瓣、Trakt 与 TMDB 推荐海报回退和语言问题。
- 修复 qBittorrent 5.2 登录与添加任务返回值兼容性，并优化索引器并发和搜索配置。
- iOS API 只在真正鉴权失败时尝试备用凭据，保留下载器返回的业务错误。
- 在字幕候选和自动下载的共享路径中校验标题、原始标题和年份，过滤模糊搜索误匹配。

### Removed

- 移除 Lite 镜像构建。

### Deployment

GitHub Container Registry 多平台镜像：

```text
ghcr.io/charmmmz/nas-tools:3.0.1
```

Forgejo 自用镜像：

```text
forgejo.charmmmz.xyz/charm/nas-tools:3.0.1
```

iOS 客户端源码位于 `ios/NASTOOLMobile`。本版本不附带已签名 IPA，需要使用自己的
Apple Developer 签名通过 Xcode 构建；Live Activity 和远程推送还需要配置 APNs Key。

首次从旧版本升级前，建议备份 `/config` 和数据库。

[Unreleased]: https://github.com/charmmmz/nas-tools/compare/v3.1.1...HEAD
[3.1.1]: https://github.com/charmmmz/nas-tools/compare/v3.1.0...v3.1.1
[3.1.0]: https://github.com/charmmmz/nas-tools/compare/v3.0.1...v3.1.0
[3.0.1]: https://github.com/charmmmz/nas-tools/compare/v2.9.1...v3.0.1
[Keep a Changelog 1.1.0]: https://keepachangelog.com/en/1.1.0/
[Semantic Versioning 2.0.0]: https://semver.org/spec/v2.0.0.html
