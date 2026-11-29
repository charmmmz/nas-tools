# Gorse 试验栈

这套 Compose 用于验证 NASTOOL + Emby 的馆内电影个性化推荐。它只启动 Gorse
及其 MySQL 数据库，尚未把 NASTOOL 的媒体库和观看记录同步给 Gorse。

## 服务

| 服务 | 默认地址 | 用途 |
| --- | --- | --- |
| Gorse Dashboard | `http://NAS_IP:8088` | 查看数据、任务和节点状态 |
| Gorse API | `http://NAS_IP:8087` | NASTOOL 写入影片/反馈并读取推荐 |
| MySQL | 仅 Compose 内部网络 | 持久化 Gorse 数据与缓存 |

镜像固定为 Gorse `0.5.11` 和 MySQL `8.4.10`，均支持 amd64 与 arm64。

## 启动

```sh
cd docker/gorse
cp .env.example .env
```

用不同的随机值替换 `.env` 中全部 `replace-*` 字段。可以逐个生成：

```sh
openssl rand -hex 32
```

数据库密码需要同时出现在 MySQL 环境变量和连接字符串中，因此请使用字母与数字组成的
随机值，避免 `@`、`:`、`/` 等需要 URL 编码的字符。

检查配置并启动：

```sh
docker compose --env-file .env config
docker compose --env-file .env up -d
docker compose --env-file .env ps
```

首次启动需要等待 MySQL 健康检查通过。随后打开 Dashboard，或检查 API：

```sh
curl -H "X-API-Key: ${GORSE_SERVER_API_KEY}" \
  "http://127.0.0.1:8087/api/health/ready"
```

停止服务但保留数据：

```sh
docker compose --env-file .env down
```

不要使用 `down -v`，除非确定要删除 Gorse 的数据库、模型和所有反馈。

## 为 NASTOOL 预留的数据约定

后续接入时建议使用以下映射：

- Gorse `ItemId`：`emby:<item_id>`。
- `Labels.tags`：Emby/TMDB 类型、演员、导演、国家、年代、语言和片长分桶。
- `Categories`：标准化类型，例如 `genre:comedy`、`genre:crime`。
- 正反馈：`favorite`、`selected`、`played`、`like`。
- 已曝光反馈：`impression`；负反馈：`dislike`。
- `Comment`：影片标题与简介，便于 Dashboard 检查，未来也可用于文本向量。

当前配置采用标签相似度，暂时关闭协同过滤。单用户或少用户场景下，标签相似度能先利用
影片内容工作；积累足够的用户—影片反馈后，再评估矩阵分解或文本 Embedding。

## 网络与安全

- Dashboard 和 API 默认监听 NAS 的所有网卡，务必设置 Dashboard 密码和 API Key。
- 只应在可信局域网中直接使用 HTTP；跨网络访问应放在启用 TLS 的反向代理之后。
- `.env` 已被仓库忽略，不要提交密码或 API Key。
- 同一 Docker 网络中的服务可通过 `http://server:8087` 访问 API；网络名为
  `nastool-gorse`。
