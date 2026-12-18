# Row 9 Watch Later · Jellyfin 跨端待播

2026-12-17 · 设计评审稿 · 目标环境为 Jellyfin 12.4、.NET 10。尚未安装插件或接入真实账号。

**在 Row 9 点一次「待播」，用同一个 Jellyfin 账号打开支持的播放器，就能在「继续观看」里找到它，从片头开始。** 无需在各端固定列表。真实进度、已看状态、收藏、Next Up 和推荐历史各自保持原来的含义。

## 1. 体验约定

例如，《火星救援》看到第 40 分钟，今晚想看《星际穿越》。在片库点「待播」后，Row 9 立即提示「已加入待播 · 撤销」。电视端下次刷新时，最近看的《火星救援》仍排第一，《星际穿越》紧随其后。其他客户端的排序、角标和刷新时机由各自实现决定。

| 操作或事件 | Row 9 | Jellyfin 返回的内容 |
| --- | --- | --- |
| 加入一部可见、未播放的电影 | 待播 → 已加入，可撤销 | 增加一张零进度卡片 |
| 同一加入请求重复送达 | 保留原加入时间 | 只出现一次 |
| 打开详情、误触播放后退出，尚无有效续播点 | 保留待播 | 仍可从头看 |
| Jellyfin 已保存可续播进度 | 显示真实进度，结束待播 | 只保留原生续播，由 Jellyfin 排序 |
| 已看完或手动标记已看 | 清除待播 | 不再补入，往后取消已看也不自动复活 |
| 撤销或移出 | 只删对应待播记录 | 不清除任何设备产生的进度 |
| 本来就有进度或已看完 | 显示「已在续播」或「已看完」 | 原样返回，不重置进度 |

沿用已评审的「查找资源 / 订阅 / 待播 / 收藏」四键布局。个人中心 → 观看与推荐 → 待播方式，按 Row 9 账号和当前绑定记住选择。轻点「待播」执行默认动作，长按只改变这一次。Web 也支持右键或聚焦后按 Shift+F10。更换绑定需要重新选择。

- **跨端待播**。仅在插件已连接、账号已启用时可选。确认保存之后才向 Jellyfin 写入插件标记。成功提示只说明服务端已接收。
- **仅在 Row 9**。保留现有个人清单。升级时沿用原选择，旧条目不自动发往 Jellyfin。用户可逐项转入，收到确认后才移出本地排队项。
- **进度兼容模式**。保留为后续选项，首版不提供写进度功能。客户端不兼容或插件失联时，绝不静默切换到模拟播放。

首批支持库内电影和明确选定的单集。整剧入口先选集，只提交可播放的 Episode ID。没有明确单集时保留原本地能力。插件不替用户推断下一集，不修改剧集追更和 Next Up。未入库、直播、音乐和虚拟条目不参与。

## 2. 借鉴现有插件

| 参考实现 | 采用的思路 | 本方案的边界 |
| --- | --- | --- |
| [Continue Watching Tweaks](https://github.com/dyancat/jellyfin-continue-watching-tweaks/blob/03c329235f215e14b85d1182a07e270c69d57b6b/src/Api/ResumeInterceptMiddleware.cs) 及其上游 [NextUpMerge](https://github.com/italohdc/Jellyfin-NextUpMerge-Plugin) | 在服务器合并来自不同来源的条目 | 只混入本人手选的影片，不屏蔽 Next Up，不借用或伪造 LastPlayedDate |
| [Continue Watching Dedup](https://github.com/SloMR/jellyfin-plugin-dedupe-continue-watching/blob/373cab0f7602e2d24047bed641114835e140abc5/Jellyfin.Plugin.ContinueWatchingDedup/Middleware/DedupMiddleware.cs) | 识别标准、旧版和自定义首页路径 | 优先改序列化前的对象，避免重写压缩响应。按作品版本组或具体单集去重 |
| [Dismiss Watching](https://github.com/notrealryan/jellyfin-plugin-dismiss-watching/blob/d8f4bf23d6be34d1bd8a5581c62f875d4ea424f1/Jellyfin.Plugin.DiscontinueWatching/EventHandlers/PlaybackStartConsumer.cs) | 按用户处理播放事件 | 播放开始只触发复查，等 Jellyfin 真正保存进度再退出待播 |
| [Jellyfin Enhanced 的过滤器注册](https://github.com/n00bcodr/Jellyfin-Enhanced/blob/fe9a4bc3edc5a1816997c3f6dd1e6c05ceffe189/Jellyfin.Plugin.JellyfinEnhanced/PluginServiceRegistrator.cs#L243-L258) 和 [隐藏规则](https://github.com/n00bcodr/Jellyfin-Enhanced/blob/fe9a4bc3edc5a1816997c3f6dd1e6c05ceffe189/Jellyfin.Plugin.JellyfinEnhanced/Services/HiddenContentResponseFilter.cs) | 按 MVC 动作修改强类型查询结果 | 先合并，再让已有的隐藏、剧透保护等过滤器处理新增卡片 |

建议独立建立 `Jellyfin.Plugin.Row9WatchLater`，采用自己的插件 ID、数据目录和升级周期。无需同时安装上述参考插件。首版独立实现，不复制上游代码。日后如引用源码，先核对固定版本的许可、署名与发布要求。构建时对齐本地已有 Jellyfin 插件的 .NET 10 与 `JellyfinServerDir` 方式。

## 3. 数据与权限

```mermaid
flowchart LR
    A["Row 9 网页 / App"] -->|"选定影片"| B["Row 9 后端"]
    B -->|"校验本人绑定"| C["插件管理接口"]
    C --> D[("个人待播记录")]
    E["播放器"] -->|"请求继续观看"| F["Jellyfin 鉴权与原生查询"]
    F --> G["补入可见的待播项"]
    D --> G
    G --> H["隐藏与剧透过滤"]
    H --> E
    I["已保存的真实进度"] -->|"核实后移除标记"| D
```

**跨端记录只保存在插件侧。** Jellyfin 响应客户端时不回调 Row 9，不依赖公网、TMDB 或客户端安装扩展。Row 9 离线时，已加入的待播仍由服务器提供。

- 沿用 [ViewingProfiles](../../../app/viewing_profiles.py) 的唯一账号绑定和 revision 检查。Row 9 从登录会话取账号，校验「探索」「我的媒体库」、观看开关、服务端类型和绑定。浏览器不指定 Jellyfin 用户。读写前后复查 revision，变化则返回 409 并丢弃旧结果。
- [当前个人清单](../../../web/backend/discover_pages.py)存放在 DiscoveryOption 的 `queue:local:…`。保留该接口和 Emby 流程。新增独立的跨端 API，避免把已有移动端收藏接口扩大成通用写入口。Web 和 iOS 共用同一后端偏好。
- 插件首次在服务器端配对一次。管理接口仅接受 Jellyfin 已认证、管理员明确配对的 Row 9 服务密钥。核对服务身份与获准的用户范围，普通客户端和其他服务密钥均不可代写。密钥只存后端，日志不记密钥、影片名或完整用户标识。[Jellyfin 12.4 的鉴权实现](https://github.com/jellyfin/jellyfin/blob/v12.4/Jellyfin.Api/Auth/CustomAuthenticationHandler.cs#L54-L71)会给 API Key 管理员角色，故单靠管理员角色不足以识别 Row 9。
- 每次绑定生成独立随机 bindingId。插件只读取该 Jellyfin 用户当前激活的一个绑定。解绑、改绑、关闭历史或撤销权限时停用原绑定。远端不可用时，Row 9 立即断开本地访问并记录待撤销操作。明确提示原 Jellyfin 账号可能暂时仍能看到旧待播，重连后优先撤销。激活新绑定时原子失效旧绑定，过期请求不能把旧数据带给新绑定。失效记录不可见，不随新绑定转移。旧数据清理作为单独操作，停用时不直接删除。
- 播放器只走原生鉴权。仅给本人有效会话合并。无用户身份、服务密钥请求、管理员代查或目标用户不一致时，不增加任何条目，保持 Jellyfin 原本的状态码和数据。两个终端共用同一个 Jellyfin 登录时，它们自然共享该用户的列表。

### 建议接口

下表为拟新增的协议。服务端到插件的路径统一以 `/Row9/WatchLater/v1` 开头，普通播放器无需调用。配对、启用与撤销独立于条目读写，已失效的绑定不可通过添加影片重新激活。

| 方法和相对路径 | 约定 |
| --- | --- |
| GET /capabilities | 返回协议版本、目标 Jellyfin 版本、通过检查的路径和开关状态，不枚举用户 |
| PUT /bindings/{bindingId} | 仅配对服务可为指定 Jellyfin 用户激活新绑定，校验上一代绑定并拒绝重放 |
| DELETE /bindings/{bindingId} | 幂等撤销指定绑定的访问和展示，不影响后续新绑定 |
| GET /bindings/{bindingId}/items | 仅返回当前仍有权查看的条目与版本号。显式禁止共享缓存 |
| PUT /bindings/{bindingId}/items/{itemId} | 按可见性和真实观看状态返回 queued、alreadyQueued、inProgress 或 played。重试沿用幂等键 |
| DELETE /bindings/{bindingId}/items/{itemId} | 撤销携带 entryId，仅删同一次加入。重复撤销无副作用，旧请求不能删掉后来重新加入的条目 |

插件数据目录下独立 SQLite 文件保存绑定、条目和短期幂等记录。按 `JellyfinUserId + bindingId + 作品键` 唯一，另存 entryId、选中 ItemId、加入 UTC 时间和稳定序号。电影用 Jellyfin 的版本组标识，单集以单集及其版本组为准。无版本关系时按 ItemId 匹配。禁用片名猜测和跨库 TMDB 合并。插件不修改 jellyfin.db、NFO、媒体文件或全库扫描任务。

## 4. 续播合并

NAS 公开接口描述显示 Jellyfin 12.4.0、标准 Resume、Home Screen Sections 和 Jellyfin Enhanced 隐藏接口。接口存在只能证明服务器提供这条路径，不能证明某台客户端正在使用它。

| 读取路径 | 首版处理 |
| --- | --- |
| [GET /UserItems/Resume](https://github.com/jellyfin/jellyfin/blob/v12.4/Jellyfin.Api/Controllers/ItemsController.cs#L921-L1004) | 主路径，兼容省略 userId 后由登录身份确定用户 |
| [GET /Users/{userId}/Items/Resume](https://github.com/jellyfin/jellyfin/blob/v12.4/Jellyfin.Api/Controllers/ItemsController.cs#L1027-L1049) | 同一套合并规则，单独验证旧路由 |
| [GET /HomeScreen/Section/ContinueWatching](https://github.com/IAmParadox27/jellyfin-plugin-home-sections/blob/6911dac616bd65231134f37484320dd8f3f7751b/src/Jellyfin.Plugin.HomeScreenSections/HomeScreen/Sections/ContinueWatchingSection.cs#L66-L119) | 该扩展会独立查库。识别准确的控制器和分区，按已验证版本的原上限展示，参考实现为 12 项 |
| /Shows/NextUp、普通 /Items 查询、其他首页分区 | 保持原样。混合分区 ContinueWatchingNextUp 需另测，零进度可能被识别为下一集。仅有本地索引的客户端暂不承诺支持 |

通过 [IPluginServiceRegistrator](https://github.com/jellyfin/jellyfin/blob/v12.4/MediaBrowser.Controller/Plugins/IPluginServiceRegistrator.cs) 注册 MVC 动作过滤器。只对以上明确支持的 GET 动作执行后处理。让原生控制器正常执行一次，确认成功且结果是 `QueryResult<BaseItemDto>` 后构造新结果，最后一次性替换。按 [ASP.NET Core 过滤器顺序](https://learn.microsoft.com/en-us/aspnet/core/mvc/controllers/filters?view=aspnetcore-10.0#filter-scopes-and-order-of-execution) 让本插件处于内层，先合并，外层再执行隐藏和剧透保护。顺序无法验证或被其他中间件提前返回时，停用对应路径并提示冲突。

**读取和去重**

1. 用当前 Jellyfin 用户批量查询待播 ID，复用原请求的父库、媒体类型、类型排除、搜索、可见范围、家长控制、首页排除项及正在播放会话规则。校验实际可播放版本。失权、已删或无法核验的条目不返回。按原请求的 fields、图片和 userData 选项生成 DTO。
2. 对同一版本组检查真实进度和已看状态。[12.4 续播查询](https://github.com/jellyfin/jellyfin/blob/v12.4/Jellyfin.Server.Implementations/Item/BaseItemRepository.TranslateQuery.cs#L554-L591)依赖正播放位置。原生版本优先，真实进度存在时不补入第二张。原生进度、播放次数、日期、已看和收藏字段均不写入、不伪造。
3. 订阅 [UserDataSaved](https://github.com/jellyfin/jellyfin/blob/v12.4/MediaBrowser.Controller/Library/IUserDataManager.cs#L20)，对相关用户和作品重新读取已保存状态。播放中暂不重复展示，停止后若没有可续播点也没看完，保留待播。确认有效续播或已看才按 entryId 条件删除。事件丢失时，读取再核验。延迟事件不能误删新一轮待播。

**排序和翻页**

真实续播 R 维持原顺序。待播 Q 按加入时间倒序，同时间用稳定序号。先放 R1，再放 Q1，之后每两部真实续播放一部待播。真实续播用完后追加余下待播。没有 R 时从 Q1 开始。只取一项的客户端会优先看到 R1。

| 输入 | 第 1 页，每页 3 部 | 第 2 页 |
| --- | --- | --- |
| R1、R2、R3、R4 和 Q1、Q2 | R1、Q1、R2 | R3、Q2、R4 |
| 无真实进度，只有 Q1、Q2 | Q1、Q2 | 空 |
| Q1 开始续播，成为最新的 R0 | R0、Q2、R1 | R2、R3、R4 |

按全局顺序切页，避免每页重复插入。零起始索引下，第 i 条真实记录位于 `i + min(|Q|, floor((i+1)/2))`，第 j 条待播位于 `j + min(|R|, 2j+1)`。第 s 项开始的页保留原生响应，必要时按相同过滤条件批量补读其前面最多 |Q| 条真实记录。总数关闭时保持原接口语义，不依赖伪造计数推断末页。总数开启时只增加符合条件且未重复的记录数。下游隐藏后不重新补入被隐藏条目。

所有额外读取使用本地服务。空队列直接返回。异常、超时或未知参数组合原样放行，不能阻塞正常续播。首页不依赖网络回调，不全库遍历，不按条目逐次发 HTTP 请求。

## 5. 先验证最难的假设

**第一步只用一个测试用户和一部零进度电影。** 在隔离的 Jellyfin 12.4 实例中对比插件开关前后，同一账号不固定任何列表。逐项记录请求路径、服务器返回顺序、客户端实际显示、点击起播位置及刷新时机。不得用真实观看历史做试验。

| 对象 | 需要验证的现象 |
| --- | --- |
| Jellyfin Web 原生首页、Home Screen Sections | 两条读取路径分别可见，移出即消失，切账号不串片，Enhanced 隐藏仍然有效 |
| Apple TV 上的 Infuse Direct Mode | 从首页能进入影片并从头看，刷新后还在。只有服务端返回成功不算通过。[Firecore 的说明](https://community.firecore.com/t/infuse-pms-and-jellyfin-continue-watching-only-for-pms/59923)支持以此为首选试点 |
| Infuse Library Mode、NativePlayer | 各自确认是否读取服务端续播、是否过滤零进度或重新排序。记录客户端版本，分别判定支持程度 |
| 异常与回滚 | 无绑定、权限撤销、重复添加、换绑并发、版本切换、误触退出、已看、隐藏、空列表和跨页。关闭插件后原生结果恢复，用户播放数据与测试前一致，主动播放产生的进度除外 |

**验收通过需要同时满足四件事**，即客户端无须额外配置即可看到待播、首次从头播放、产生真实进度后只保留一条、其他用户不可见。若客户端过滤零进度，明确标为该模式不支持。先保留 Row 9 个人清单，再决定是否另做用户主动选择的兼容模式。

**第一项验证是 Infuse 对零进度的处理**。同时核对两条原生路由，再接入自定义首页及隐藏规则，最后接入 Row 9 的账号偏好、四键操作和旧清单逐项转入。安装前备份插件目录与配置，提供全局停用开关和按账号停用能力。停用即可恢复原生响应，卸载不需要修复观看历史。

**本次离线检查覆盖了 56,480 个分页窗口**。以交互演示的完整排序结果为参照，逐项比对空结果、单项页、无上限、末页和越界等情况。检查范围仅覆盖排序、分页模型与模拟交互。插件加载、权限、过滤器顺序、播放事件、真机显示和性能均待联调。
