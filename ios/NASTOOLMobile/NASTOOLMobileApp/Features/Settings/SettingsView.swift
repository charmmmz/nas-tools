import SwiftUI

protocol SettingsAPI: Sendable {
    func fetchMobileSettings() async throws -> MobileSettingsResponse
    func testConfig(command: String) async throws -> NastoolCommandResponse
    func setDefaultDownloadSetting(id: String) async throws -> NastoolCommandResponse
    func setMessageClientEnabled(id: String, type: String, enabled: Bool) async throws -> NastoolCommandResponse
    func setMobilePushPreference(_ preference: MobilePushPreference, enabled: Bool) async throws -> NastoolCommandResponse
}

extension NastoolAPIClient: SettingsAPI {}

@MainActor
@Observable
final class SettingsStore {
    private let api: any SettingsAPI

    var settings: MobileSettings?
    var isLoading = false
    var errorMessage: String?
    var testResults: [String: Bool] = [:]
    var testingServiceIDs: Set<String> = []

    init(api: any SettingsAPI) {
        self.api = api
    }

    func load() async {
        isLoading = true
        errorMessage = nil
        do {
            settings = try await api.fetchMobileSettings().settings
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    func test(_ service: MobileServiceStatus) async {
        guard !service.testCommand.isEmpty else { return }
        testingServiceIDs.insert(service.id)
        do {
            let response = try await api.testConfig(command: service.testCommand)
            testResults[service.id] = response.isSuccess
        } catch {
            errorMessage = error.localizedDescription
            testResults[service.id] = false
        }
        testingServiceIDs.remove(service.id)
    }

    func setDefaultDownloadSetting(_ id: String) async {
        do {
            _ = try await api.setDefaultDownloadSetting(id: id)
            await load()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func setNotification(_ client: MobileNotificationClient, enabled: Bool) async {
        do {
            _ = try await api.setMessageClientEnabled(id: client.id, type: client.type, enabled: enabled)
            await load()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func setMobilePushPreference(_ preference: MobilePushPreference, enabled: Bool) async {
        do {
            _ = try await api.setMobilePushPreference(preference, enabled: enabled)
            await load()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

enum SettingsTab: String, CaseIterable, Identifiable, Equatable {
    case account
    case notifications
    case status
    case downloads

    static let defaultTab: SettingsTab = .account

    var id: String { rawValue }

    var accessibilityLabel: String {
        switch self {
        case .account:
            return "Account"
        case .notifications:
            return "Notifications"
        case .status:
            return "Status"
        case .downloads:
            return "Downloads"
        }
    }

    var title: String {
        accessibilityLabel
    }

    var systemImageName: String {
        switch self {
        case .notifications:
            return "bell.badge"
        case .account:
            return "person.crop.circle"
        case .status:
            return "link.circle"
        case .downloads:
            return "arrow.down.circle"
        }
    }

    var requiresLoadedSettings: Bool {
        self != .account
    }
}

struct SettingsTabBarPresentation: Equatable {
    enum Placement: Equatable {
        case standalone
    }

    enum Shape: Equatable {
        case capsule
    }

    let placement: Placement
    let shape: Shape
    let usesLiquidGlassWhenAvailable: Bool

    static let current = SettingsTabBarPresentation(
        placement: .standalone,
        shape: .capsule,
        usesLiquidGlassWhenAvailable: true
    )
}

enum SettingsStatusSection: Equatable, Identifiable {
    case serviceGroup(SettingsServiceStatusGroup)
    case externalAPIs([MobileExternalService])

    static func sections(for settings: MobileSettings) -> [SettingsStatusSection] {
        var sections = SettingsServiceStatusGroup.groups(for: settings.serviceStatus)
            .map(SettingsStatusSection.serviceGroup)
        if !settings.externalServices.isEmpty {
            sections.append(.externalAPIs(settings.externalServices))
        }
        return sections
    }

    var id: String {
        switch self {
        case .serviceGroup(let group):
            return "service-\(group.group)"
        case .externalAPIs:
            return "external-apis"
        }
    }

    var title: String {
        switch self {
        case .serviceGroup(let group):
            return group.title
        case .externalAPIs:
            return "External APIs"
        }
    }
}

struct SettingsServiceStatusGroup: Equatable {
    let group: String
    let title: String
    let services: [MobileServiceStatus]

    static func groups(for services: [MobileServiceStatus]) -> [SettingsServiceStatusGroup] {
        let grouped = Dictionary(grouping: services, by: \.group)
        return grouped.keys
            .sorted { lhs, rhs in
                let leftPriority = priority(for: lhs)
                let rightPriority = priority(for: rhs)
                if leftPriority == rightPriority {
                    return title(for: lhs) < title(for: rhs)
                }
                return leftPriority < rightPriority
            }
            .map { group in
                SettingsServiceStatusGroup(
                    group: group,
                    title: title(for: group),
                    services: grouped[group] ?? []
                )
            }
    }

    private static func priority(for group: String) -> Int {
        switch group {
        case "downloaders":
            return 0
        case "indexers":
            return 1
        case "mediaservers":
            return 2
        default:
            return 100
        }
    }

    private static func title(for group: String) -> String {
        switch group {
        case "downloaders":
            return "Downloaders"
        case "indexers":
            return "Indexers"
        case "mediaservers":
            return "Media Servers"
        default:
            return group
                .split(separator: ".")
                .flatMap { $0.split(separator: "_") }
                .flatMap { $0.split(separator: "-") }
                .map { $0.capitalized }
                .joined(separator: " ")
        }
    }
}

struct SettingsView: View {
    @Environment(SessionStore.self) private var sessionStore
    private let injectedAPI: (any SettingsAPI)?
    @AppStorage("nastool.appearance") private var appearance = "system"
    @State private var selectedTab = SettingsTab.defaultTab
    @State private var store: SettingsStore?

    init(api: (any SettingsAPI)? = nil) {
        self.injectedAPI = api
    }

    var body: some View {
        VStack(spacing: 0) {
            SettingsTabBar(selection: $selectedTab)
                .padding(.horizontal)
                .padding(.top, 8)
                .padding(.bottom, 6)

            Form {
                if let store {
                    if let errorMessage = store.errorMessage {
                        Section {
                            Text(errorMessage)
                                .foregroundStyle(.red)
                        }
                    }

                    if store.isLoading && store.settings == nil {
                        Section {
                            ProgressView()
                        }
                    }

                    if selectedTab.requiresLoadedSettings, let settings = store.settings {
                        selectedTabSections(settings: settings, store: store)
                    }
                }

                if !selectedTab.requiresLoadedSettings {
                    accountSection
                }
            }
            .scrollContentBackground(.hidden)
            .background(.clear)
            .refreshable {
                await store?.load()
            }
        }
        .background(.clear)
        .navigationTitle("设置")
        .task {
            await configureStoreIfNeeded()
        }
    }

    @MainActor
    private func configureStoreIfNeeded() async {
        guard store == nil else { return }
        guard let api = injectedAPI ?? sessionStore.apiClient else { return }
        let store = SettingsStore(api: api)
        self.store = store
        await store.load()
    }

    @ViewBuilder
    private func selectedTabSections(settings: MobileSettings, store: SettingsStore) -> some View {
        switch selectedTab {
        case .status:
            statusSections(settings, store: store)
        case .downloads:
            downloadSettingsSection(settings.downloadSettings, store: store)
        case .notifications:
            if settings.mobilePush.enabled {
                mobilePushSection(settings.mobilePush, store: store)
            }
            notificationsSection(settings.notificationClients, store: store)
        case .account:
            accountSection
        }
    }

    @ViewBuilder
    private func statusSections(_ settings: MobileSettings, store: SettingsStore) -> some View {
        let sections = SettingsStatusSection.sections(for: settings)
        if sections.isEmpty {
            Section("连接状态") {
                Text("暂无已配置的服务。")
                    .foregroundStyle(.secondary)
            }
        } else {
            ForEach(sections) { section in
                switch section {
                case .serviceGroup(let group):
                    Section(section.title) {
                        ForEach(group.services) { service in
                            ServiceStatusRow(service: service, store: store)
                        }
                    }
                case .externalAPIs(let services):
                    Section(section.title) {
                        ForEach(services) { service in
                            ExternalServiceStatusRow(service: service)
                        }
                    }
                }
            }
        }
    }

    @ViewBuilder
    private var accountSection: some View {
        Section("外观") {
            Picker("主题", selection: $appearance) {
                Text("跟随系统").tag("system")
                Text("浅色").tag("light")
                Text("深色").tag("dark")
            }
            .pickerStyle(.segmented)
        }
        if let credentials = sessionStore.credentials {
            Section("账号") {
                LabeledContent("服务器", value: credentials.serverURL.absoluteString)
                LabeledContent("用户名", value: credentials.username)
            }
            if let api = sessionStore.apiClient {
                ViewingPreferences(api: api)
            }
        }

        Section {
            Button("断开连接") {
                do {
                    try sessionStore.disconnect()
                } catch {
                    sessionStore.errorMessage = error.localizedDescription
                }
            }
            Button("退出登录", role: .destructive) {
                let api = sessionStore.apiClient
                do {
                    try sessionStore.logout()
                    Task { try? await api?.revokeSession() }
                } catch {
                    sessionStore.errorMessage = error.localizedDescription
                }
            }
        } footer: {
            Text("断开后可选择其他服务器。退出登录会清除当前服务器的登录凭证，保留地址。")
        }
    }

    private struct ViewingPreferences: View {
        struct Response: Decodable {
            struct Profile: Decodable {
                let server: String
                let name: String
                let bound: Bool
                let enabled: Bool
            }
            let data: Profile
        }

        let api: NastoolAPIClient
        @Environment(SessionStore.self) private var session
        @State private var profile: Response.Profile?
        @State private var busy = false
        @State private var failure: String?

        var body: some View {
            Section("观看与推荐") {
                if let profile {
                    LabeledContent(profile.server.capitalized, value: profile.name.isEmpty
                                   ? (profile.bound ? "账号不可用" : "未绑定") : profile.name)
                    if profile.bound {
                        Toggle("使用我的观看历史", isOn: Binding(
                            get: { profile.enabled },
                            set: { value in Task { await update(value) } }
                        ))
                        .disabled(busy || (!profile.enabled && profile.name.isEmpty))
                    } else {
                        Text("由管理员在用户管理中分配观看账号。").foregroundStyle(.secondary)
                    }
                }
                if let failure {
                    Text(failure).foregroundStyle(.secondary)
                    Button("重试") { Task { await update() } }.disabled(busy)
                } else if profile == nil {
                    ProgressView()
                }
            }
            .task { await update() }
        }

        private func update(_ enabled: Bool? = nil) async {
            guard !busy else { return }
            busy = true
            failure = nil
            defer { busy = false }
            do {
                let response: Response = try await api.postForm(
                    path: "/api/v1/mobile/viewing",
                    fields: enabled.map { ["enabled": $0 ? "1" : "0"] } ?? [:]
                )
                profile = response.data
                if enabled != nil { session.refreshWorkspace() }
            } catch {
                failure = "无法读取个人设置，请检查连接或重新登录。"
            }
        }
    }

    @ViewBuilder
    private func downloadSettingsSection(_ settings: [MobileDownloadSetting], store: SettingsStore) -> some View {
        Section("下载设置") {
            if settings.isEmpty {
                Text("暂无下载设置。")
                    .foregroundStyle(.secondary)
            } else {
                ForEach(settings) { setting in
                    DownloadSettingRow(setting: setting, store: store)
                }
            }
        }
    }

    @ViewBuilder
    private func notificationsSection(_ clients: [MobileNotificationClient], store: SettingsStore) -> some View {
        Section("通知") {
            if clients.isEmpty {
                Text("暂无通知客户端。")
                    .foregroundStyle(.secondary)
            } else {
                ForEach(clients) { client in
                    NotificationClientRow(client: client, store: store)
                }
            }
        }
    }

    @ViewBuilder
    private func mobilePushSection(_ settings: MobilePushSettings, store: SettingsStore) -> some View {
        Section("移动推送") {
            LabeledContent {
                Text(settings.pushAvailable ? "可用" : (settings.enabled ? "缺少凭据" : "未启用"))
                    .foregroundStyle(settings.pushAvailable ? Color.green : Color.secondary)
            } label: {
                Text("APNs")
            }
            MobilePushPreferenceRow(
                title: "Download Complete",
                subtitle: "Notify this iPhone when a download finishes.",
                isOn: settings.completionNotificationsEnabled,
                isEnabled: settings.pushAvailable,
                preference: .completionNotifications,
                store: store
            )
            MobilePushPreferenceRow(
                title: "Live Activity Updates",
                subtitle: "Allow NAS-side progress updates for active downloads.",
                isOn: settings.liveActivityUpdatesEnabled,
                isEnabled: settings.pushAvailable,
                preference: .liveActivityUpdates,
                store: store
            )
        }
    }

}

private struct SettingsTabBar: View {
    @Binding var selection: SettingsTab

    private let presentation = SettingsTabBarPresentation.current

    var body: some View {
        if #available(iOS 26.0, *), presentation.usesLiquidGlassWhenAvailable {
            GlassEffectContainer(spacing: 8) {
                tabButtons
            }
        } else {
            tabButtons
        }
    }

    private var tabButtons: some View {
        HStack(spacing: 8) {
            ForEach(SettingsTab.allCases) { tab in
                SettingsTabCapsuleButton(
                    tab: tab,
                    isSelected: selection == tab,
                    presentation: presentation
                ) {
                    withAnimation(.snappy(duration: 0.18)) {
                        selection = tab
                    }
                }
            }
        }
    }
}

private struct SettingsTabCapsuleButton: View {
    let tab: SettingsTab
    let isSelected: Bool
    let presentation: SettingsTabBarPresentation
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: tab.systemImageName)
                .font(.system(size: 17, weight: .semibold))
                .symbolRenderingMode(.hierarchical)
                .foregroundStyle(isSelected ? Color.primary : Color.secondary)
                .frame(maxWidth: .infinity)
                .frame(height: 22)
                .padding(.vertical, 10)
                .padding(.horizontal, 12)
                .contentShape(Capsule())
                .modifier(SettingsTabCapsuleSurface(isSelected: isSelected, presentation: presentation))
        }
        .buttonStyle(.plain)
        .accessibilityLabel(tab.accessibilityLabel)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }
}

private struct SettingsTabCapsuleSurface: ViewModifier {
    let isSelected: Bool
    let presentation: SettingsTabBarPresentation

    func body(content: Content) -> some View {
        switch presentation.shape {
        case .capsule:
            capsule(content)
        }
    }

    @ViewBuilder
    private func capsule(_ content: Content) -> some View {
        if #available(iOS 26.0, *), presentation.usesLiquidGlassWhenAvailable {
            content
                .glassEffect(glass, in: .capsule)
        } else {
            content
                .background(fallbackFill, in: Capsule())
                .overlay {
                    Capsule()
                        .strokeBorder(fallbackStroke, lineWidth: 1)
                }
        }
    }

    @available(iOS 26.0, *)
    private var glass: Glass {
        if isSelected {
            return .regular.tint(Color.accentColor.opacity(0.22)).interactive()
        }
        return .regular.interactive()
    }

    private var fallbackFill: AnyShapeStyle {
        if isSelected {
            return AnyShapeStyle(Color.accentColor.opacity(0.18))
        }
        return AnyShapeStyle(.ultraThinMaterial)
    }

    private var fallbackStroke: Color {
        isSelected ? Color.accentColor.opacity(0.28) : Color.secondary.opacity(0.16)
    }
}

private struct ExternalServiceStatusRow: View {
    let service: MobileExternalService

    var body: some View {
        LabeledContent {
            Text(service.authorized ? "Authorized" : (service.configured ? "Configured" : "Not configured"))
                .foregroundStyle(service.authorized || service.configured ? Color.secondary : Color.red)
        } label: {
            Text(service.name)
        }
    }
}

private struct ServiceStatusRow: View {
    let service: MobileServiceStatus
    let store: SettingsStore

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(service.name)
                    if !service.subtitle.isEmpty {
                        Text(service.subtitle)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
                Spacer()
                Text(statusText)
                    .font(.caption)
                    .foregroundStyle(statusColor)
            }
            if !service.testCommand.isEmpty {
                Button(store.testingServiceIDs.contains(service.id) ? "Testing..." : "Test Connection") {
                    Task {
                        await store.test(service)
                    }
                }
                .disabled(store.testingServiceIDs.contains(service.id))
            }
        }
    }

    private var statusText: String {
        if let result = store.testResults[service.id] {
            return result ? "Online" : "Failed"
        }
        return service.configured ? "Configured" : "Missing"
    }

    private var statusColor: Color {
        if let result = store.testResults[service.id] {
            return result ? .green : .red
        }
        return service.configured ? .secondary : .red
    }
}

private struct DownloadSettingRow: View {
    let setting: MobileDownloadSetting
    let store: SettingsStore

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text(setting.name)
                Text(downloadSubtitle)
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Spacer()
            if setting.isDefault {
                Text("默认")
                    .font(.caption)
                    .foregroundStyle(.green)
            } else {
                Button("使用") {
                    Task {
                        await store.setDefaultDownloadSetting(setting.id)
                    }
                }
            }
        }
    }

    private var downloadSubtitle: String {
        [setting.downloader, setting.category]
            .filter { !$0.isEmpty }
            .joined(separator: " / ")
    }
}

private struct NotificationClientRow: View {
    let client: MobileNotificationClient
    let store: SettingsStore

    var body: some View {
        Toggle(isOn: Binding(
            get: { client.enabled },
            set: { enabled in
                Task {
                    await store.setNotification(client, enabled: enabled)
                }
            }
        )) {
            VStack(alignment: .leading, spacing: 2) {
                Text(client.name)
                Text("\(client.typeName) / \(client.switchCount) events")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
    }
}

private struct MobilePushPreferenceRow: View {
    let title: String
    let subtitle: String
    let isOn: Bool
    let isEnabled: Bool
    let preference: MobilePushPreference
    let store: SettingsStore

    var body: some View {
        Toggle(isOn: Binding(
            get: { isOn },
            set: { enabled in
                Task {
                    await store.setMobilePushPreference(preference, enabled: enabled)
                }
            }
        )) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                Text(subtitle)
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .disabled(!isEnabled)
    }
}

#Preview {
    let store = VolatileCredentialStore()
    let sessionStore = SessionStore(credentialStore: store)
    try? store.save(
        StoredCredentials(
            serverURL: URL(string: "https://nas.example.com")!,
            token: "token",
            apiKey: "api-key",
            username: "admin"
        )
    )
    try? sessionStore.restore()

    return NavigationStack {
        SettingsView(api: PreviewSettingsAPI())
            .environment(sessionStore)
    }
}

private struct PreviewSettingsAPI: SettingsAPI {
    func fetchMobileSettings() async throws -> MobileSettingsResponse {
        MobileSettingsResponse(
            code: 0,
            success: true,
            message: nil,
            settings: MobileSettings(
                serviceStatus: [
                    MobileServiceStatus(id: "downloader.qbittorrent", group: "downloaders", name: "Qbittorrent", subtitle: "127.0.0.1:8080", configured: true, testCommand: ""),
                    MobileServiceStatus(id: "indexer.jackett", group: "indexers", name: "Jackett", subtitle: "http://127.0.0.1:9117", configured: false, testCommand: "")
                ],
                downloadSettings: [
                    MobileDownloadSetting(id: "1", name: "Movies", downloader: "Qbittorrent", category: "movie", isDefault: true),
                    MobileDownloadSetting(id: "2", name: "Shows", downloader: "Transmission", category: "tv", isDefault: false)
                ],
                notificationClients: [
                    MobileNotificationClient(id: "7", name: "TG", type: "telegram", typeName: "Telegram", enabled: true, interactive: false, switchCount: 4)
                ],
                mobilePush: MobilePushSettings(
                    enabled: true,
                    pushAvailable: true,
                    bundleID: "com.charm.nastool.mobile",
                    environment: "development",
                    completionNotificationsEnabled: true,
                    liveActivityUpdatesEnabled: true,
                    pollIntervalSeconds: 15
                ),
                externalServices: [
                    MobileExternalService(id: "trakt", name: "Trakt", configured: true, authorized: true),
                    MobileExternalService(id: "douban", name: "豆瓣", configured: true, authorized: false),
                    MobileExternalService(id: "mdblist", name: "MDBList", configured: false, authorized: false)
                ]
            )
        )
    }

    func testConfig(command: String) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func setDefaultDownloadSetting(id: String) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func setMessageClientEnabled(id: String, type: String, enabled: Bool) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func setMobilePushPreference(_ preference: MobilePushPreference, enabled: Bool) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }
}
