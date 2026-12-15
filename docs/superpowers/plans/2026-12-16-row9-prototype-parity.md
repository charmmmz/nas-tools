# Row 9 · 原型差异修复与验收

2026-12-16　·　本地工作区　·　P0 2/2　·　P1 8/8　·　P2 7/7

17 项已实现并完成本地验证。尚未部署到 NAS。原有独立任务和共享队列、个人清单和真实播放进度、旧规则和个人草稿分别处理。

## P0　避免操作错对象

- [x] **01　下载直达与选中行**　任务链接核对下载器、任务编号和链接中已有的添加时间。失效时不显示其他任务的控制区，超出首批会自动展开并定位，完成后自动跟到做种。Transmission 保留全数字的 40 位哈希。 [ActivityTools.vue](../../../frontend/src/ActivityTools.vue)、[queueModel.ts](../../../frontend/src/queueModel.ts)、[transmission.py](../../../app/downloader/client/transmission.py)

- [x] **02　豆瓣「看过」的用途**　想看、在看按开关处理，看过仅在本地按豆瓣账号记录。同轮重复以看过优先，其他账号的想看互不影响。清空列表即停用，旧任务和订阅不变。 [doubansync.py](../../../app/doubansync.py)、[models.py](../../../app/db/models.py)、[SettingsStudio.vue](../../../frontend/src/SettingsStudio.vue)

## P1　补齐日常流程

- [x] **03　从动态返回原任务**　个人动态按已授权的任务关联显示「在下载管理中查看」，区分队列与做种。查不到时保留原记录，断线后可以重新核对。 [ActivityQueueLink.vue](../../../frontend/src/ActivityQueueLink.vue)、[ActivityDetail.vue](../../../frontend/src/ActivityDetail.vue)

- [x] **04　下载去向与入库方式**　概览和影片关联任务显示来源、整理方式及保留说明。只有具备权限且存在本人已确认的下载计划时才返回路径，缺少依据时显示待核对。 [DeliveryInfo.vue](../../../frontend/src/DeliveryInfo.vue)、[FilmTasks.vue](../../../frontend/src/FilmTasks.vue)、[activity.py](../../../app/activity.py)

- [x] **05　等待元数据和下载异常**　区分排队、等待元数据、大小未知与失败。只对支持恢复的本地错误提供重试。执行前再次核对下载器、任务身份和状态，不重发种子。 [QueueRow.vue](../../../frontend/src/QueueRow.vue)、[download_manager.py](../../../web/backend/download_manager.py)、[test_download_manager.py](../../../tests/test_download_manager.py)

- [x] **06　任务历史的含义**　历史分任务记录与提交记录。前者展示事件、入库结果和移除时选择的文件处理方式。后者仅保留旧提交信息。不会由队列消失推断已下载或已入库。 [ActivityTools.vue](../../../frontend/src/ActivityTools.vue)、[ActivityTimeline.vue](../../../frontend/src/ActivityTimeline.vue)、[download_manager.py](../../../web/backend/download_manager.py)

- [x] **07　待处理批量操作与记录**　待处理支持按当前筛选选择多条，批量核对后返回原任务。预览、清理和整理复核归属及版本，跨目录仍需分批。记录共用时间轴。 [Activity.vue](../../../frontend/src/Activity.vue)、[FileReview.vue](../../../frontend/src/FileReview.vue)、[file_manager.py](../../../web/backend/file_manager.py)

- [x] **08　重命名前核对**　逐项预览视频和关联字幕的原路径、新路径与冲突，提交时校验同一份计划。保留下载源和其他硬链接。 [FileActions.vue](../../../frontend/src/FileActions.vue)、[file_tools.py](../../../web/backend/file_tools.py)

- [x] **09　连接和规则试验**　草稿可核对连接、网络和规则。连接仅限已登记服务主机、相同路径及当前或默认端口。新主机只检查格式，网络核对本机端口、证书和已登记代理。 [SettingsStudio.vue](../../../frontend/src/SettingsStudio.vue)、[studio_checks.py](../../../web/backend/studio_checks.py)、[studio_samples.py](../../../web/backend/studio_samples.py)

- [x] **10　继续观看的平台差异**　绑定 Jellyfin 的账号可把馆藏加入个人清单，和实际播放进度分开展示。移出不会清除进度，切换账号和换绑后隔离。 [DiscoveryActions.vue](../../../frontend/src/DiscoveryActions.vue)、[Discover.vue](../../../frontend/src/Discover.vue)、[discover_pages.py](../../../web/backend/discover_pages.py)

## P2　信息与交互

- [x] **11　速率图**　按当前任务的实际采样时间绘制最近 60 秒，下载用实线、上传用虚线。断线或标签页休眠后留空，切换任务重新采样。 [ActivityTools.vue](../../../frontend/src/ActivityTools.vue)、[queueModel.ts](../../../frontend/src/queueModel.ts)、[queueModel.test.mjs](../../../frontend/tests/queueModel.test.mjs)

- [x] **12　作品快捷命令**　选中作品后可在命令菜单直达订阅管理或资源搜索。按权限、季和明确的单集带入参数，返回时保留搜索和选片。 [Palette.vue](../../../frontend/src/Palette.vue)、[filmCommands.ts](../../../frontend/src/filmCommands.ts)、[App.vue](../../../frontend/src/App.vue)

- [x] **13　字幕服务偏好**　个人中心和字幕管理共用语言、同名策略和文件名样例匹配。重名可另存、询问或跳过，不允许自动覆盖。样例不读取磁盘。 [SubtitlePreferences.vue](../../../frontend/src/SubtitlePreferences.vue)、[LibrarySubtitles.vue](../../../frontend/src/LibrarySubtitles.vue)、[subtitle_preferences.py](../../../web/backend/subtitle_preferences.py)

- [x] **14　旧追更规则**　原订阅保持只读。列出可复制与会遗漏的条件，复制到个人停用草稿，可到高级追更编辑或删除。草稿不参与调度。 [LegacySubscription.vue](../../../frontend/src/LegacySubscription.vue)、[Subscriptions.vue](../../../frontend/src/Subscriptions.vue)、[subscription_drafts.py](../../../web/backend/subscription_drafts.py)

- [x] **15　站点流量趋势**　今日与近七天可切换，上传、下载分开绘制。缺少连续快照或计数回退时留空，保留明细。 [SiteTraffic.vue](../../../frontend/src/SiteTraffic.vue)、[ManagementSettings.vue](../../../frontend/src/ManagementSettings.vue)

- [x] **16　目录、识别与刮削预览**　按样例联动预览目录、分类、命名和预计占用。修正匹配先查 TMDB 编号和类型再确认，缓存变化时停止。样例不改动馆藏。 [studio_samples.py](../../../web/backend/studio_samples.py)、[management_cache.py](../../../web/backend/management_cache.py)、[SettingsStudio.vue](../../../frontend/src/SettingsStudio.vue)

- [x] **17　外观与权限预览**　个人中心支持发现页只读预览、取消、应用、恢复默认和撤销。管理员能预览角色的可用工具，不切换真实身份。 [AppearancePreview.vue](../../../frontend/src/AppearancePreview.vue)、[Profile.vue](../../../frontend/src/Profile.vue)、[SettingsStudio.vue](../../../frontend/src/SettingsStudio.vue)

## 验证范围

- 后端 667 项、前端 47 项测试通过，Vue 类型检查和生产构建通过。另用隔离数据库及临时硬链接、字幕验证两阶段更名、冲突拦截和批量任务归属。

- Edge 浏览器验证任务直达、失效链接、跨页定位、任务转做种、历史、双向速率、时间轴和错误恢复，覆盖 1440、1024、393 和 320 像素宽度。综合走查覆盖 36 类页面与交互状态，另检查 23 个管理编辑入口。手机尺寸为浏览器模拟。

- 外观、字幕、续播、站点、角色、规则、文件和命令菜单使用专项模拟响应或临时实例。未触发真实下载、订阅、文件修改或对外通知。未重测 iOS 真机或生产服务。

---

<details>

<summary>修复前的 34 个场景及 55 份原型索引</summary>

以下为最初核对时的差异，按修复前的版本留档。当前状态以本页上方的 17 项验收清单为准。

## 场景核对记录

早期多选稿以之后确认的交互为准。原型目录、模拟断线、演示账号、示例路径和数据不作为产品要求。下表记录实际入口和边界，有对应功能不等于逐像素验收或所有写操作都已通过。

### 综合体验 · `row9-review`

| 场景 | 现状 | 对应实现 |
| --- | --- | --- |
| R01 下载管理 | 时间轴已修。队列、做种、添加和移除确认可用。直达、历史、速率和去向仍有差异。 | [ActivityTools.vue](../../../frontend/src/ActivityTools.vue)、[QueueDialog.vue](../../../frontend/src/QueueDialog.vue) |
| R02 下载浮窗 | 跨页面查看、暂停、重试和定位入口都在。长队列直达受 R01 影响。 | [DownloadFloat.vue 19](../../../frontend/src/DownloadFloat.vue#L19) |
| R03 发现 | 今日、榜单、即将上映、来源及片单已接入。手动加入续播限 Emby。 | [Discover.vue](../../../frontend/src/Discover.vue)、[DiscoverBrowse.vue](../../../frontend/src/DiscoverBrowse.vue)、[DiscoveryActions.vue](../../../frontend/src/DiscoveryActions.vue) |
| R04 个性化首页 | 栏目排序、显示、预览、密度和内容不足时收起均有对应逻辑。 | [DiscoveryCustomize.vue 28](../../../frontend/src/DiscoveryCustomize.vue#L28)、[discoverModel.ts](../../../frontend/src/discoverModel.ts) |
| R05 资源搜索 | 发布名、历史、筛选、排序与重搜可见。实站返回字段与授权下载未重测。 | [ResourceHistory.vue](../../../frontend/src/ResourceHistory.vue)、[ResourceList.vue 403](../../../frontend/src/ResourceList.vue#L403) |
| R06 版本升级 | 可对照库内版本、规格变化和新增体积，保留原版。分集升级对整季包另有提示。 | [Upgrade.vue 452](../../../frontend/src/Upgrade.vue#L452)、[resourceScore.ts 203](../../../frontend/src/resourceScore.ts#L203) |
| R07 文件与整理 | 目录、分集、同盘与跨盘、整理预览和历史在新版。批量操作所在页与 W04 不同。 | [FileManager.vue](../../../frontend/src/FileManager.vue)、[RecentTransfers.vue](../../../frontend/src/RecentTransfers.vue) |
| R08 高级追更 | 订阅、自定义 RSS、解析器、历史可达。复杂旧条件见 W11。 | [Subscriptions.vue 220](../../../frontend/src/Subscriptions.vue#L220)、[FollowEditor.vue 86](../../../frontend/src/FollowEditor.vue#L86) |
| R09 个人中心 | 账号、观看绑定、设备、资源标题及外观入口存在。原型切换演示用户不应照搬。 | [Profile.vue](../../../frontend/src/Profile.vue)、[Viewing.vue](../../../frontend/src/Viewing.vue) |
| R10 快捷操作 | 支持最近访问、命令、暂停和按任务名定位。作品级快捷项见 W01。 | [Palette.vue 88](../../../frontend/src/Palette.vue#L88) |
| R11 管理与设置 | 站点、规则和集成有新版入口。编辑以列表和表单为主，细节见 W05 至 W17。 | [Management.vue](../../../frontend/src/Management.vue)、[SettingsStudio.vue](../../../frontend/src/SettingsStudio.vue) |
| R12 运行与维护 | 概览、日志、调度、消息及备份已有页面。消息阅读状态只保存在当前浏览器。 | [Operations.vue 145](../../../frontend/src/Operations.vue#L145) |
| R13 登录与异常 | 已核对无权、离线、失效登录和无效路由。没有制造真实服务崩溃。 | [App.vue 162](../../../frontend/src/App.vue#L162)、[Unavailable.vue](../../../frontend/src/Unavailable.vue) |
| R14 入口切换 | 切换清单和回退预览保留演练属性，个人真实首页见 W20。 | [ReleaseReview.vue 39](../../../frontend/src/ReleaseReview.vue#L39) |

### Web 迁移 · `row9-web-studio`

| 场景 | 现状 | 对应实现 |
| --- | --- | --- |
| W01 快捷入口 | 快速入口已有新版路由，当前作品的订阅与找资源未完全直达。 | [Palette.vue 93](../../../frontend/src/Palette.vue#L93) |
| W02 作品与追更 | 已有订阅可从详情编辑，保存后返回搜索保留关键词和选片。 | [FilmPanel.vue](../../../frontend/src/FilmPanel.vue)、[FilmRules.vue](../../../frontend/src/FilmRules.vue) |
| W03 资源结果 | 已有站点详情和种子文件入口。有无链接取决于来源与权限。 | [ResourceList.vue](../../../frontend/src/ResourceList.vue)、[SourceDetails.vue 57](../../../frontend/src/SourceDetails.vue#L57) |
| W04 待处理与整理 | 单条能带路径往返。批量操作在未识别独立页，未与待处理合并。 | [FileReview.vue 413](../../../frontend/src/FileReview.vue#L413)、[UnknownFiles.vue](../../../frontend/src/UnknownFiles.vue) |
| W05 用户与权限 | 新建、权限和观看绑定在相应设置内，普通用户不应跨账号浏览。 | [SettingsStudio.vue 299](../../../frontend/src/SettingsStudio.vue#L299)、[ManagementSettings.vue 579](../../../frontend/src/ManagementSettings.vue#L579) |
| W06 服务连接 | 连接设置与凭据替换已具备，测试按钮仅检查已保存的当前服务。 | [SettingsStudio.vue 179](../../../frontend/src/SettingsStudio.vue#L179)、[studio.py](../../../web/backend/studio.py) |
| W07 下载盘与方案 | 可配置映射、下载方案和限速。已有任务搬迁和实际落盘未重测。 | [studio.py 576](../../../web/backend/studio.py#L576)、[studio_records.py 133](../../../web/backend/studio_records.py#L133) |
| W08 媒体目录与监控 | 核对源和目标、同盘与跨盘已做。未提供完整重命名结果及空间预演。 | [SettingsStudio.vue 166](../../../frontend/src/SettingsStudio.vue#L166)、[studio_records.py 361](../../../web/backend/studio_records.py#L361) |
| W09 站点与规则 | 站点、签到、规则组、导入与识别词已有入口。试匹配使用已保存规则。 | [ManagementSettings.vue 170](../../../frontend/src/ManagementSettings.vue#L170)、[SettingsStudio.vue 441](../../../frontend/src/SettingsStudio.vue#L441) |
| W10 字幕与通知 | 渠道配置、测试通知和单次字幕操作已做。缺首选语言、重名默认策略及匹配样本。 | [studio.py 100](../../../web/backend/studio.py#L100)、[LibrarySubtitles.vue 395](../../../frontend/src/LibrarySubtitles.vue#L395) |
| W11 高级追更 | XML、JSON、参数、样本与直接下载可配置。旧专有规则不能复制为独立草稿。 | [Subscriptions.vue 353](../../../frontend/src/Subscriptions.vue#L353)、[FollowEditor.vue 86](../../../frontend/src/FollowEditor.vue#L86) |
| W12 文件与硬链接 | 硬链接查询、独立更名及字幕联动已有。缺独立的更名预览步骤。 | [FileActions.vue 97](../../../frontend/src/FileActions.vue#L97) |
| W13 站点资源与统计 | 详情、单项和多选下载、刷新及统计已有。图表和时间范围不同，下载确认使用默认方案和目录。 | [ManagementSettings.vue 63](../../../frontend/src/ManagementSettings.vue#L63)、[ManagementSettings.vue 307](../../../frontend/src/ManagementSettings.vue#L307) |
| W14 刷流与删种 | 已有匹配预览。自动删种可暂停或只移除任务并保留文件，刷流自身仍有文件清理条件。两者不能混同。 | [studio_records.py 201](../../../web/backend/studio_records.py#L201)、[SettingsStudio.vue 301](../../../frontend/src/SettingsStudio.vue#L301) |
| W15 外部服务 | 豆瓣、MDBList、Trakt 入口存在。豆瓣不同状态用途未分离，也缺原型中的同步结果预览。 | [studio.py 230](../../../web/backend/studio.py#L230)、[doubansync.py 235](../../../app/doubansync.py#L235) |
| W16 识别与刮削 | 识别缓存可查、删、改标题，匹配与刮削可配置。未照原型联动预览分类。 | [ManagementSettings.vue 294](../../../frontend/src/ManagementSettings.vue#L294)、[studio.py 175](../../../web/backend/studio.py#L175) |
| W17 系统与调度 | 网络、接口、调度和手动执行均有对应设置。缺候选地址测试和工具权限视图预览。 | [studio.py 118](../../../web/backend/studio.py#L118)、[Operations.vue 248](../../../frontend/src/Operations.vue#L248) |
| W18 删除与恢复 | 文件范围改为按下载源、片库或两端选择。恢复仅允许本站可校验的包，先建回退备份，下次启动恢复。 | [FileActions.vue 140](../../../frontend/src/FileActions.vue#L140)、[Operations.vue 335](../../../frontend/src/Operations.vue#L335) |
| W19 外观与扩展 | 明暗六色、紧凑和减少动效已做，按设备与账号保存，原版脚本未引入新版。缺一键重置及专门预览。 | [appearance.ts 4](../../../frontend/src/appearance.ts#L4)、[Profile.vue 192](../../../frontend/src/Profile.vue#L192) |
| W20 首页与回退 | 从个人中心设置自己的首页并预览，保留旧链接。原型多账号切换和模拟登录属于演示工具。 | [Profile.vue 101](../../../frontend/src/Profile.vue#L101) |

## 全部原型索引

在可访问的本地设计目录找到 54 份独立 HTML 原型和 1 份 Vue 研究稿。另检查 55 张静态图，其中 15 张为早期独立方案，40 张为研究稿和方向稿的状态截图。同一画面导出为桌面、手机及合成图时不重复计为功能。未发现原始文件的历史对话画面无法逐帧复核。

| 范围与文件 | 核对结论 | 实现 |
| --- | --- | --- |
| **早期后台与主题**<br>`nastool-downloads`、`nastool-abyss-ui` | 旧侧栏、下载表格和弹窗已由 Row 9 导航和主从布局取代。沿用功能，不恢复旧页面。 | [App.vue](../../../frontend/src/App.vue)、[ActivityTools.vue](../../../frontend/src/ActivityTools.vue) |
| **方向与品牌**<br>`nastool-directions`、`nastool-identity`、`nastool-web-plan`、`row9-brand`、`index` | 私人影展与收件箱分别落到发现、动态。采用放映员和 Row 9 字标，其余方向为备选稿。index 为可运行的 Vue 研究稿。 | [App.vue](../../../frontend/src/App.vue)、[Discover.vue](../../../frontend/src/Discover.vue)、[Activity.vue](../../../frontend/src/Activity.vue)、[login.html](../../../web/templates/login.html) |
| **登录与连接**<br>`row9-login-composition`、`row9-connect` | 登录页采用放映员和票根。Web 管理服务器名称、外网地址和局域网发现，iOS 有附近发现、已保存、手动连接和记住凭证。未实测 Bonjour 与外网回退。 | [login.html](../../../web/templates/login.html)、[ServerAccess.vue](../../../frontend/src/ServerAccess.vue)、[LoginView.swift](../../../ios/Row9/Row9App/LoginView.swift) |
| **选片、详情、找资源**<br>`nastool-film-flow`、`nastool-jackett`、`nastool-film-detail` | 已分开选作品与查资源，影片详情有季集、版本与文件、关联任务。任务的预计位置及原文件处理说明不足，见 P1。 | [FilmPanel.vue](../../../frontend/src/FilmPanel.vue)、[FilmTasks.vue 35](../../../frontend/src/FilmTasks.vue#L35)、[ResourceList.vue](../../../frontend/src/ResourceList.vue) |
| **搜索结果的层级**<br>`nastool-result-rows`、`nastool-search-review`、`nastool-status-hierarchy`、`nastool-search-icons`、`nastool-download-ring` | 以后期图标与进度环为准。片名和年份保留，订阅及任务状态独立展示，手机展开、桌面分栏。早期句式不恢复。 | [FilmSearch.vue 350](../../../frontend/src/FilmSearch.vue#L350)、[SearchDetails.vue](../../../frontend/src/SearchDetails.vue)、[DownloadRing.vue](../../../frontend/src/DownloadRing.vue) |
| **发布名和版本对照**<br>`nastool-release-titles`、`nastool-version-compare` | 桌面默认完整发布名，手机默认解析规格，可分别保存。版本表保留库内和候选，允许隐藏相同规格、展开原名。 | [resource-titles.js 35](../../../web/static/js/resource-titles.js#L35)、[ResourceComparison.vue 90](../../../frontend/src/ResourceComparison.vue#L90)、[Profile.vue 210](../../../frontend/src/Profile.vue#L210) |
| **影音分、做种和设备**<br>`nastool-av-score`、`nastool-score-weights`、`nastool-seed-priority` | 按后续确认的 35 / 25 / 15 计算音轨、分辨率、动态范围。片源与做种分享 25 分，默认 10 / 15。字幕和体积不计分。设备不兼容只提示。早期 40 分音轨不恢复。 | [resourceScore.ts 28](../../../frontend/src/resourceScore.ts#L28)、[resourceScore.ts 147](../../../frontend/src/resourceScore.ts#L147)、[ResourceScore.vue](../../../frontend/src/ResourceScore.vue)、[ResourceProfile.vue](../../../frontend/src/ResourceProfile.vue) |
| **确认下载**<br>`nastool-download-confirm` | 已有保留原版、另存、空间不足、已有任务、断线后核对和权限提示。未重新触发真实下载。 | [DownloadConfirm.vue 136](../../../frontend/src/DownloadConfirm.vue#L136)、[downloadConfirmation.ts](../../../frontend/src/downloadConfirmation.ts) |
| **追更与条件**<br>`nastool-following`、`row9-subscription` | 周历、月历、缺集、单集和分季条件有对应入口。分辨率直选、站点多选，复杂旧条件见 W11。 | [Following.vue](../../../frontend/src/Following.vue)、[FollowCalendar.vue](../../../frontend/src/FollowCalendar.vue)、[FollowDetail.vue](../../../frontend/src/FollowDetail.vue)、[FollowEditor.vue 92](../../../frontend/src/FollowEditor.vue#L92)、[LibrarySubscription.vue](../../../frontend/src/LibrarySubscription.vue) |
| **片库和标识**<br>`nastool-library`、`nastool-library-badges`、`row9-format-lineup`、`row9-original-dts`、`row9-unified-marks`、`row9-dolby-and-uhd`、`row9-digital-comparison`、`row9-truehd-atmos` | 保留海报和列表、剧集、版本、筛选、图例。透明 SVG 和组合标识以最终组件为准，不要求同屏展示多套标识试稿。 | [Library.vue 478](../../../frontend/src/Library.vue#L478)、[LibraryDetail.vue](../../../frontend/src/LibraryDetail.vue)、[FormatMark.vue](../../../frontend/src/FormatMark.vue)、[library.ts](../../../frontend/src/library.ts) |
| **规格、默认音轨与字幕来源**<br>`row9-library-spec-panels`、`row9-library-essentials`、`row9-library-track-logos`、`row9-audio-tracks`、`row9-default-track`、`row9-expanded-details`、`row9-track-labels`、`row9-subtitle-sources`、`row9-video-and-audio`、`row9-video-logo-first` | 视频标识在前，音轨有语言、声道、默认与最佳、评论折叠和触控详情。字幕有分类及部分来源标签。实际标识依赖元数据，未检验所有媒体服务器返回值。 | [LibraryStreams.vue](../../../frontend/src/LibraryStreams.vue)、[LibraryAudioRow.vue](../../../frontend/src/LibraryAudioRow.vue)、[subtitles.ts 117](../../../frontend/src/subtitles.ts#L117) |
| **字幕管理**<br>`row9-subtitles` | 按版本或分集查看、筛选、搜索、同名另存及覆盖确认已有。单次查询与全局偏好分开看，见 W10。 | [LibrarySubtitles.vue 188](../../../frontend/src/LibrarySubtitles.vue#L188)、[LibrarySubtitles.vue 395](../../../frontend/src/LibrarySubtitles.vue#L395) |
| **动态与手动整理**<br>`nastool-activity`、`row9-file-review`、`row9-activity-review` | 单条从待处理进入，支持核对、保留两版、跳过与返回。目录批量操作仍有独立页面。下载记录和普通动态共用时间轴，待处理记录仍独立。 | [Activity.vue](../../../frontend/src/Activity.vue)、[ActivityTimeline.vue](../../../frontend/src/ActivityTimeline.vue)、[FileReview.vue](../../../frontend/src/FileReview.vue)、[FileManager.vue](../../../frontend/src/FileManager.vue) |
| **综合评审**<br>`row9-review`、`row9-web-studio` | 分别对应下列 R01–R14 和 W01–W20，按场景列出差异。 | [App.vue](../../../frontend/src/App.vue)、[pages.ts](../../../frontend/src/pages.ts) |
| **iOS 登录、片库、搜索**<br>`nastool-ios-login`、`nastool-ios-library`、`nastool-ios-search` | Swift 有连接与凭证、列表及海报、影视搜索与类型筛选。登录以较晚的 row9-connect 为准。本轮未重新编译或在设备上操作。 | [LoginView.swift](../../../ios/Row9/Row9App/LoginView.swift)、[FilmBrowser.swift](../../../ios/Row9/Row9App/Features/Companion/FilmBrowser.swift)、[SearchView.swift](../../../ios/Row9/Row9App/Features/Search/SearchView.swift) |
| **iOS 动态与版本**<br>`nastool-ios-activity`、`nastool-ios-inbox`、`nastool-ios-versions` | 原生收件箱、任务时间轴与版本比较均有实现。iPhone 与 iPad 的分栏、手势和实际进度刷新仍需设备复验。 | [ActivityInbox.swift](../../../ios/Row9/Row9App/Features/Companion/ActivityInbox.swift)、[TaskRecord.swift 129](../../../ios/Row9/Row9App/Features/Companion/TaskRecord.swift#L129)、[VersionComparison.swift](../../../ios/Row9/Row9App/Features/Versions/VersionComparison.swift) |

</details>
