# 在整理历史中打开当前媒体库目录

将只读核对生成的 JSON 保存为 `transfer-history-paths.json`，放在 NAS-Tool 的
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
`mounts` 将 `jellyfin_host` 的 NAS 主机目录换算成 NAS-Tool 容器内的目录。
Docker Compose 中应添加对应的目录挂载，例如 `/nas/media/library:/media/library`。
如果需要在 NAS-Tool 里管理文件，容器用户还需要相应的目录写权限。

点击整理历史中已关联条目的 **当前媒体库路径**，即可在 **文件管理** 中打开所在目录。
也可在整理历史中选择 **删除媒体库文件**，预览会列出当前媒体库里的文件及已有的同名 NFO。

若需从整理历史删除源文件，请单独挂载源文件目录，并在 `mounts` 中填入整理记录的源目录前缀及
NAS-Tool 容器内的目录。删除源文件前会核对它与当前媒体库文件仍为同一个文件的两个路径。
如果源文件缺失或不匹配，可选择只处理当前媒体库文件。

对已经核对过两个硬链接的记录，可添加 `"reclaim_preview": true` 启用 **预览释放空间**。
在 `mounts` 中添加旧媒体库文件所在目录的映射，并将该目录以只读方式挂载到 NAS-Tool。
预览会核实这两个路径仍然指向同一个文件，且该文件只有这两个硬链接，再显示估算占用。

如需在预览后删除这两条硬链接，可对该记录另加 `"reclaim_delete": true`，并将该条目的
旧媒体库文件所在目录挂载为可写。点 **确认删除两条硬链接** 后，NAS-Tool 会复核预览和
文件是否仍一致。确认只处理列出的两条视频文件路径，整理记录和附属文件保留。
清理完成后，可以从该条目的菜单选择 **仅删除整理记录** 并确认。
