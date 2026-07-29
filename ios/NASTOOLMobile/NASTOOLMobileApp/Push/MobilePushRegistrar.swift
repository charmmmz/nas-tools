import Foundation
import UserNotifications
import UIKit

protocol MobilePushAPI: Sendable {
    func fetchMobileSettings() async throws -> MobileSettingsResponse

    func registerDevice(
        deviceID: String,
        deviceToken: String,
        bundleID: String,
        environment: String,
        appVersion: String
    ) async throws -> MobilePushRegistrationResponse

    func registerLiveActivity(
        deviceID: String,
        downloadID: String,
        activityID: String,
        pushToken: String,
        environment: String,
        title: String,
        state: String,
        progress: Double,
        speed: String
    ) async throws -> MobileLiveActivityRegistrationResponse
}

extension NastoolAPIClient: MobilePushAPI {}

@MainActor
final class MobilePushRegistrar {
    private let api: MobilePushAPI
    private let notificationCenter: UNUserNotificationCenter
    private let application: UIApplication
    private let defaults: UserDefaults

    init(
        api: MobilePushAPI,
        notificationCenter: UNUserNotificationCenter = .current(),
        application: UIApplication = .shared,
        defaults: UserDefaults = .standard
    ) {
        self.api = api
        self.notificationCenter = notificationCenter
        self.application = application
        self.defaults = defaults
    }

    static func hexString(from data: Data) -> String {
        data.map { String(format: "%02x", $0) }.joined()
    }

    static func stableDeviceID(defaults: UserDefaults = .standard) -> String {
        let key = "nastool.mobile.device-id"
        if let existing = defaults.string(forKey: key), !existing.isEmpty {
            return existing
        }
        let id = UUID().uuidString.lowercased()
        defaults.set(id, forKey: key)
        return id
    }

    func requestAuthorizationAndRegisterForRemoteNotifications() async {
        guard
            let settings = try? await api.fetchMobileSettings().settings.mobilePush,
            settings.pushAvailable,
            settings.completionNotificationsEnabled
        else {
            return
        }
        let granted = (try? await notificationCenter.requestAuthorization(options: [.alert, .sound, .badge])) ?? false
        guard granted else {
            return
        }
        application.registerForRemoteNotifications()
    }

    func registerDeviceToken(_ deviceToken: Data) async {
        _ = try? await api.registerDevice(
            deviceID: Self.stableDeviceID(defaults: defaults),
            deviceToken: Self.hexString(from: deviceToken),
            bundleID: Bundle.main.bundleIdentifier ?? "com.charm.nastool.mobile",
            environment: Self.apnsEnvironment(),
            appVersion: Self.appVersion()
        )
    }

    static func apnsEnvironment() -> String {
        #if DEBUG
        return "development"
        #else
        return "production"
        #endif
    }

    static func appVersion() -> String {
        let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""
        let build = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? ""
        if version.isEmpty {
            return build
        }
        if build.isEmpty {
            return version
        }
        return "\(version) (\(build))"
    }
}

final class MobilePushAppDelegate: NSObject, UIApplicationDelegate {
    @MainActor var apiProvider: () -> MobilePushAPI? = { nil }

    func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
        Task { @MainActor [weak self] in
            guard let api = self?.apiProvider() else {
                return
            }
            await MobilePushRegistrar(api: api).registerDeviceToken(deviceToken)
        }
    }
}
