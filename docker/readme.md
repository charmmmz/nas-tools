## 特点

- 基于alpine实现，镜像体积小；

- fork 镜像在构建阶段打包当前仓库代码，不会在容器启动时从上游仓库覆盖你的改动；

- 镜像层数少；

- 支持 amd64/arm64 架构；

- 更新时拉取 GitHub Container Registry（GHCR）上的新镜像并重建容器；

- 可以以非root用户执行任务，降低程序权限和潜在风险；

- 可以设置文件掩码权限umask。

## 新版 Web 界面

主镜像和 Beta 镜像都在独立的 Node.js 构建阶段打包 Vue 页面。运行时由原有 Flask 服务提供 `/ui/`、`/static/ui/` 和 `/api/web/`，不需要新增容器、端口或密钥。反向代理请把这些路径和原登录页转发至同一实例。

部署包含此改动的镜像后，登录并在用户菜单选择「体验新版界面」。旧版仍在 `/`。如果自行挂载整个 `web/` 或静态资源目录，请确保构建产物和后端来自同一版本，避免覆盖镜像内的新版资源。

### 通过反向代理直接打开新版（可选）

如果 Nginx Proxy Manager 已为 NAStool 配好 HTTPS，且对外端口为 8443，可在该代理主机的「Settings → Custom Nginx Configuration」中追加以下规则。先确认登录后能访问 `/ui/`，并将示例里的 `tool.example.com`、正则中的 `tool[.]example[.]com` 和端口换成实际值。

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

## 创建

**注意**

- 媒体目录的设置必须符合 [配置说明](https://github.com/jxxghp/nas-tools#%E9%85%8D%E7%BD%AE) 的要求。

- umask含义详见：http://www.01happy.com/linux-umask-analyze 。

- 创建后请根据 [配置说明](https://github.com/jxxghp/nas-tools#%E9%85%8D%E7%BD%AE) 及该文件本身的注释，修改`config/config.yaml`，修改好后再重启容器，最后访问`http://<ip>:<web_port>`。

**docker cli**

```
docker run -d \
    --name nas-tools \
    --hostname nas-tools \
    -p 3000:3000   `# 默认的webui控制端口` \
    -v $(pwd)/config:/config  `# 冒号左边请修改为你想在主机上保存配置文件的路径` \
    -v /你的媒体目录:/你想设置的容器内能见到的目录    `# 媒体目录，多个目录需要分别映射进来` \
    -e PUID=0     `# 想切换为哪个用户来运行程序，该用户的uid，详见下方说明` \
    -e PGID=0     `# 想切换为哪个用户来运行程序，该用户的gid，详见下方说明` \
    -e UMASK=000  `# 掩码权限，默认000，可以考虑设置为022` \
    -e NASTOOL_AUTO_UPDATE=false `# fork镜像已打包代码，更新请重新构建镜像` \
    ghcr.io/charmmmz/nas-tools:latest
```

如需固定到当前项目版本，可将镜像标签改为
`ghcr.io/charmmmz/nas-tools:4.0.0`。GitHub Actions 在推送对应的 `v*` Git tag 时发布稳定版。
`main` 开发版使用 `edge` 和 `sha-<提交号>`，`dev` 测试版使用 `beta` 和 `sha-<提交号>-beta`。

向 S3 兼容存储传输文件时，使用镜像自带的 Rclone。为容器配置名为 `NASTOOL` 的
[S3 连接](https://rclone.org/s3/)，用 `rclone lsd NASTOOL:桶名` 验证连通性，再在基础设置或
目录同步规则中选择 Rclone 复制或移动。目的目录以桶名称开头，例如 `/media/movies` 中的桶名是 `media`。

**docker-compose**

新建`docker-compose.yaml`文件如下，并以命令`docker-compose up -d`启动。

```
version: "3"
services:
  nas-tools:
    image: ghcr.io/charmmmz/nas-tools:latest
    ports:
      - 3000:3000        # 默认的webui控制端口
    volumes:
      - ./config:/config   # 冒号左边请修改为你想保存配置的路径
      - /你的媒体目录:/你想设置的容器内能见到的目录   # 媒体目录，多个目录需要分别映射进来，需要满足配置文件说明中的要求
    environment: 
      - PUID=0    # 想切换为哪个用户来运行程序，该用户的uid
      - PGID=0    # 想切换为哪个用户来运行程序，该用户的gid
      - UMASK=000 # 掩码权限，默认000，可以考虑设置为022
      - TZ=Asia/Shanghai
      - NASTOOL_AUTO_UPDATE=false  # fork镜像已打包代码，更新请重新构建镜像
      # iOS Live Activity / APNs 推送配置，需要时取消注释并填写
      # - NASTOOL_MOBILE_PUSH_ENABLED=true
      # - NASTOOL_MOBILE_PUSH_TEAM_ID=你的AppleDeveloperTeamID
      # - NASTOOL_MOBILE_PUSH_KEY_ID=你的APNsKeyID
      # - NASTOOL_MOBILE_PUSH_BUNDLE_ID=com.charm.nastool.mobile
      # - NASTOOL_MOBILE_PUSH_ENVIRONMENT=development
      # - NASTOOL_MOBILE_PUSH_PRIVATE_KEY_FILE=/run/secrets/nastool_apns_auth_key
      # - NASTOOL_MOBILE_PUSH_POLL_INTERVAL_SECONDS=15
    # secrets:
    #   - nastool_apns_auth_key
    restart: always
    network_mode: bridge
    hostname: nas-tools
    container_name: nas-tools

# secrets:
#   nastool_apns_auth_key:
#     file: ./AuthKey_XXXXXXXXXX.p8
```

## iOS Live Activity / APNs 推送配置

如需让 NAS 后端持续推送 iOS Live Activity 下载进度，需要在 Apple Developer 后台创建 APNs Auth Key，并把下载到的 `AuthKey_XXXXXXXXXX.p8` 放到 `docker-compose.yaml` 同目录，然后取消 compose 示例中的 Live Activity 配置注释。

- `NASTOOL_MOBILE_PUSH_TEAM_ID`：Apple Developer Team ID。
- `NASTOOL_MOBILE_PUSH_KEY_ID`：APNs Auth Key 的 Key ID。
- `NASTOOL_MOBILE_PUSH_BUNDLE_ID`：iOS App Bundle ID，当前为 `com.charm.nastool.mobile`。
- `NASTOOL_MOBILE_PUSH_ENVIRONMENT`：Xcode 直接部署的 Debug 包使用 `development`；TestFlight/App Store/Release 包使用 `production`。
- `NASTOOL_MOBILE_PUSH_PRIVATE_KEY_FILE`：容器内 `.p8` 密钥文件路径，推荐使用 `/run/secrets/nastool_apns_auth_key`。
- `NASTOOL_MOBILE_PUSH_POLL_INTERVAL_SECONDS`：NAS 查询下载进度并推送 Live Activity 的间隔，默认 `15` 秒。

环境变量会覆盖数据库里的 `MobilePush` 设置，因此重新部署镜像或重建容器后不需要再进容器手动写配置。修改这些变量后建议重建/重启容器，让定时推送任务按新配置启动。

## 后续如何更新

- fork 镜像已打包仓库代码。代码修改后，重新构建并推送镜像，然后在 NAS 上重新拉取镜像并重建容器。

## 关于PUID/PGID的说明

- 如在使用诸如emby、jellyfin、plex、qbittorrent、transmission、deluge、jackett、sonarr、radarr等等的docker镜像，请保证创建本容器时的PUID/PGID和它们一样。

- 在docker宿主上，登陆媒体文件所有者的这个用户，然后分别输入`id -u`和`id -g`可获取到uid和gid，分别设置为PUID和PGID即可。

- `PUID=0` `PGID=0`指root用户，它拥有最高权限，若你的媒体文件的所有者不是root，不建议设置为`PUID=0` `PGID=0`。

## 如果要硬连接如何映射

参考下图，由imogel@telegram制作。

![如何映射](volume.png)
