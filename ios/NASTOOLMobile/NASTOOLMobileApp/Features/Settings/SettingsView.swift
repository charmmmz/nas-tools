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

struct SettingsView: View {
    @Environment(SessionStore.self) private var sessionStore
    private let injectedAPI: (any SettingsAPI)?
    @State private var store: SettingsStore?

    init(api: (any SettingsAPI)? = nil) {
        self.injectedAPI = api
    }

    var body: some View {
        Form {
            if let credentials = sessionStore.credentials {
                Section("Account") {
                    LabeledContent("Server", value: credentials.serverURL.absoluteString)
                    LabeledContent("Username", value: credentials.username)
                }
            }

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

                if let settings = store.settings {
                    serviceStatusSection(settings.serviceStatus, store: store)
                    downloadSettingsSection(settings.downloadSettings, store: store)
                    mobilePushSection(settings.mobilePush, store: store)
                    notificationsSection(settings.notificationClients, store: store)
                    externalServicesSection(settings.externalServices)
                }
            }

            Section {
                Button("Log Out", role: .destructive) {
                    try? sessionStore.logout()
                }
            }
        }
        .scrollContentBackground(.hidden)
        .background(.clear)
        .navigationTitle("Settings")
        .task {
            await configureStoreIfNeeded()
        }
        .refreshable {
            await store?.load()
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
    private func serviceStatusSection(_ services: [MobileServiceStatus], store: SettingsStore) -> some View {
        Section("Service Status") {
            if services.isEmpty {
                Text("No services configured.")
                    .foregroundStyle(.secondary)
            } else {
                ForEach(services) { service in
                    ServiceStatusRow(service: service, store: store)
                }
            }
        }
    }

    @ViewBuilder
    private func downloadSettingsSection(_ settings: [MobileDownloadSetting], store: SettingsStore) -> some View {
        Section("Download Configuration") {
            if settings.isEmpty {
                Text("No download settings.")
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
        Section("Notifications") {
            if clients.isEmpty {
                Text("No notification clients.")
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
        Section("Mobile Push") {
            LabeledContent {
                Text(settings.pushAvailable ? "Available" : (settings.enabled ? "Missing credentials" : "Disabled"))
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

    @ViewBuilder
    private func externalServicesSection(_ services: [MobileExternalService]) -> some View {
        Section("External Services") {
            ForEach(services) { service in
                LabeledContent {
                    Text(service.authorized ? "Authorized" : (service.configured ? "Configured" : "Not configured"))
                        .foregroundStyle(service.authorized || service.configured ? Color.secondary : Color.red)
                } label: {
                    Text(service.name)
                }
            }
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
                Text("Default")
                    .font(.caption)
                    .foregroundStyle(.green)
            } else {
                Button("Use") {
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
