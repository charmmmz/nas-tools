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

    func startOrUpdate(task: DownloadTask) async {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            return
        }

        let content = ActivityContent(
            state: DownloadActivityAttributes.ContentState(task: task),
            staleDate: Calendar.current.date(byAdding: .minute, value: 10, to: .now)
        )

        if let activity = activitiesByDownloadID[task.id] {
            await activity.update(content)
            return
        }

        do {
            let activity = try Activity.request(
                attributes: DownloadActivityAttributes(downloadID: task.id),
                content: content,
                pushType: .token
            )
            activitiesByDownloadID[task.id] = activity
            observePushTokens(for: activity, task: task)
        } catch {
            do {
                let activity = try Activity.request(
                    attributes: DownloadActivityAttributes(downloadID: task.id),
                    content: content,
                    pushType: nil
                )
                activitiesByDownloadID[task.id] = activity
            } catch {
                return
            }
        }
    }

    func end(taskID: String) async {
        guard let activity = activitiesByDownloadID.removeValue(forKey: taskID) else {
            return
        }

        await activity.end(nil, dismissalPolicy: .immediate)
    }

    func registerForTest(task: DownloadTask, activityID: String, pushToken: Data) async {
        await register(task: task, activityID: activityID, pushToken: pushToken)
    }

    private func observePushTokens(for activity: Activity<DownloadActivityAttributes>, task: DownloadTask) {
        guard mobilePushAPI != nil else {
            return
        }
        Task { [weak self] in
            for await pushToken in activity.pushTokenUpdates {
                await self?.register(task: task, activityID: activity.id, pushToken: pushToken)
            }
        }
    }

    private func register(task: DownloadTask, activityID: String, pushToken: Data) async {
        guard let mobilePushAPI else {
            return
        }
        _ = try? await mobilePushAPI.registerLiveActivity(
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
    }
}
