@preconcurrency import ActivityKit
import Foundation
import UIKit

extension DownloadActivityAttributes.ContentState {
    init(task: DownloadTask, posterURL: URL? = nil, posterImageData: Data? = nil) {
        self.init(
            title: task.liveActivityTitle,
            speedText: task.speedText,
            state: task.state,
            progress: task.progress,
            mediaInfoText: task.liveActivityMediaInfoText,
            posterURLString: posterURL?.absoluteString,
            posterImageData: posterImageData
        )
    }
}

enum LiveActivityPosterImageProcessor {
    static let maxInlineByteCount = 2_400
    static let maxAttributeFallbackByteCount = 2_500

    static func thumbnailJPEGData(
        from data: Data,
        maxPixelSize: CGFloat = 156,
        compressionQuality: CGFloat = 0.68,
        maxByteCount: Int = maxInlineByteCount
    ) -> Data? {
        guard let image = UIImage(data: data) else {
            return nil
        }
        let maxDimension = max(image.size.width, image.size.height)
        guard maxDimension > 0 else {
            return nil
        }

        let pixelSizes = candidatePixelSizes(from: maxPixelSize)
        let qualities = candidateQualities(from: compressionQuality)
        var smallestData: Data?

        for pixelSize in pixelSizes {
            let thumbnail = resizedImage(image, maxPixelSize: pixelSize, sourceMaxDimension: maxDimension)
            for quality in qualities {
                guard let data = thumbnail.jpegData(compressionQuality: quality) else {
                    continue
                }
                if data.count <= maxByteCount {
                    return data
                }
                if smallestData == nil || data.count < smallestData!.count {
                    smallestData = data
                }
            }
        }

        if let smallestData, smallestData.count <= maxByteCount {
            return smallestData
        }
        return nil
    }

    static func fallbackJPEGData(from data: Data) -> Data? {
        thumbnailJPEGData(
            from: data,
            maxPixelSize: 216,
            compressionQuality: 0.64,
            maxByteCount: maxAttributeFallbackByteCount
        )
    }

    private static func candidatePixelSizes(from maxPixelSize: CGFloat) -> [CGFloat] {
        [maxPixelSize, 192, 168, 156, 140, 128, 112, 96, 84, 72, 64]
            .map { min($0, maxPixelSize) }
            .reduce(into: [CGFloat]()) { result, value in
                if !result.contains(value) {
                    result.append(value)
                }
            }
    }

    private static func candidateQualities(from compressionQuality: CGFloat) -> [CGFloat] {
        [compressionQuality, 0.58, 0.50, 0.44, 0.38, 0.32]
            .map { min($0, compressionQuality) }
            .reduce(into: [CGFloat]()) { result, value in
                if !result.contains(value) {
                    result.append(value)
                }
            }
    }

    private static func resizedImage(
        _ image: UIImage,
        maxPixelSize: CGFloat,
        sourceMaxDimension: CGFloat
    ) -> UIImage {
        let scale = min(1, maxPixelSize / sourceMaxDimension)
        let targetSize = CGSize(width: image.size.width * scale, height: image.size.height * scale)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        format.opaque = true
        let renderer = UIGraphicsImageRenderer(size: targetSize, format: format)
        return renderer.image { _ in
            image.draw(in: CGRect(origin: .zero, size: targetSize))
        }
    }
}

struct LiveActivityPosterImages {
    let contentStateData: Data?
    let attributeFallbackData: Data?
}

enum LiveActivityPosterAttributeRefreshPolicy {
    static func shouldRecreateActivity(
        existingPosterURL: URL?,
        existingFallbackData: Data?,
        requestedPosterURL: URL?,
        requestedFallbackData: Data?
    ) -> Bool {
        if let requestedPosterURL, existingPosterURL != requestedPosterURL {
            return true
        }
        return existingFallbackData == nil && requestedFallbackData != nil
    }
}

enum LiveActivityPosterImageLoader {
    static func posterImages(from url: URL?) async -> LiveActivityPosterImages {
        guard let url else {
            return LiveActivityPosterImages(contentStateData: nil, attributeFallbackData: nil)
        }
        var request = URLRequest(url: url)
        request.cachePolicy = .returnCacheDataElseLoad
        request.timeoutInterval = 5
        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            if let httpResponse = response as? HTTPURLResponse,
               !(200..<300).contains(httpResponse.statusCode) {
                return LiveActivityPosterImages(contentStateData: nil, attributeFallbackData: nil)
            }
            return LiveActivityPosterImages(
                contentStateData: LiveActivityPosterImageProcessor.thumbnailJPEGData(from: data),
                attributeFallbackData: LiveActivityPosterImageProcessor.fallbackJPEGData(from: data)
            )
        } catch {
            return LiveActivityPosterImages(contentStateData: nil, attributeFallbackData: nil)
        }
    }

    static func thumbnailData(from url: URL?) async -> Data? {
        await posterImages(from: url).contentStateData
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

    func startOrUpdate(task: DownloadTask, imageBaseURL: URL? = nil) async -> LiveActivityTrackingResult {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            return .activitiesDisabled
        }

        let posterURL = HomeImageURLResolver.resolvedURL(path: task.imagePath, baseURL: imageBaseURL)
        let posterImages = await LiveActivityPosterImageLoader.posterImages(from: posterURL)
        let content = ActivityContent(
            state: DownloadActivityAttributes.ContentState(
                task: task,
                posterURL: posterURL,
                posterImageData: nil
            ),
            staleDate: Calendar.current.date(byAdding: .minute, value: 10, to: .now)
        )

        if let activity = existingActivity(for: task.id) {
            if LiveActivityPosterAttributeRefreshPolicy.shouldRecreateActivity(
                existingPosterURL: activity.attributes.posterURL,
                existingFallbackData: activity.attributes.posterFallbackImageData,
                requestedPosterURL: posterURL,
                requestedFallbackData: posterImages.attributeFallbackData
            ) {
                await activity.end(nil, dismissalPolicy: .immediate)
                activitiesByDownloadID[task.id] = nil
            } else {
                await activity.update(content)
                activitiesByDownloadID[task.id] = activity
                return .updated
            }
        }

        do {
            let remoteUpdatesAvailable = await remoteLiveActivityUpdatesAvailable()
            let activity = try Activity.request(
                attributes: DownloadActivityAttributes(
                    downloadID: task.id,
                    posterURLString: posterURL?.absoluteString,
                    posterFallbackImageData: posterImages.attributeFallbackData
                ),
                content: content,
                pushType: remoteUpdatesAvailable ? .token : nil
            )
            activitiesByDownloadID[task.id] = activity
            guard remoteUpdatesAvailable else {
                return .localOnly
            }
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
                    attributes: DownloadActivityAttributes(
                        downloadID: task.id,
                        posterURLString: posterURL?.absoluteString,
                        posterFallbackImageData: posterImages.attributeFallbackData
                    ),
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

    private func remoteLiveActivityUpdatesAvailable() async -> Bool {
        guard let mobilePushAPI else {
            return false
        }
        guard let settings = try? await mobilePushAPI.fetchMobileSettings().settings.mobilePush else {
            return false
        }
        return settings.showsPushOptions && settings.liveActivityUpdatesEnabled
    }

    private func existingActivity(for downloadID: String) -> Activity<DownloadActivityAttributes>? {
        guard let activity = Activity<DownloadActivityAttributes>.activities.first(where: {
            $0.attributes.downloadID == downloadID
        }) else {
            activitiesByDownloadID[downloadID] = nil
            return nil
        }
        activitiesByDownloadID[downloadID] = activity
        return activity
    }

    func isTracking(taskID: String) -> Bool {
        existingActivity(for: taskID) != nil
    }

    func end(taskID: String) async {
        guard let activity = existingActivity(for: taskID) else {
            return
        }
        activitiesByDownloadID[taskID] = nil
        await activity.end(nil, dismissalPolicy: .immediate)
        if let api = mobilePushAPI as? NastoolAPIClient {
            _ = try? await api.endLiveActivity(deviceID: deviceIDProvider(), activityID: activity.id, reason: "user")
        }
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
                title: task.liveActivityTitle,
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
