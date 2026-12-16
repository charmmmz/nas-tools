# Row 9 就地展开交互

适用于在当前位置补充内容的控件，例如「全部评分」「全部版本」「文件与音轨」、字幕列表、任务记录、发布名和订阅选项。页面跳转、弹窗、切换选中影片和周历切换月历有各自的布局规则。

## 交互约定

- 保持原有内容的位置。展开评分时前四项不动，展开版本时前两项不动。只改变补充区域的可见高度，不改变详情卡的展示高度、封面裁切或滚动位置。
- 展开和收起均用 220 毫秒的 ease-in-out。新增内容从上向下揭示，收起时反向裁切。下方按钮、分隔线和后续内容随布局一起移动。连续点击时从当前位置反向。
- 触发按钮保持可见，点击时只改变颜色。文案直接切换，避免文字宽度变化让箭头穿过文字。用同一个向下箭头原地旋转 180 度。不要对按钮单独做透明度、缩放或位移动画。
- 系统开启「减弱动态效果」时直接切换。收起后内部链接和控件不能点击、聚焦或被读屏访问。键盘展开后保留焦点，明确选择选项时可以把焦点送到当前选项。
- 内容少于折叠阈值时直接展示，隐藏展开按钮。对长标题、大字号和换行使用实际内容高度，不假定行高。

## 复用方法

- iOS 参见 [Cinema.swift](../ios/Row9/Row9App/Cinema.swift)。用同一个状态驱动 `CinemaDisclosureButton` 和额外内容的 `.cinemaReveal(...)`，把额外间距放进裁切区域。示例见 [影片评分](../ios/Row9/Row9App/Features/Home/HomeMediaDetailView.swift) 和 [馆藏版本](../ios/Row9/Row9App/Features/Home/FilmEditions.swift)。
- Web 用 [InlineReveal.vue](../frontend/src/InlineReveal.vue) 包裹额外内容，触发按钮加 `inline-toggle`、`aria-expanded` 和一个 `ChevronDown`。行内文本使用 `inline`。由容器宽度决定是否折叠的评分网格复用 [style.css](../frontend/src/style.css) 的 `inline-reveal` 和 `--inline-motion`。
- 验收时检查展开、半途反向、收起、键盘操作、减弱动态效果及窄屏换行。测试从已展开状态切换到无需折叠的宽屏，再切回窄屏。
