@preconcurrency import ActivityKit
import SwiftUI
import UIKit
import WidgetKit

struct NASTOOLStatusEntry: TimelineEntry {
    let date: Date
}

struct NASTOOLStatusProvider: TimelineProvider {
    func placeholder(in context: Context) -> NASTOOLStatusEntry {
        NASTOOLStatusEntry(date: .now)
    }

    func getSnapshot(in context: Context, completion: @escaping (NASTOOLStatusEntry) -> Void) {
        completion(NASTOOLStatusEntry(date: .now))
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<NASTOOLStatusEntry>) -> Void) {
        completion(Timeline(entries: [NASTOOLStatusEntry(date: .now)], policy: .never))
    }
}

struct NASTOOLStatusWidgetView: View {
    let entry: NASTOOLStatusEntry

    var body: some View {
        Text("NASTOOL")
            .font(.headline)
            .containerBackground(.background, for: .widget)
    }
}

struct NASTOOLStatusWidget: Widget {
    let kind = "NASTOOLStatusWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: NASTOOLStatusProvider()) { entry in
            NASTOOLStatusWidgetView(entry: entry)
        }
        .configurationDisplayName("NASTOOL")
        .description("Quick NASTOOL status.")
    }
}

enum LiveActivityLayout {
    static let lockScreenPosterSize = CGSize(width: 36, height: 52)
    static let lockScreenHorizontalPadding: CGFloat = 14
    static let lockScreenVerticalPadding: CGFloat = 8
    static let lockScreenContentSpacing: CGFloat = 4
    static let lockScreenPosterSpacing: CGFloat = 9
    static let dynamicIslandExpandedPosterSize = CGSize(width: 52, height: 72)
    static let dynamicIslandCompactPosterSize = CGSize(width: 22, height: 22)
}

struct DownloadLiveActivityWidget: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: DownloadActivityAttributes.self) { context in
            DownloadLiveActivityView(attributes: context.attributes, state: context.state)
                .activityBackgroundTint(.clear)
                .activitySystemActionForegroundColor(.white)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    DownloadPosterThumbnail(
                        imageData: context.durablePosterImageData,
                        url: context.posterURL,
                        width: LiveActivityLayout.dynamicIslandExpandedPosterSize.width,
                        height: LiveActivityLayout.dynamicIslandExpandedPosterSize.height,
                        prefersRemoteImage: true
                    )
                }

                DynamicIslandExpandedRegion(.center) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(context.state.displayTitle)
                            .font(.subheadline.weight(.semibold))
                            .lineLimit(1)
                            .truncationMode(.tail)
                            .minimumScaleFactor(0.86)
                            .layoutPriority(1)

                        if !context.state.displayMediaInfoText.isEmpty {
                            Text(context.state.displayMediaInfoText)
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                                .lineLimit(1)
                                .minimumScaleFactor(0.82)
                        }

                        HStack(spacing: 8) {
                            ProgressView(value: context.state.progress, total: 100)
                                .frame(maxWidth: .infinity)

                            if !context.state.displayTransferStatusText.isEmpty {
                                Text(context.state.displayTransferStatusText)
                                    .font(.caption2.monospacedDigit())
                                    .foregroundStyle(.secondary)
                                    .lineLimit(1)
                                    .minimumScaleFactor(0.82)
                                    .layoutPriority(1)
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            } compactLeading: {
                if context.durablePosterImageData != nil || context.posterURL != nil {
                    DownloadPosterThumbnail(
                        imageData: context.durablePosterImageData,
                        url: context.posterURL,
                        width: LiveActivityLayout.dynamicIslandCompactPosterSize.width,
                        height: LiveActivityLayout.dynamicIslandCompactPosterSize.height,
                        prefersRemoteImage: true
                    )
                } else {
                    Image(systemName: "arrow.down.circle")
                }
            } compactTrailing: {
                Text("\(Int(context.state.progress.rounded()))%")
                    .monospacedDigit()
            } minimal: {
                Image(systemName: "arrow.down.circle")
            }
        }
    }
}

private struct DownloadLiveActivityView: View {
    let attributes: DownloadActivityAttributes
    let state: DownloadActivityAttributes.ContentState

    var body: some View {
        HStack(alignment: .center, spacing: LiveActivityLayout.lockScreenPosterSpacing) {
            DownloadPosterThumbnail(
                imageData: durablePosterImageData,
                url: posterURL,
                width: LiveActivityLayout.lockScreenPosterSize.width,
                height: LiveActivityLayout.lockScreenPosterSize.height,
                prefersRemoteImage: true
            )

            VStack(alignment: .leading, spacing: LiveActivityLayout.lockScreenContentSpacing) {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(state.displayTitle)
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.white)
                        .lineLimit(1)
                }

                if !state.displayMediaInfoText.isEmpty {
                    Text(state.displayMediaInfoText)
                        .font(.caption2.weight(.medium))
                        .foregroundStyle(.white.opacity(0.78))
                        .lineLimit(1)
                }

                DownloadProgressBar(progress: state.progress)

                Text(state.displayTransferStatusText)
                    .font(.caption2)
                    .foregroundStyle(.white.opacity(0.72))
                    .lineLimit(1)
            }
        }
        .padding(.horizontal, LiveActivityLayout.lockScreenHorizontalPadding)
        .padding(.vertical, LiveActivityLayout.lockScreenVerticalPadding)
        .background {
            DownloadPosterBackdrop(imageData: durablePosterImageData, url: posterURL)
        }
    }

    private var posterURL: URL? {
        state.posterURL ?? attributes.posterURL
    }

    private var durablePosterImageData: Data? {
        attributes.posterFallbackImageData
    }
}

private struct DownloadProgressBar: View {
    let progress: Double

    private var clampedProgress: Double {
        min(max(progress, 0), 100)
    }

    var body: some View {
        GeometryReader { proxy in
            let fillWidth = proxy.size.width * (clampedProgress / 100)

            ZStack(alignment: .leading) {
                Capsule()
                    .fill(.white.opacity(0.16))

                Capsule()
                    .fill(.white.opacity(0.82))
                    .frame(width: max(4, fillWidth))

                Text("\(Int(clampedProgress.rounded()))%")
                    .font(.system(size: 8.5, weight: .semibold, design: .rounded).monospacedDigit())
                    .foregroundStyle(.white.opacity(0.58))
                    .frame(maxWidth: .infinity, alignment: .trailing)
                    .padding(.trailing, 5)
            }
        }
        .frame(height: 12)
    }
}

private struct DownloadPosterBackdrop: View {
    let imageData: Data?
    let url: URL?

    var body: some View {
        ZStack {
            LinearGradient(
                colors: [
                    Color(red: 0.10, green: 0.12, blue: 0.16),
                    Color(red: 0.04, green: 0.05, blue: 0.07)
                ],
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )

            if let image = DownloadPosterImage(imageData: imageData) {
                image
                    .resizable()
                    .scaledToFill()
                    .blur(radius: 28)
                    .scaleEffect(1.35)
                    .saturation(1.18)
                    .opacity(0.72)
                    .overlay(.black.opacity(0.42))
            } else if let url {
                AsyncImage(url: url) { phase in
                    if let image = phase.image {
                        image
                            .resizable()
                            .scaledToFill()
                            .blur(radius: 28)
                            .scaleEffect(1.35)
                            .saturation(1.18)
                            .opacity(0.72)
                            .overlay(.black.opacity(0.42))
                    }
                }
            }
        }
        .clipped()
    }
}

private struct DownloadPosterThumbnail: View {
    let imageData: Data?
    let url: URL?
    let width: CGFloat
    let height: CGFloat
    var prefersRemoteImage = false

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 7, style: .continuous)
                .fill(.white.opacity(0.12))

            if prefersRemoteImage, let url {
                RemotePosterImage(url: url, fallbackData: imageData)
            } else if let image = DownloadPosterImage(imageData: imageData) {
                image
                    .resizable()
                    .scaledToFill()
            } else if let url {
                AsyncImage(url: url) { phase in
                    if let image = phase.image {
                        image
                            .resizable()
                            .scaledToFill()
                    } else {
                        Image(systemName: "film")
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(.white.opacity(0.68))
                    }
                }
            } else {
                Image(systemName: "film")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.white.opacity(0.68))
            }
        }
        .frame(width: width, height: height)
        .clipShape(RoundedRectangle(cornerRadius: 7, style: .continuous))
    }
}

private struct RemotePosterImage: View {
    let url: URL
    let fallbackData: Data?

    var body: some View {
        AsyncImage(url: url) { phase in
            if let image = phase.image {
                image
                    .resizable()
                    .scaledToFill()
            } else if let fallback = DownloadPosterImage(imageData: fallbackData) {
                fallback
                    .resizable()
                    .scaledToFill()
            } else {
                Image(systemName: "film")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.white.opacity(0.68))
            }
        }
    }
}

private func DownloadPosterImage(imageData: Data?) -> Image? {
    guard let imageData, let uiImage = UIImage(data: imageData) else {
        return nil
    }
    return Image(uiImage: uiImage)
}

private extension ActivityViewContext where Attributes == DownloadActivityAttributes {
    var posterURL: URL? {
        state.posterURL ?? attributes.posterURL
    }

    var durablePosterImageData: Data? {
        attributes.posterFallbackImageData
    }
}

@main
struct NASTOOLMobileWidgets: WidgetBundle {
    var body: some Widget {
        NASTOOLStatusWidget()
        DownloadLiveActivityWidget()
    }
}
