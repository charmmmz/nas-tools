# 核对整理历史中的当前文件路径

将只读核对生成的 JSON 保存为 `transfer-history-paths.json`，放在 Row 9 的
`config.yaml` 同目录。整理历史会按记录 ID 和历史源、目的路径关联当前路径。

```json
{
  "mounts": {
    "/nas/media/library": "/media/library",
    "/video/downloads": "/media/source/downloads"
  },
  "records": [
    {
      "id": 123,
      "source": "/video/downloads/example.mkv",
      "destination": "/video/link/Movie/example.mkv",
      "jellyfin": ["/media/movies/example.mkv"],
      "jellyfin_host": ["/nas/media/library/movies/example.mkv"],
      "old_host_paths": ["/nas/media/video/link/Movie/example.mkv"],
      "link_counts": [2]
    }
  ]
}
```

`source` 和 `destination` 填整理历史中的完整原路径，缺失值填 `null`。
`mounts` 将 `jellyfin_host` 的 NAS 主机目录换算成 Row 9 容器内的目录。
Docker Compose 中应添加对应的目录挂载，例如 `/nas/media/library:/media/library`。
如果需要在 Row 9 里管理文件，容器用户还需要相应的目录写权限。

在「动态 → 文件与整理」找到整理记录。管理员选择「删除文件」后，可按需要选择「只删片库文件」「只删下载源」或「删除两端文件」，点击「预览范围」检查实际路径。仅核对时请直接关闭预览。确认删除会同时移除对应记录。

若需核对下载源，请同时挂载源文件目录，并在 `mounts` 中填入整理记录的源目录前缀及容器内的目录。涉及已迁移的源文件时，预览会核对文件关系。源文件缺失或不匹配时，请先检查挂载和映射。

经典页面的「预览释放空间」及「确认删除两条硬链接」没有迁移到 Vue 界面。已有的 `reclaim_preview` 和 `reclaim_delete` 字段可以保留。「删除两端文件」涉及下载源和片库文件，不能用来替代旧目录的硬链接回收操作。
