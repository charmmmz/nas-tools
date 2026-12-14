# Row 9 iOS 首次 TestFlight 发布

本文记录 `NASTOOLMobile` 的首个 TestFlight 构建边界、验证命令和 App Store Connect
人工步骤。TestFlight 是 iOS App 自己的发布通道，不改变 Row 9 服务端镜像的版本和
发布规则。

## 首个构建身份

设备上显示的名称为 Row 9。App Store Connect 仍使用原有的 NASTool Companion 记录和应用标识。

| 项目 | 值 |
| --- | --- |
| App Store Connect | [NASTool Companion](https://appstoreconnect.apple.com/apps/6847016643/distribution/info)（Apple ID `6847016643`） |
| App Bundle ID | `com.charm.nastool.mobile` |
| SKU | `com.charm.nastool.mobile` |
| Widget Bundle ID | `com.charm.nastool.mobile.widgets` |
| App 版本 | `0.1.0` |
| 首个构建号 | `1` |
| 最低系统版本 | iOS 17.0 |
| 签名 Team | `3MSS7DJGVR` |

`MARKETING_VERSION` 是 TestFlight 中显示的 App 版本；`CURRENT_PROJECT_VERSION`
是构建号。每次向 App Store Connect 上传同一个 App 版本的新包之前，都必须递增构建号。
两者都以 `ios/NASTOOLMobile/project.yml` 为源，修改后重新运行 XcodeGen。

## 本地验证

```bash
cd ios/NASTOOLMobile
xcodegen generate

xcodebuild test \
  -project NASTOOLMobile.xcodeproj \
  -scheme NASTOOLMobile \
  -destination 'platform=iOS Simulator,name=iPhone 17,OS=26.5'

xcodebuild archive \
  -project NASTOOLMobile.xcodeproj \
  -scheme NASTOOLMobile \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath /tmp/NASTOOLMobile-0.1.0-1.xcarchive

xcodebuild -exportArchive \
  -archivePath /tmp/NASTOOLMobile-0.1.0-1.xcarchive \
  -exportPath /tmp/NASTOOLMobile-0.1.0-1-export \
  -exportOptionsPlist ExportOptions-TestFlight.plist
```

上传前在 Xcode Organizer 中执行 Validate App，确认最终归档中的版本是 `0.1.0 (1)`，
App 与 Widget 的签名来自同一 Team，并确认分发归档的 `aps-environment` 为
`production`。

## Apple Developer 与 App Store Connect

1. 在 Apple Developer 中确认 App ID `com.charm.nastool.mobile` 已启用 Push
   Notifications，并为 Widget ID `com.charm.nastool.mobile.widgets` 建立对应标识。
2. 在 App Store Connect 选择已有的 `NASTool Companion` 记录，核对主 App 的
   Bundle ID。该记录于 2026-12-14 创建，主要语言为简体中文，采用受限访问。
3. 使用 Xcode Organizer 的 Distribute App → App Store Connect → Upload 上传归档。
   首次上传前不要手工把工程里的 `aps-environment` 改为 `production`；Xcode 会根据
   分发描述文件写入生产环境 entitlement。
4. 等待构建处理完成并检查所有 warning。失败的上传可以修复后复用构建号；处理成功的
   构建号不能再次上传。
5. 先建立 Internal Testing 分组验证安装、登录和推送；需要邀请外部测试者时，再准备
   TestFlight App Review 信息并提交首个外部测试构建。

## TestFlight 元数据草案

### Beta App Description

> Row 9 是连接自托管 Row 9 服务的原生 iOS 客户端，可查看个性化首页和播放状态，
> 搜索媒体资源，管理下载与订阅，并通过通知和 Live Activity 跟踪下载进度。使用前需要
> 一个可由测试设备访问的 Row 9 服务。

### What to Test

> 请重点测试首次登录与会话恢复、首页推荐和媒体详情、资源搜索与下载、下载列表实时更新、
> 订阅管理、播放状态、通知及 Live Activity。反馈时请注明 iPhone 型号、iOS 版本、
> Row 9 服务端版本，以及使用局域网地址还是 HTTPS 外网地址。

### Review Notes

外部 TestFlight 审核需要 Apple 能实际进入 App。不要把审核账号密码提交到 Git：

- 在 App Store Connect 的 Beta App Review Information 中填写一个临时审核账号。
- 服务器地址必须能从 Apple 审核网络访问，不能只在家庭局域网、VPN 或私有 DNS 中可用。
- 账号至少应能打开首页、搜索、下载列表、订阅和设置；如不允许真实下载，在审核说明中
  明确哪些操作使用只读或演示数据。
- 审核结束后撤销临时账号，并检查服务日志中是否还有有效会话。

Feedback Email、审核联系人电话和临时账号必须在 App Store Connect 中人工填写。

## 2026-07-28 首包验证记录

- Xcode 26.6、iOS 26.5 SDK 满足当前 App Store Connect 的 iOS 26 SDK 要求。
- 完整测试通过：177 个单元测试和 2 个 UI 测试，0 失败。
- `0.1.0 (1)` Release Archive 成功，App 与 Widget 的显示名、版本和最低系统版本正确。
- App Store Connect 导出成功，App 与 Widget 使用同一 Team 的 Cloud Managed Apple
  Distribution 签名和 Store Provisioning Profile。
- 导出的 App entitlement 为 `aps-environment=production`、`get-task-allow=false`，
  并包含 TestFlight 所需的 `beta-reports-active`。
- 导出的 IPA 包含有效的 `PrivacyInfo.xcprivacy`，深度代码签名校验通过。

本次本地验证未包含在线 Validate/Upload、元数据填写，以及真实 TestFlight 安装后的
登录、推送和 Live Activity 验证。

## 隐私与合规

- App 的隐私政策 URL 使用已公开的
  `https://github.com/charmmmz/row9/blob/main/docs/ios-privacy.md`。
- 当前客户端没有广告、分析 SDK 或跨 App/网站跟踪；App Store Connect 的隐私回答必须
  与实际部署和未来引入的 SDK 保持一致。
- App 使用 `UserDefaults` 保存仅本 App 可访问的偏好，隐私清单以 Apple 批准原因
  `CA92.1` 声明。
- App 只使用 Apple 系统提供的 HTTPS、Keychain 和 APNs 能力，没有实现自有加密算法，
  因此 Info.plist 将 `ITSAppUsesNonExemptEncryption` 设为 `NO`。如果未来加入 VPN、
  自定义加密或相关第三方库，需要重新评估出口合规。
- App 支持连接局域网中的自托管服务，因此包含本地网络用途说明。首次触发系统权限提示时，
  应分别验证允许和拒绝两条路径。

## 首包验收清单

- [ ] XcodeGen 生成结果与 `project.yml` 一致，Git diff 中没有意外工程改动。
- [ ] 单元测试和 UI 测试通过。
- [ ] Release Archive 和 Validate App 通过。
- [ ] App 图标为无透明通道的 1024×1024 RGB PNG。
- [ ] 真机验证冷启动、登录、退出登录、前后台恢复和网络错误提示。
- [ ] 在 iPhone 竖屏、iPhone 横屏和 iPad 分屏/旋转状态下检查主要页面布局。
- [ ] 分别使用 HTTPS 外网地址和局域网地址验证登录。
- [ ] 真机允许通知后，服务端记录生产 APNs token，并能收到下载完成通知。
- [ ] 真机开始下载后可以启动、更新并结束 Live Activity。
- [ ] App Store Connect 中已填写 Beta 描述、What to Test 和 Feedback Email。
- [ ] 外部测试前已填写审核联系人、可访问的服务器地址和临时审核账号。
- [ ] App Privacy 选择与本隐私说明及实际服务器数据流一致。
