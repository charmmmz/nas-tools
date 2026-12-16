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
