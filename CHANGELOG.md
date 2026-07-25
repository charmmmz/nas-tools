# Changelog

本文件记录 Charm Fork 相对上游 NASTOOL 的主要变化。

## [Unreleased]

### Changed

- Web 管理界面底座从 Tabler 1.0.0-beta16 升级至 1.4.0，并兼容保留现有的
  明暗主题偏好，改善现代浏览器、移动端和 Bootstrap 组件兼容性。

## v3.0.1 - 2026-07-26

这是本 Fork 基于上游 `v2.9.1` 的首次正式 GitHub Release，汇总了 Fork 以来
103 个提交和 243 个文件中的主要用户可见变化。

### iOS 客户端与移动体验

- 新增原生 iOS 客户端，覆盖登录与会话、首页、资源搜索、下载、订阅、设置和播放状态。
- 新增下载 WebSocket 更新、下载任务详情、媒体详情以及搜索和下载状态反馈。
- 新增 APNs 推送、下载 Live Activity 和 Widget；支持通过环境变量持久化推送配置。
- 新增 Keychain 会话存储、Home 数据缓存、海报墙和更稳定的前后台恢复体验。
- 新增 iOS AppIcon，并统一 Web 与 iOS 的评分平台图标。

### 推荐、评分与 Up Next

- 新增 Trakt 推荐和推荐结果聚合缓存，修复豆瓣、Trakt 与 TMDB 海报回退和语言问题。
- 新增 MDBList 聚合评分，并在推荐卡片和媒体详情中展示 TMDB、IMDb、豆瓣、
  Rotten Tomatoes、Metacritic、Trakt 等来源。
- 统一 Web 推荐卡片样式、评分徽标和详情页展示。
- 新增 Up Next 发行时间线，支持按地区展示院线、数字和实体发行日期。
- 为 TMDB 发行日期增加持久缓存和并发查询，并为 Up Next 增加渐进加载。

### 搜索、下载与历史

- 为每次搜索增加独立 `search_id` 和结果作用域，避免并发或连续搜索相互污染。
- 新增异步搜索历史、历史时间、海报、删除与重新搜索，并保留“未搜索到资源”的记录。
- 持久化下载媒体身份，使下载历史和 iOS 详情能够稳定关联 TMDB 媒体。
- 优化索引器并发和搜索配置，修复 qBittorrent 5.2 登录与添加任务返回值兼容性。
- iOS API 只在真正鉴权失败时尝试备用凭据，保留下载器返回的业务错误。

### 字幕工作流

- 新增 Assrt 字幕提供方、配置入口、搜索回退和候选字幕选择。
- 新增媒体库字幕下载页面，并支持媒体服务器路径映射。
- 根据 Assrt 元数据生成 Emby 友好的语言文件名，支持简中、繁中和英文标记。
- 在候选与自动下载的共享路径中校验标题、原始标题和年份，过滤模糊搜索误匹配。

### 媒体库、订阅与日历

- 将 Emby 媒体库同步改为递归批量快照，并通过 Webhook 防抖触发增量对比，
  提升大型媒体库同步速度和删除识别可靠性。
- 为订阅增加视频和音频质量筛选，并完善 Web 与 iOS 展示。
- 在订阅日历中补充 TMDB 数字发行日期和发行类型。

### 后端、部署与持续集成

- 新增移动端 API、推送注册、下载完成通知、播放状态以及相关数据库迁移。
- Fork 镜像在构建阶段打包当前仓库代码，容器启动时不再从上游覆盖 Fork 改动。
- GitHub Actions 构建 `linux/amd64` 和 `linux/arm64` 多平台镜像。
- Forgejo Actions 默认快速构建 `linux/amd64` 自用镜像，同时保留手动选择 ARM64
  或多平台构建的能力。
- 为 Forgejo 增加注册表缓存、唯一构建标签、固定 Action 版本和更稳健的子模块重试。
- 移除 Lite 镜像构建，统一稳定版镜像发布路径。

### 镜像

GitHub Container Registry 多平台镜像：

```text
ghcr.io/charmmmz/nas-tools:3.0.1
```

Forgejo 自用镜像：

```text
forgejo.charmmmz.xyz/charm/nas-tools:3.0.1
```

部署 Fork 镜像时请保持：

```text
NASTOOL_AUTO_UPDATE=false
```

iOS 客户端源码位于 `ios/NASTOOLMobile`，本 Release 不附带已签名 IPA；需要使用自己的
Apple Developer 签名通过 Xcode 构建。Live Activity 和远程推送还需要配置 APNs Key。

首次从旧版本升级前，建议备份 `/config` 和数据库。

完整提交对比：
https://github.com/charmmmz/nas-tools/compare/v2.9.1...v3.0.1
