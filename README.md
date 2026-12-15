<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/static/img/row9/wordmark-dark.webp">
    <img src="web/static/img/row9/wordmark-light.webp" width="248" alt="Row 9">
  </picture>
</p>

<p align="center"><strong>给自己的家庭影院，留一个好座位。</strong></p>
<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="frontend/README.md">Web 使用指南</a> ·
  <a href="ios/NASTOOLMobile">iPhone 与 iPad</a> ·
  <a href="docker/readme.md">Docker 部署</a> ·
  <a href="CHANGELOG.md">更新日志</a>
</p>

**Row 9 是一款自托管的影视管理工具。** 你可以从家里的片库找一部今晚想看的电影，看看追的剧还缺哪几集，或在下载前把新片源和已有版本放在一起比较。Row 9 负责检索、订阅和整理，播放交给 Jellyfin、Emby 等媒体服务器。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/screenshots/row9-desktop-home-dark.webp">
  <img src="docs/images/screenshots/row9-desktop-home.webp" width="100%" alt="Row 9 的发现页，左侧展示《星际穿越》剧照，右侧是片库精选，下方是最近入库">
</picture>

## 从 NAStool 到 Row 9

Row 9 从 **2023 年的 [NAStool v2.9.1](https://github.com/charmmmz/row9/tree/v2.9.1)** 延续而来，由我们独立维护。原作把 RSS 订阅、下载器、文件识别、重命名和硬链接串在了一起。接手后，我们先做了原生 iOS 客户端，又把看片、追更和整理放进同一套 Web 界面。

| 阶段 | 这一版带来了什么 |
| --- | --- |
| [3.0.1](CHANGELOG.md#301---2026-07-26) | 首次独立发布。新增原生 iOS 客户端、下载实时进度、Trakt 推荐、多来源评分和 Assrt 字幕，改进 Emby 同步。 |
| [3.1 系列](CHANGELOG.md#312---2026-07-28) | 重做经典 Web 导航、搜索和字幕页。开始从自己的片库推荐电影，可以续看、隐藏推荐，或直接打开媒体服务器。 |
| [3.2.0](CHANGELOG.md#320---2026-07-29) | Web 和 iOS 共用推荐片单和反馈。支持本机实时活动，远程推送默认关闭。 |
| [4.0.0](CHANGELOG.md#400---2026-12-10) | Jellyfin 可在媒体增删时通知同步。支持按音轨找版本、给 qBittorrent 新任务切换下载盘、限定自动整理目录，删除前可核对硬链接。 |
| [当前 main](CHANGELOG.md#unreleased) | 启用 Row 9 品牌。新版 Vue 界面和原生 iOS 客户端加入版本比较、下载确认、个人动态和按账号隔离的观看记录。 |

## 在 Row 9 里看一部电影

- **挑片**　从「发现」继续上次的进度，或按 `⌘ K` / `Ctrl K` 搜片名。详情里能看到家里已有的版本、音轨和字幕。
- **追更**　在周历或月历里找已播但缺少的集数。选中整季资源时，先核对已有分集和正在下载的任务。
- **选版本**　把库内版本和最多两个候选并排看。点开推荐分，可以知道分差来自片源、画质、音轨还是做种情况。
- **确认下载**　检查下载盘、剩余空间和目标路径，再选仅下载或硬链接入库。遇到同名文件时保留原文件。
- **看结果**　在「动态」跟踪同一个任务。下载器完成、文件整理完成、媒体服务器确认入库，分别有记录。

<p align="center">
  <img src="docs/images/screenshots/row9-phone-light.webp" alt="iPhone 连接媒体库" width="30%">
  <img src="docs/images/screenshots/row9-phone-home-dark.webp" alt="iPhone 深色模式下的片库精选和原生标签栏" width="30%">
  <img src="docs/images/screenshots/row9-phone-ticket.webp" alt="放映员 99 的电影票，第 9 排第 9 座" width="30%">
</p>

**第 9 排，第 9 座。** 标志上穿蓝衬衫的猫叫 99，她是 Row 9 的放映员。点一下登录页的山景，就能找到她的电影票。

## 快速开始

**想试用截图中的界面，请选 `edge`，登录后打开 `/ui/`。** 新镜像地址为 **`ghcr.io/charmmmz/row9`**。从旧镜像迁移时，保留配置、端口和媒体挂载，只需[更换镜像地址](docker/readme.md#迁移已有部署)。

| 镜像标签 | 适用场景 |
| --- | --- |
| `edge` | 跟随 `main` 的开发版，包含新版 Web。可用 `sha-<12 位提交号>` 固定构建。 |
| 稳定版 | 当前稳定版仍为 `ghcr.io/charmmmz/nas-tools:4.0.0`（经典界面）。新地址的 `latest` 将在下一次正式发版时提供。 |

在本机用空目录试跑，以下命令只把端口开放给本机，暂不挂载已有媒体。

```sh
mkdir -p row9-config
docker run -d --name row9 \
  -p 127.0.0.1:3000:3000 \
  -v "$PWD/row9-config:/config" \
  -e PUID="$(id -u)" -e PGID="$(id -g)" \
  -e NASTOOL_AUTO_UPDATE=false \
  ghcr.io/charmmmz/row9:edge
```

1. 打开 [本机登录页](http://127.0.0.1:3000/)。全新配置的初始账号为 `admin`，密码为 `password`。先修改密码，再开放局域网访问。
2. 在经典界面配置 TMDB 和媒体服务器。进入 [新版片库](http://127.0.0.1:3000/ui/#/library)，点「同步片库」。使用 Jellyfin 或 Emby 时，可为每个登录账号绑定各自的媒体用户。
3. 要在 NAS 上长期运行，按 [Docker 部署指南](docker/readme.md) 挂载下载目录和片库，再按 [配置指南](docs/configuration.md) 接入下载器、订阅和通知。升级已有实例前先备份完整的 `/config`。

## 客户端与开发

- **iPhone 和 iPad**　[原生 SwiftUI 工程](ios/NASTOOLMobile) 支持 iOS / iPadOS 17 及以上。自行构建需配置签名。查看 [iPad 界面](docs/images/screenshots/row9-pad-home.webp)、[构建说明](docs/ios-testflight.md) 和 [隐私说明](docs/ios-privacy.md)。
- **Web 与服务端**　Flask 同时提供经典界面、新版 Vue 3 界面和 API。参见 [源码运行](docs/configuration.md#源码运行)、[前端开发](frontend/README.md#本地开发) 和 [更新日志规范](docs/changelog-workflow.md)。
- **容器**　[GitHub Actions](https://github.com/charmmmz/row9/actions/workflows/build.yml) 为 Linux amd64 和 arm64 构建[多平台镜像](https://github.com/users/charmmmz/packages/container/package/row9)。

## 致谢与许可

感谢 **jxxghp** 和所有 NAStool 贡献者留下的代码、文档和社区经验。感谢 [nevinee](https://github.com/devome) 完善 Docker 构建、[tbc0309](https://github.com/tbc0309) 适配群晖套件，以及 [Tabler](https://github.com/tabler/tabler)、[anitopy](https://github.com/igorcmoura/anitopy)、[tmdbv3api](https://github.com/AnthonyBloomer/tmdbv3api)、[python-plexapi](https://github.com/pkkid/python-plexapi)、[qbittorrent-api](https://github.com/rmartin16/qbittorrent-api) 和 [transmission-rpc](https://github.com/Trim21/transmission-rpc) 等开源项目。

Row 9 沿用 [GNU AGPL v3](LICENSE.md)。请仅处理你有权访问和管理的内容。
