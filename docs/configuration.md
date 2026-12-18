# Row 9 配置指南

首次部署先看 [Docker 安装](../docker/readme.md)。本指南按「先看到片库，再接入自动化」的顺序配置。登录后点右上角头像，进入「管理与设置」。

## 连接媒体库

1. 在「基础设置」修改初始管理员密码，填入自己的 [TMDB API Key](https://www.themoviedb.org/settings/api)，保存后按页面提示重启。请勿把密钥、Cookie、数据库或完整配置发到公开仓库。
2. 在「媒体服务器」里配置 Jellyfin、Emby 或 Plex，使用容器能访问的地址。例如，分开部署的两个容器通常不能用 `localhost` 互相访问。手机和浏览器用的外部访问地址可以单独配置。
3. 在媒体服务器里选对电影和剧集目录。启用二级分类时，把分类目录也加到对应媒体库。进入 `/ui/#/library`，点击「同步片库」，确认一部电影和一季剧集能被找到。Jellyfin 和 Emby 的首次手动同步还会补全影音规格，Plex 只展示可确认的信息。
4. 在「用户与权限」为每个 Row 9 账号分配对应的 Jellyfin 或 Emby 用户。个人推荐和续播需要这项绑定，未绑定时仍可按权限浏览共享馆藏。详见[观看与推荐](../frontend/README.md#观看与推荐)。

可选的媒体服务器回调路径分别为 `/jellyfin`、`/emby` 和 `/plex`。Jellyfin 开启 Webhook 插件后，可将 `ItemAdded` 和 `ItemDeleted` 事件以 JSON 发送到 Row 9 的 `/jellyfin`，让服务器增删媒体时更新馆藏索引。

Jellyfin 的入库通知和定时同步都会核对馆藏清单。Row 9 只为新增、变更或缺少规格的电影按 ID 读取影音信息。Jellyfin 还在分析时，Row 9 会依次等待 30 秒、2 分钟、5 分钟重试，仍未就绪的电影留到下次同步。需要重建全部电影和分集的规格索引时，可在 Web 片库手动点「同步片库」。

「动态」里的画质标识在下载和整理阶段取自资源标注。确认入库后，有「我的媒体库」权限的账号可以看到与任务文件匹配的 Jellyfin 规格。多文件任务只显示各文件共有的标识。旧索引无法区分多个版本时，相关标识会留空，下一次手动同步片库后可重新匹配。查看动态不会触发全库扫描。

### TMDB 资料语言

管理员在 Web「管理与设置 → 媒体与整理 → TMDB 缓存 → 编辑配置 → 匹配与分类」里选择「资料语言」（`app.tmdb_language`）。默认简体中文，也可选择繁体中文、英语或日语。保存后重新打开页面，后台任务如仍用旧语言，按保存提示重启服务。

Web、iPhone 和 iPad 共用这一项设置。它决定 Row 9 向 TMDB 请求影片、剧集、榜单和人物资料时使用的语言。院线和流媒体的地区单独选择。缺少译名时保留原名，缺少人物简介时直接显示作品。更改设置不会改写媒体库已有的元数据。

### 剧照智能取景

Web、iPhone 和 iPad 根据画面主体调整取景位置。电影票的剧照区域固定为 2.6:1，人物分散时会缩小原图，用模糊背景填满空白。竖版海报不参与取景。更新服务端和客户端后生效，源码部署需先更新 `requirements.txt` 中的依赖。

默认在 Row 9 本地分析亮度和边缘分布。已有 Immich ML 的用户可为 **Row 9 服务端** 设置环境变量 `ROW9_IMMICH_ML_URL=http://immich-machine-learning:3003`。这是示例服务名，请填写 Row 9 容器可访问的内网地址，不带 `/predict`。两个服务可以额外加入同一个私有 Docker 网络，保留各自原有网络。只需连接 Row 9 与机器学习容器，无需接入 Immich 数据库、相册或存储卷。[Immich ML 不提供身份验证](https://docs.immich.app/guides/remote-machine-learning/)，请勿将端口发布到公网。

启用后，Row 9 会把最长边不超过 780 像素的剧照预览发给检测服务，使用 `buffalo_l` 检测人脸位置。不会请求人物身份识别，也不会导入相册。未检测到可靠人脸或服务不可用时改用本地分析。移除环境变量并重启 Row 9 即可停止发送预览。

取景只处理客户端请求或首页预取的图片，不扫描媒体库。首次显示可使用默认构图，结果在下次加载时生效。配置目录下的 `cache/framing.sqlite3` 只保存图片摘要、取景坐标和有效期，通常可复用 90 天。更换剧照后，新的图片内容会触发重新分析。原始图片和媒体库元数据保持不变。

#### 可选的 SigLIP2 混合取景

混合取景优先保留人脸和头部留白，再根据 SigLIP2 的局部响应扩展画面。没有检测到人脸时，按 75% 语义区域、25% 对比度区域确定取景范围。未设置 `ROW9_IMMICH_ML_URL` 时也可以单独使用语义取景，但没有人脸保护。

Immich 的搜索接口只返回整图向量。Row 9 用独立进程只读加载已有的视觉模型，通过本机 Unix 套接字收取 384 × 384 的 RGB 预览，返回取景坐标。该进程使用 CPU，需额外预留约 2–3 GiB 内存。它不需要网络、相册、数据库或外部端口。只支持 `ViT-SO400M-16-SigLIP2-384__webli/v2/visual` 这一版导出，目录下需有可读的 `model.onnx` 和 `model.safetensors`。请使用可信模型，勿指向 `openvino` 编译缓存。

使用 Docker Compose 时，先确认 Row 9 服务端镜像包含此功能。保留现有挂载及网络，在主服务的 `environment` 中设置上述人脸检测地址。以下示例从源码仓库根目录运行，沿用已有的项目名和主服务名。若主服务名不是 `nas-tools`，同步修改[取景叠加配置](../docker/compose.framing.yml)中的服务名。将示例路径替换成宿主机上模型目录的绝对路径。

```sh
export ROW9_SIGLIP_VISUAL_DIR=/path/to/model-cache/clip/ViT-SO400M-16-SigLIP2-384__webli/v2/visual
docker compose -f docker/compose.yml -f docker/compose.framing.yml up -d --build
```

叠加配置会在 Row 9 设置 `ROW9_FRAMING_SOCKET=/run/row9-framing/frame.sock`，只让两个容器共享套接字卷。容器以 UID 65534 读取模型。若使用其他 Compose 文件，请将 `build` 路径指向仓库的 `docker/framing`。源码部署可在独立的 Python 3.12 环境安装 `docker/framing/requirements.txt`，运行 `python docker/framing/server.py --model "$ROW9_SIGLIP_VISUAL_DIR" --socket /私有目录/frame.sock`，将 Row 9 的 `ROW9_FRAMING_SOCKET` 设为同一路径并重启。套接字目录仅供这两个进程访问。

语义进程不可用时沿用人脸或对比度取景。已配置的人脸服务发生故障时，暂用对比度取景。故障期间的结果只缓存 5 分钟。移除 `ROW9_FRAMING_SOCKET` 并重启 Row 9 即可切回原取景方式，两种模式的缓存相互独立。

### 视频和音轨参数

在 Web、iPhone 或 iPad 打开「版本与文件」时，Row 9 先显示 Jellyfin 或 Emby 提供的参数，再用 MediaInfo 只读检查当前选中的文件。切换版本或单集时单独核对。读取结果缓存在配置目录的 `cache/streams.sqlite3`，文件变更后会重新读取。这个过程不会触发全库扫描，也不会修改播放默认音轨。

Docker 镜像已包含 MediaInfo。直接运行源码时，可将 `mediainfo` 命令放进 Row 9 服务进程的 `PATH`。在媒体库设置中填写 Row 9 可读取的电影、剧集或动漫目录（`movie_path`、`tv_path`、`anime_path`）。容器内的目录需能唯一对应到媒体服务器中的文件。缺少命令、文件不可读或音轨无法匹配时，只显示已确认的参数。动态对象数和高度声道数取自具体音轨，单凭 7.1 标识无法确定这两项。

## 下载目录与整理方式

先在下载器设置里添加 qBittorrent、Transmission 等服务，测试连接。下载器上报的完成路径必须能映射到 Row 9 容器内的实际文件。建议用一份测试文件核对路径和权限。

例如，把宿主机的 `/srv/media` 一次挂到容器的 `/data`，让下载器和 Row 9 都能看到下面两个目录。

```text
/data/
├── downloads/     下载器完成目录
└── library/       媒体服务器扫描目录
    ├── Movies/
    └── TV/
```

| 方式 | 使用前核对 |
| --- | --- |
| 硬链接 | 适合保留原文件做种。源和目标必须位于同一文件系统，容器应挂载共同父目录。 |
| 复制 | 保留原文件，目标目录还需要一份存储空间。 |
| 软链接 | 播放端也必须能解析链接指向的路径。 |
| 移动 | 改变原文件的位置，可能中断做种。 |
| Rclone | 先挂载 Rclone 配置并验证远端连接，支持远端复制或移动。 |

在「目录同步」里选择要监控的完成目录和整理方式。避免对同一路径同时启用下载完成整理和目录监控，以免重复处理。给下载中的文件单独留一个目录，或用最小文件大小等条件限制自动整理范围。

## 检索与订阅

- 配置内建索引器，或填写 Jackett / Prowlarr 地址和 API Key。在站点维护里为有权访问的站点配置 RSS 和认证信息。
- 先手动检索一个片名，核对年份、季集和本地已有版本。再在「追更」里按季订阅，设置分辨率、片源和站点。共享订阅的变更会影响其他账号。
- 需要字幕时，可在字幕设置里配置 Assrt，在「片库」选中作品，打开字幕管理，按片名、年份和语言核对候选。

### iPhone 和 iPad 订阅设置

同时更新 App 和服务端。账号需要「资源搜索」和「订阅管理」权限。点影片详情的「订阅」，或在「追更」点加号搜索作品，选好条件再确认。点「已订阅」可修改或取消当前电影或当前季。旧服务端继续使用原来的订阅入口。

- 有「我的媒体库」权限时，已入库的电影默认洗版。剧集按 Jellyfin 或 Emby 的实际分集判断。已收齐默认洗版，部分入库默认补缺，未入库只需选起始集。无法核对馆藏时，不会自动开启洗版。
- 可跨季勾选，逐季点右侧箭头调整起始集和洗版。「只选未收齐」跳过已订阅、已收齐和状态不明的季。一次选中的各季共用分辨率、片源、音轨、站点、发布组和关键词，保存后按季独立管理。
- 「更多条件」里的「自动订阅新季」对整部剧生效。每 6 小时随订阅资料刷新检查 TMDB，用开启时保存的条件订阅有集数信息的新季，从第 1 集开始，默认不洗版。单独取消某一季不会关闭这项设置。如需停用，在这部剧的订阅设置里关闭开关并保存。

## 消息与远程控制

只启用需要的通道。先测试单向通知，再配置接收消息的回调。远程控制可以提交真实任务，请限制允许操作的用户。

- **企业微信**　在[管理后台](https://work.weixin.qq.com/)创建自建应用。将企业 ID、应用 Secret 和 AgentId 填入消息通知设置。配置接收消息时，将 Token 和 EncodingAESKey 填入同一通道，重启后在企业微信验证 `https://你的域名/wechat`。按企业设置配置可信 IP。向应用发送片名可能触发下载。
- **Telegram**　配置 Bot 和可访问的服务地址。使用 Webhook 时确认 HTTPS 证书和外部端口可用。命令可在 BotFather 中设置。
- **Slack 与 Synology Chat**　配置对应应用或机器人。服务与 Row 9 位于不同主机时，检查回调地址和访问限制。

<details>
<summary>常用机器人命令</summary>

| 命令 | 操作 |
| --- | --- |
| `/rss` | RSS 订阅 |
| `/ssa` | 订阅搜索 |
| `/ptt` | 下载文件转移 |
| `/ptr` | 自动删种 |
| `/pts` | 站点签到 |
| `/udt` | 系统更新 |
| `/tbl` | 清理转移缓存 |
| `/trh` | 清理 RSS 缓存 |
| `/rst` | 目录同步 |
| `/db` | 豆瓣想看 |
| `/utf` | 重新识别 |

</details>

## 整理已有文件

管理员可在「运行与维护 → 调度」手动运行已配置的目录同步。对于临时目录，也可以在容器内执行下列命令。它会实际创建硬链接，请先挑一个测试目录，并将 `row9` 换成实际容器名。

```sh
docker exec -it row9 python3 /nas-tools/app/filetransfer.py \
  -m link -s /data/downloads/sample -d /data/library/Movies
```

省略 `-d` 时，按配置中的电影、电视剧和动漫目录分流。遇到同名文件，先核对来源和目标，再决定如何处理。已有硬链接的核对方法见[整理历史路径预览](transfer-history-path-preview.md)。

## 源码运行

服务端使用 Python 3.10，前端使用 Node.js 22.12 或更新的 22.x 版本。安装系统依赖时可参考 [Dockerfile](../docker/Dockerfile) 和 [Alpine 软件包清单](../package_list.txt)。不同系统的依赖包名可能不同。

```sh
git clone --recurse-submodules https://github.com/charmmmz/row9.git
cd row9
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install 'pip<24' 'setuptools<66' 'wheel<0.42' 'cython<3'
python -m pip install --no-build-isolation -r requirements.txt
(cd frontend && npm ci && npm run build)
mkdir -p "$HOME/.config/row9"
export NASTOOL_CONFIG="$HOME/.config/row9/config.yaml"
python run.py
```

已有本地克隆可用 `git remote set-url origin https://github.com/charmmmz/row9.git` 更新远端。使用 SSH 的克隆可改为 `git@github.com:charmmmz/row9.git`。

保留 `NASTOOL_CONFIG` 等环境变量原名。配置和数据库放在源码目录之外，勿提交到 Git。首次运行或更新前端后，请在 `frontend/` 运行 `npm ci` 和 `npm run build`。缺少完整构建时，`/ui/` 会显示修复提示并返回 HTTP 503。Windows 用户可通过 Docker Desktop 或 WSL2 运行，目前没有受支持的 Row 9 独立 EXE 或群晖安装包。
