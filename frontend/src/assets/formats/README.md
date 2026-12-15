# 片库规格标识

复用评审原型里的透明矢量图。只在具体片源的元数据、版本和图例中展示。图标不表示 NAStool 或播放设备获得认证。公开分发前须核对各素材许可与品牌使用条件。

| 标识 | 矢量素材来源 |
| --- | --- |
| 4K UHD、HDR10、HDR10+ | Row 9 片库详情原型的单行字标 |
| IMAX Enhanced | [Nuvio Minimalist Badges](https://github.com/sweatycab/nuvio-minimalist-badges/blob/main/badges/white-IMAX-enhanced.svg) |
| Dolby Vision | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Dolby_Vision_(logo).svg) |
| Dolby Atmos | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Dolby_Atmos_(logo).svg) |
| Dolby Digital、Dolby Digital Plus、Dolby TrueHD | Row 9 原型沿用 Dolby Vision、Atmos 的 Dolby 字标，配单行格式名 |
| Dolby TrueHD + Atmos、Dolby Digital Plus + Atmos | Row 9 原型的组合标识，仅用于同一条音轨同时具备两项信息的情况 |
| DTS:X | [Custom Brand Icons](https://superdevpro.com/brands/dts-x) |
| DTS-HD MA | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:DTS-HD-MA.svg) |

### 音轨明细

`tracks/` 中的单色图标仅用于片库展开后的音轨和评论音轨。来源与排版调整如下。

| 标识 | 矢量素材来源 |
| --- | --- |
| FLAC | [Xiph.Org](https://wiki.xiph.org/File:FLAC_Logo_Transparent.svg) 的透明标识，保留电平图形与字标 |
| AAC | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:AAC_original_logo.svg) 的早期标识，声波和字母改为横排 |
| PCM | Row 9 的脉冲图形与 PCM 字标 |
| Opus | [Xiph.Org](https://wiki.xiph.org/File:Opus-Logo.svg) 的标识，去掉渐变 |
| MP3 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Mp3_format_logo.svg) |

### 同步 Web 和 iOS 标识

评分来源和 Jellyfin 的原图保存在 iOS 的 `Row9App/Assets.xcassets`，Emby 和影片规格的原图保存在 Web 的 `assets/providers/emby.svg` 和本目录顶层。两端用主题色绘制标识，原图需保留透明背景和内部镂空。

修改原图后，在仓库根目录运行 `python3 ios/Row9/sync_marks.py`。脚本会复制素材并展开 Xcode 无法显示的 SVG 嵌套引用。运行 `python3 ios/Row9/sync_marks.py --check` 可检查两端是否一致。
