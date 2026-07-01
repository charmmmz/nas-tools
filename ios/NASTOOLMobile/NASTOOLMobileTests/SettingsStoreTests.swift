import XCTest
@testable import NASTOOLMobile

@MainActor
final class SettingsStoreTests: XCTestCase {
    func testSettingsTabsExposeAccountFirstIconOrder() {
        XCTAssertEqual(SettingsTab.defaultTab, .account)
        XCTAssertEqual(SettingsTab.allCases, [.account, .notifications, .status, .downloads])
        XCTAssertEqual(SettingsTab.allCases.map(\.systemImageName), [
            "person.crop.circle",
            "bell.badge",
            "link.circle",
            "arrow.down.circle",
        ])
        XCTAssertEqual(SettingsTab.allCases.map(\.accessibilityLabel), [
            "Account",
            "Notifications",
            "Status",
            "Downloads",
        ])
    }

    func testAccountTabDoesNotRequireLoadedSettings() {
        XCTAssertFalse(SettingsTab.account.requiresLoadedSettings)
        XCTAssertTrue(SettingsTab.status.requiresLoadedSettings)
        XCTAssertTrue(SettingsTab.downloads.requiresLoadedSettings)
        XCTAssertTrue(SettingsTab.notifications.requiresLoadedSettings)
    }

    func testSettingsTabsUseStandaloneLiquidGlassCapsules() {
        let presentation = SettingsTabBarPresentation.current

        XCTAssertEqual(presentation.placement, .standalone)
        XCTAssertEqual(presentation.shape, .capsule)
        XCTAssertTrue(presentation.usesLiquidGlassWhenAvailable)
    }

    func testStatusSectionsGroupConfiguredServicesByTypeBeforeExternalAPIs() {
        let downloader = MobileServiceStatus(id: "downloader.qbittorrent", group: "downloaders", name: "Qbittorrent", subtitle: "127.0.0.1:8080", configured: true, testCommand: "app.downloader.client.qbittorrent|Qbittorrent")
        let indexer = MobileServiceStatus(id: "indexer.jackett", group: "indexers", name: "Jackett", subtitle: "http://127.0.0.1:9117", configured: true, testCommand: "app.indexer.client.jackett|Jackett")
        let mediaServer = MobileServiceStatus(id: "mediaserver.emby", group: "mediaservers", name: "Emby", subtitle: "http://emby.local:8096", configured: true, testCommand: "app.mediaserver.client.emby|Emby")
        let settings = MobileSettings(
            serviceStatus: [downloader, indexer, mediaServer],
            downloadSettings: [],
            notificationClients: [],
            mobilePush: .unavailable,
            externalServices: [
                MobileExternalService(id: "trakt", name: "Trakt", configured: true, authorized: true)
            ]
        )

        let sections = SettingsStatusSection.sections(for: settings)

        XCTAssertEqual(sections.map(\.title), ["Downloaders", "Indexers", "Media Servers", "External APIs"])
        XCTAssertEqual(sections[0], .serviceGroup(SettingsServiceStatusGroup(group: "downloaders", title: "Downloaders", services: [downloader])))
        XCTAssertEqual(sections[1], .serviceGroup(SettingsServiceStatusGroup(group: "indexers", title: "Indexers", services: [indexer])))
        XCTAssertEqual(sections[2], .serviceGroup(SettingsServiceStatusGroup(group: "mediaservers", title: "Media Servers", services: [mediaServer])))
        XCTAssertEqual(sections[3], .externalAPIs(settings.externalServices))
    }

    func testLoadSettingsUpdatesSections() async {
        let api = SettingsAPISpy()
        api.settings = MobileSettings(
            serviceStatus: [
                MobileServiceStatus(id: "downloader.qbittorrent", group: "downloaders", name: "Qbittorrent", subtitle: "127.0.0.1:8080", configured: true, testCommand: "app.downloader.client.qbittorrent|Qbittorrent")
            ],
            downloadSettings: [
                MobileDownloadSetting(id: "1", name: "Movies", downloader: "Qbittorrent", category: "movie", isDefault: true)
            ],
            notificationClients: [
                MobileNotificationClient(id: "7", name: "TG", type: "telegram", typeName: "Telegram", enabled: true, interactive: false, switchCount: 2)
            ],
            mobilePush: MobilePushSettings(
                enabled: true,
                pushAvailable: true,
                bundleID: "com.charm.nastool.mobile",
                environment: "development",
                completionNotificationsEnabled: false,
                liveActivityUpdatesEnabled: true,
                pollIntervalSeconds: 15
            ),
            externalServices: [
                MobileExternalService(id: "trakt", name: "Trakt", configured: true, authorized: true)
            ]
        )
        let store = SettingsStore(api: api)

        await store.load()

        XCTAssertEqual(api.fetchCallCount, 1)
        XCTAssertEqual(store.settings?.serviceStatus.map(\.name), ["Qbittorrent"])
        XCTAssertEqual(store.settings?.downloadSettings.first?.id, "1")
        XCTAssertEqual(store.settings?.notificationClients.first?.enabled, true)
        XCTAssertEqual(store.settings?.mobilePush.completionNotificationsEnabled, false)
        XCTAssertFalse(store.isLoading)
        XCTAssertNil(store.errorMessage)
    }

    func testTestServiceUsesConfiguredCommand() async {
        let api = SettingsAPISpy()
        let store = SettingsStore(api: api)
        let service = MobileServiceStatus(
            id: "indexer.jackett",
            group: "indexers",
            name: "Jackett",
            subtitle: "http://127.0.0.1:9117",
            configured: true,
            testCommand: "app.indexer.client.jackett|Jackett"
        )

        await store.test(service)

        XCTAssertEqual(api.testedCommands, ["app.indexer.client.jackett|Jackett"])
        XCTAssertEqual(store.testResults["indexer.jackett"], true)
    }

    func testSetDefaultDownloadSettingReloadsSettings() async {
        let api = SettingsAPISpy()
        let store = SettingsStore(api: api)

        await store.setDefaultDownloadSetting("2")

        XCTAssertEqual(api.defaultDownloadSettingIDs, ["2"])
        XCTAssertEqual(api.fetchCallCount, 1)
    }

    func testToggleNotificationClientReloadsSettings() async {
        let api = SettingsAPISpy()
        let store = SettingsStore(api: api)
        let client = MobileNotificationClient(
            id: "7",
            name: "TG",
            type: "telegram",
            typeName: "Telegram",
            enabled: false,
            interactive: false,
            switchCount: 1
        )

        await store.setNotification(client, enabled: true)

        XCTAssertEqual(api.notificationStatusRequests, [
            SettingsAPISpy.NotificationStatusRequest(id: "7", type: "telegram", enabled: true)
        ])
        XCTAssertEqual(api.fetchCallCount, 1)
    }

    func testToggleMobilePushPreferenceReloadsSettings() async {
        let api = SettingsAPISpy()
        let store = SettingsStore(api: api)

        await store.setMobilePushPreference(.completionNotifications, enabled: false)

        XCTAssertEqual(api.mobilePushPreferenceRequests, [
            SettingsAPISpy.MobilePushPreferenceRequest(preference: .completionNotifications, enabled: false)
        ])
        XCTAssertEqual(api.fetchCallCount, 1)
    }
}

private final class SettingsAPISpy: SettingsAPI, @unchecked Sendable {
    struct NotificationStatusRequest: Equatable {
        let id: String
        let type: String
        let enabled: Bool
    }

    struct MobilePushPreferenceRequest: Equatable {
        let preference: MobilePushPreference
        let enabled: Bool
    }

    var settings = MobileSettings(serviceStatus: [], downloadSettings: [], notificationClients: [], mobilePush: .unavailable, externalServices: [])
    var fetchCallCount = 0
    var testedCommands: [String] = []
    var defaultDownloadSettingIDs: [String] = []
    var notificationStatusRequests: [NotificationStatusRequest] = []
    var mobilePushPreferenceRequests: [MobilePushPreferenceRequest] = []
    var error: Error?

    func fetchMobileSettings() async throws -> MobileSettingsResponse {
        if let error {
            throw error
        }
        fetchCallCount += 1
        return MobileSettingsResponse(code: 0, success: true, message: nil, settings: settings)
    }

    func testConfig(command: String) async throws -> NastoolCommandResponse {
        if let error {
            throw error
        }
        testedCommands.append(command)
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func setDefaultDownloadSetting(id: String) async throws -> NastoolCommandResponse {
        if let error {
            throw error
        }
        defaultDownloadSettingIDs.append(id)
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func setMessageClientEnabled(id: String, type: String, enabled: Bool) async throws -> NastoolCommandResponse {
        if let error {
            throw error
        }
        notificationStatusRequests.append(NotificationStatusRequest(id: id, type: type, enabled: enabled))
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func setMobilePushPreference(_ preference: MobilePushPreference, enabled: Bool) async throws -> NastoolCommandResponse {
        if let error {
            throw error
        }
        mobilePushPreferenceRequests.append(MobilePushPreferenceRequest(preference: preference, enabled: enabled))
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }
}
