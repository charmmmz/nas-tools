@preconcurrency import ActivityKit
import Foundation

extension DownloadActivityAttributes.ContentState {
    init(task: DownloadTask) {
        self.init(
            title: task.displayTitle,
            speedText: task.speedText,
            state: task.state,
            progress: task.progress
        )
    }
}

enum LiveActivityTrackingResult: Equatable {
    case started
    case updated
    case registered
    case waitingForPushToken
    case localOnly
    case activitiesDisabled
    case registrationUnavailable
    case registrationFailed(String)
    case startFailed(String)

    var message: String {
        switch self {
        case .started:
            "Live Activity started."
        case .updated:
            "Live Activity updated."
        case .registered:
            "Live Activity tracking is connected to NAS."
        case .waitingForPushToken:
            "Live Activity started. Waiting for iOS push token."
        case .localOnly:
            "Live Activity started locally, but NAS push updates are unavailable."
        case .activitiesDisabled:
            "Live Activities are disabled for this app."
        case .registrationUnavailable:
            "Live Activity started, but NAS registration is unavailable."
        case .registrationFailed(let message):
            "Live Activity started, but NAS registration failed: \(message)"
        case .startFailed(let message):
            "Live Activity failed to start: \(message)"
        }
    }

    var isError: Bool {
        switch self {
        case .activitiesDisabled, .registrationFailed, .startFailed:
            true
        default:
            false
        }
    }
}

@MainActor
final class LiveActivityController {
    private var activitiesByDownloadID: [String: Activity<DownloadActivityAttributes>] = [:]
    private let mobilePushAPI: MobilePushAPI?
    private let deviceIDProvider: () -> String
    private let environmentProvider: () -> String

    init(
        mobilePushAPI: MobilePushAPI? = nil,
        deviceIDProvider: @escaping () -> String = { MobilePushRegistrar.stableDeviceID() },
        environmentProvider: @escaping () -> String = { MobilePushRegistrar.apnsEnvironment() }
    ) {
        self.mobilePushAPI = mobilePushAPI
        self.deviceIDProvider = deviceIDProvider
        self.environmentProvider = environmentProvider
    }

    func startOrUpdate(task: DownloadTask) async -> LiveActivityTrackingResult {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            return .activitiesDisabled
        }

        let content = ActivityContent(
            state: DownloadActivityAttributes.ContentState(task: task),
            staleDate: Calendar.current.date(byAdding: .minute, value: 10, to: .now)
        )

        if let activity = activitiesByDownloadID[task.id] {
            await activity.update(content)
            return .updated
        }

        do {
            let activity = try Activity.request(
                attributes: DownloadActivityAttributes(downloadID: task.id),
                content: content,
                pushType: .token
            )
            activitiesByDownloadID[task.id] = activity
            observePushTokens(for: activity, task: task)
            guard mobilePushAPI != nil else {
                return .registrationUnavailable
            }
            guard let pushToken = activity.pushToken else {
                return .waitingForPushToken
            }
            return await register(task: task, activityID: activity.id, pushToken: pushToken)
        } catch {
            do {
                let activity = try Activity.request(
                    attributes: DownloadActivityAttributes(downloadID: task.id),
                    content: content,
                    pushType: nil
                )
                activitiesByDownloadID[task.id] = activity
                return .localOnly
            } catch {
                return .startFailed(error.localizedDescription)
            }
        }
    }

    func end(taskID: String) async {
        guard let activity = activitiesByDownloadID.removeValue(forKey: taskID) else {
            return
        }

        await activity.end(nil, dismissalPolicy: .immediate)
    }

    func registerForTest(task: DownloadTask, activityID: String, pushToken: Data) async -> LiveActivityTrackingResult {
        await register(task: task, activityID: activityID, pushToken: pushToken)
    }

    private func observePushTokens(for activity: Activity<DownloadActivityAttributes>, task: DownloadTask) {
        guard mobilePushAPI != nil else {
            return
        }
        Task { [weak self] in
            for await pushToken in activity.pushTokenUpdates {
                _ = await self?.register(task: task, activityID: activity.id, pushToken: pushToken)
            }
        }
    }

    private func register(task: DownloadTask, activityID: String, pushToken: Data) async -> LiveActivityTrackingResult {
        guard let mobilePushAPI else {
            return .registrationUnavailable
        }
        do {
            let response = try await mobilePushAPI.registerLiveActivity(
                deviceID: deviceIDProvider(),
                downloadID: task.id,
                activityID: activityID,
                pushToken: MobilePushRegistrar.hexString(from: pushToken),
                environment: environmentProvider(),
                title: task.displayTitle,
                state: task.state,
                progress: task.progress,
                speed: task.speedText
            )
            let success = response.success ?? (response.code == 0)
            if success && response.data.activityRegistered {
                return .registered
            }
            return .registrationFailed("Server rejected the activity token.")
        } catch {
            return .registrationFailed(error.localizedDescription)
        }
    }
}
