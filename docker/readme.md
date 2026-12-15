# 用 Docker 部署 Row 9

Row 9 的[容器镜像](https://github.com/users/charmmmz/packages/container/package/row9)已迁至 **`ghcr.io/charmmmz/row9`**。新版 Web 使用 `ghcr.io/charmmmz/row9:edge`。

GitHub Actions 发布 Linux amd64 和 arm64 两种架构。镜像已经包含代码，请保持 `NASTOOL_AUTO_UPDATE=false`。

| 想部署的版本 | 选择的标签 |
| --- | --- |
| 新版 Web、配套 iOS 服务端 | `edge`，随 `main` 更新，或用 `sha-<12 位提交号>` 固定一次构建 |
| 稳定版 | 当前版本使用 `ghcr.io/charmmmz/nas-tools:4.0.0`，仅含经典界面 |
| 测试分支 | `dev` 构建使用 `beta` 和 `sha-<12 位提交号>-beta` |

只有与 `version.py` 匹配的正式 `v*` 标签才会发布对应的版本镜像并更新 `latest`。

## 迁移已有部署

- 使用开发版时，将 `image` 从 `ghcr.io/charmmmz/nas-tools:edge` 改为 `ghcr.io/charmmmz/row9:edge`。先拉取新镜像，备份 `/config`，再[只重建这个服务](#更新与回退)。如果配置了 `pull_policy: never`，请先在部署主机运行 `docker pull ghcr.io/charmmmz/row9:edge`。
- 已有稳定版用户可以继续使用旧地址。新地址的 `latest` 会随下一次正式发布生成。请勿直接用开发版示例覆盖现有稳定版的配置。
- 旧镜像保留用于回退，旧地址的 `edge` 不再更新。需要旧的固定提交镜像时，请保留完整旧地址。镜像名变化不需要改 Compose 服务名、容器名、端口、网络、挂载、`NASTOOL_*` 环境变量或容器内的 `/nas-tools` 路径。

## 新版 Web 界面

在包含新版资源的镜像中，Flask 同时提供 `/ui/`、`/static/ui/` 和 `/api/web/`。反向代理请把这些路径和原登录页转发至同一实例，无需增加端口。登录后在用户菜单选择「体验新版界面」，或直接访问 `/ui/`。经典界面默认位于 `/`。

如果自行挂载整个 `web/` 或静态资源目录，请确保资源和后端来自同一版本，以免覆盖镜像里的新版页面。

### 可选的多语言片库搜索

仅在已接入 Jellyfin 且插件维护多语言索引时启用。NAStool 使用现有索引，不执行建索引、写文档或更改匹配设置的管理操作。使用其他媒体服务器或没有配置搜索引擎时仍从同步片库查找。反向代理需将 `/api/v1/search/films` 转发给 NAStool，并保留会话和移动端的 Authorization 请求头。

1. 让两个容器通过内部网络互通。使用两个 Compose 项目时可创建共享网络 `docker network create --internal media-search`，在两个项目的顶层 `networks` 下声明 `media-search: {external: true}`。只将 NAStool、Meilisearch 加入该网络，同时保留各自原有的网络。无需向宿主机或公网发布 7700 端口。
2. 为 NAStool 新建专用密钥，仅允许对指定 Jellyfin 索引执行 `search`。在新版 Web 的「管理与设置 → 片库搜索引擎」中填写内部服务地址（例如 `http://meilisearch:7700`）、实际索引名称及专用密钥。测试成功后保存，配置会写入与 `config.yaml` 同目录的 `library-search.json`，仅文件属主可读写。持久化并保护此目录及其备份。
3. 用一部已同步的电影和一部剧集核对中文、英文和原名。插件需支持以 `guid` 关联 Jellyfin 条目，并已将 `name`、`sortName`、`originalTitle` 和 `localizedSearchTitles` 设为可搜索字段。超出单次上限时，服务端按类型、父目录拆分搜索。无法取全时会提示结果不完整。
4. 要停用时，将引擎改回「本地搜索」并保存。彻底移除时再撤销专用密钥，移除两个服务对该网络的引用。使用新版本前的镜像时，已有搜索配置文件会被忽略。

### 通过反向代理直接打开新版（可选）

如果 Nginx Proxy Manager 已为 Row 9 配好 HTTPS，且对外端口为 8443，可在该代理主机的「Settings → Custom Nginx Configuration」中追加以下规则。先确认登录后能访问 `/ui/`，并将示例里的 `tool.example.com`、正则中的 `tool[.]example[.]com` 和端口换成实际值。

```nginx
# 浏览器误用 HTTP 访问 TLS 端口时，保留原路径和查询参数。
error_page 497 =307 https://tool.example.com:8443$request_uri;

# 登录表单也提交到 /，仅跳转不带查询参数的 GET 和 HEAD。
set $nastool_entry "$http_host|$request_method|$request_uri";
set $nastool_home /ui/;
if ($http_referer ~* "^https://tool[.]example[.]com:8443/ui/") {
    set $nastool_home /?next=index;
}
if ($nastool_entry ~* "^tool[.]example[.]com:8443[|](GET|HEAD)[|]/$") {
    return 302 https://tool.example.com:8443$nastool_home;
}
```

保存后访问 `tool.example.com:8443`，登录后应进入新版。「返回原版」通过同站来源识别，浏览器隐藏来源时可直接访问 `https://tool.example.com:8443/?next=index`。移除上述规则即可恢复默认入口。

## 创建容器

### Docker Compose

复制 [compose.yml](compose.yml) 到 NAS 上的独立目录，按实际环境调整以下设置。

1. 示例默认使用开发版 `edge`。如需经典界面的稳定版，请按上表指定完整的 4.0.0 镜像地址。
2. 将 `./config` 指向专用的持久化配置目录。启动脚本会调整该目录的文件所有者，请勿把媒体目录或其他应用的配置映射到 `/config`。
3. 用实际媒体目录替换占位路径。要使用硬链接，请挂载下载目录和媒体库的共同父目录，例如 `/srv/media:/data`。将 `PUID` 和 `PGID` 设为拥有相应权限的用户和组。
4. 示例向宿主机发布 3000 端口。首次配置时限制在可信网络内，先修改管理员密码，再配置远程访问。

```sh
docker compose -f compose.yml up -d
```

### Docker CLI

以下示例只允许本机访问。请先将 `/srv/media` 换成自己的媒体目录，并使用拥有读写权限的账号。已用 Compose 部署的实例无需再运行这条命令。

```sh
mkdir -p row9-config
docker run -d --name row9 --restart unless-stopped \
  -p 127.0.0.1:3000:3000 \
  -v "$PWD/row9-config:/config" \
  -v /srv/media:/data \
  -e PUID="$(id -u)" -e PGID="$(id -g)" -e UMASK=022 \
  -e NASTOOL_AUTO_UPDATE=false \
  ghcr.io/charmmmz/row9:edge
```

全新配置的初始账号是 `admin`，密码是 `password`。在浏览器访问 `http://主机地址:3000/`，登录后按[配置指南](../docs/configuration.md)接入媒体服务器和下载器。

### Rclone 与 S3

向 S3 兼容存储传输文件时，使用镜像自带的 Rclone。为容器配置名为 `NASTOOL` 的
[S3 连接](https://rclone.org/s3/)，用 `rclone lsd NASTOOL:桶名` 验证连通性，再在基础设置或
目录同步规则中选择 Rclone 复制或移动。目的目录以桶名称开头，例如 `/media/movies` 中的桶名是 `media`。

## iPhone 与 iPad 局域网发现

1. 在新版 Web「管理与设置 → 服务器访问」填写服务器名称。可选的「外网访问地址」与通知链接共用 `app.domain`，请填内外网都可访问的 HTTPS 服务根地址，例如 `https://row9.example.com:8443`，不加 `/ui/`。留空时仅广播局域网地址。
2. 在可信网络中开启「允许局域网发现」并保存。默认关闭。开启后，同一网络可通过 Bonjour（`_row9._tcp`）看到服务器名、服务标识、局域网地址和有效的外网地址。反向代理需放行只返回服务标识的 `GET /api/web/discovery`，片库和设置仍需登录。
3. iPhone 或 iPad 首次打开登录页时允许访问本地网络，选择「附近的 Row 9」中的服务器。App 会先核对 HTTPS 地址返回的服务标识。核对失败时可自行选择局域网地址。使用 HTTP 前请确认网络可信，密码会通过未加密的连接发送。

发现依赖局域网 IPv4 和 mDNS 多播（UDP 5353）。Compose 示例的桥接网络通常只在容器网络内广播，映射 Web 端口不会转发多播。可直接在 App 中手动填写外网地址。需要自动发现时，可让容器接入有独立局域网地址的网络，或在 Linux 上采用主机网络并移除 `ports` 映射。调整前检查端口冲突、反代目标和其他容器的互连。无需向公网开放 5353。

开启发现后，配置目录中的 \`row9-discovery.id\` 用于保持局域网主机名稳定。迁移同一台服务器时保留它，复制配置来启动另一台独立服务器时请排除此文件。

登录后可在设置中「断开连接」切换服务器。要删除本机记录，在登录页的「已保存的服务器」中进入管理，可单独清除凭证或忘记整台服务器。

## iOS Live Activity / APNs 推送配置

新版 App 使用 `com.charm.row9`。如果已为旧版显式配置推送，请同步更新 `MobilePush.bundle_id` 或 `NASTOOL_MOBILE_PUSH_BUNDLE_ID`，并确认 APNs 密钥允许新主题。TestFlight 使用 `production`。安装新 App 后重新登录并允许通知，新旧应用的设备令牌不可互换。

如需让 NAS 后端持续推送 iOS Live Activity 下载进度，需要在 Apple Developer 后台创建 APNs Auth Key，并把下载到的 `AuthKey_XXXXXXXXXX.p8` 放到 `compose.yml` 同目录，然后启用 [Compose 示例](compose.yml) 中的推送环境变量、服务级 secrets 和顶层 secrets。

- `NASTOOL_MOBILE_PUSH_TEAM_ID`：Apple Developer Team ID。
- `NASTOOL_MOBILE_PUSH_KEY_ID`：APNs Auth Key 的 Key ID。
- `NASTOOL_MOBILE_PUSH_BUNDLE_ID`：iOS App Bundle ID，当前为 `com.charm.row9`。
- `NASTOOL_MOBILE_PUSH_ENVIRONMENT`：Xcode 直接部署的 Debug 包使用 `development`；TestFlight/App Store/Release 包使用 `production`。
- `NASTOOL_MOBILE_PUSH_PRIVATE_KEY_FILE`：容器内 `.p8` 密钥文件路径，推荐使用 `/run/secrets/nastool_apns_auth_key`。
- `NASTOOL_MOBILE_PUSH_POLL_INTERVAL_SECONDS`：NAS 查询下载进度并推送 Live Activity 的间隔，默认 `15` 秒。

环境变量会覆盖数据库里的 `MobilePush` 设置，因此重新部署镜像或重建容器后不需要再进容器手动写配置。修改这些变量后建议重建/重启容器，让定时推送任务按新配置启动。

## 更新与回退

1. 记录正在运行的镜像标签及摘要。停服备份完整的 `/config`，包括配置和数据库。升级时保留原有挂载。
2. 在 Compose 目录执行下列命令。使用 NAS 管理界面时，在对应项目中拉取镜像并重新创建 Row 9 服务。

   ```sh
   docker compose -f compose.yml pull nas-tools
   docker compose -f compose.yml up -d --no-deps nas-tools
   ```

3. 登录后检查片库和下载器。从旧版切到新版时，请为成员重新[绑定媒体账号](../frontend/README.md#观看与推荐)，并在片库手动同步一次。切回经典界面只需回到 `/`。
4. 需要回退服务端时，停服后配套恢复旧镜像和同一时点的配置、数据库。旧版本没有新版的个人数据隔离，请先限制为管理员访问。

## 文件权限与硬链接

在宿主机以媒体文件所有者身份运行 `id -u` 和 `id -g` 获取 UID、GID。下载器、Row 9 和媒体服务器需要对相应目录具备权限。示例中的 `PUID=0` 和 `PGID=0` 表示 root，请优先使用拥有所需权限的普通用户。可以用 `UMASK` 设置新文件的权限掩码。

下图由 imogel 提供，示意如何挂载共同父目录。

![硬链接目录挂载示例](volume.png)
