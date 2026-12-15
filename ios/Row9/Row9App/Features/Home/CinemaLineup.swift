import SwiftUI

extension ForYouItem {
    var playbackLink: URL? {
        guard let url = mediaServerURL, let scheme = url.scheme?.lowercased(),
            ["http", "https"].contains(scheme), url.host != nil
        else { return nil }
        return url
    }

    var heroPath: String? {
        if let path = backdropPath?.nilIfEmpty { return path }
        guard local, !itemID.isEmpty, ["emby", "jellyfin"].contains(mediaServer?.lowercased()) else {
            return imagePath
        }
        var parts = URLComponents()
        parts.path = "/mediaserver/image"
        parts.queryItems = [
            URLQueryItem(name: "item_id", value: itemID), URLQueryItem(name: "image_type", value: "Backdrop"),
        ]
        return parts.string ?? imagePath
    }

    var lineupNote: String {
        let duration = runtimeMinutes > 0 ? "\(runtimeMinutes) 分钟" : nil
        return [duration, rating?.displayText.nilIfEmpty].compactMap { $0 }.joined(separator: " · ")
    }

    var programFacts: String {
        let minutes = runtimeMinutes > 0 ? "\(runtimeMinutes) 分钟" : nil
        return [
            year?.nilIfEmpty, minutes, genres.prefix(2).joined(separator: " / ").nilIfEmpty,
            rating?.displayText.nilIfEmpty,
        ].compactMap { $0 }.joined(separator: "  ·  ")
    }
}

struct CinemaLineup: View {
    let store: ForYouStore
    let api: any AuthenticatedImageAPI
    let baseURL: URL?
    let returnToHero: () -> Void
    let show: (ForYouItem) -> Void
    @Environment(\.horizontalSizeClass) private var width
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var selection: String?

    var body: some View {
        let items = store.lineup
        let index = items.firstIndex { $0.key == selection } ?? 0
        VStack(alignment: .leading, spacing: 12) {
            if store.canUndoFeedback {
                HStack {
                    Text("已隐藏推荐").font(.subheadline)
                    Spacer()
                    Button("撤销") { Task { await store.undoLastFeedback() } }
                }
                .padding(12).background(Cinema.wash, in: RoundedRectangle(cornerRadius: 12))
            } else if let message = store.errorMessage ?? store.statusMessage {
                Text(message).font(.footnote).foregroundStyle(Cinema.quiet)
            }
            if let active = items.first(where: { $0.key == selection }) ?? items.first {
                let sideBySide = width == .regular
                let layout =
                    sideBySide
                    ? AnyLayout(HStackLayout(alignment: .top, spacing: 26))
                    : AnyLayout(VStackLayout(spacing: 20))
                layout {
                    CinemaHero(
                        item: active, api: api, baseURL: baseURL, store: store,
                        canMove: items.count > 1,
                        move: { delta in
                            select(items[(index + delta + items.count) % items.count])
                        }, show: { show(active) }
                    )
                    .frame(maxWidth: .infinity)
                    .id("cinema.hero")
                    VStack(spacing: 6) {
                        HStack {
                            SectionHeading(title: store.lineupTitle, eyebrow: "电影", detail: "\(index + 1) / \(items.count)")
                            OrbitMark()
                        }
                        let start = (index / 5) * 5
                        VStack(spacing: 0) {
                            ForEach(Array(items.dropFirst(start).prefix(5))) { item in
                                Divider().overlay(Cinema.line)
                                let number = (items.firstIndex { $0.key == item.key } ?? 0) + 1
                                LineupRow(
                                    item: item, number: number, active: active.key == item.key,
                                    api: api, baseURL: baseURL
                                ) {
                                    if active.key == item.key {
                                        show(item)
                                    } else {
                                        select(item)
                                        if !sideBySide { returnToHero() }
                                    }
                                }
                            }
                        }
                    }
                    .frame(maxWidth: sideBySide ? 345 : .infinity)
                }

            }
        }
    }

    private func select(_ item: ForYouItem) {
        withAnimation(reduced ? nil : .easeInOut(duration: 0.23)) { selection = item.key }
    }
}

private struct CinemaHero: View {
    let item: ForYouItem
    let api: any AuthenticatedImageAPI
    let baseURL: URL?
    let store: ForYouStore
    let canMove: Bool
    let move: (Int) -> Void
    let show: () -> Void
    @Environment(\.dynamicTypeSize) private var size
    private var largeText: Bool { size >= .xxLarge }
    @ScaledMetric(relativeTo: .body) private var artHeight = 305.0

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 6) {
                if canMove {
                    button("chevron.left", label: "上一部") { move(-1) }
                    button("chevron.right", label: "下一部") { move(1) }
                }
                Spacer()
                Menu {
                    Button("加入继续观看", systemImage: "text.badge.plus") {
                        Task {
                            store.select(item)
                            guard store.currentCard?.item.key == item.key else { return }
                            await store.addCurrentToContinueWatching()
                        }
                    }
                    .disabled(
                        item.playbackPositionTicks > 0
                            || (store.currentCard?.item.key == item.key && store.isCurrentInContinueWatching))
                    Button("不感兴趣", systemImage: "hand.thumbsdown") {
                        Task {
                            store.select(item)
                            guard store.currentCard?.item.key == item.key else { return }
                            await store.hideCurrent()
                        }
                    }
                } label: {
                    Image(systemName: "ellipsis").frame(width: 36, height: 36)
                        .background(.black.opacity(0.42), in: Circle()).frame(width: 44, height: 44)
                }
                .accessibilityLabel("影片操作")
                .disabled(store.isSendingFeedback || store.isAddingToContinue || store.isLoading)
            }
            .padding(9)
            Spacer(minLength: 42)
            VStack(alignment: .leading, spacing: 5) {
                Text(item.headline)
                    .font(Cinema.heading(36)).lineLimit(2).minimumScaleFactor(0.74)
                    .accessibilityIdentifier("cinema.title")
                if let original = item.secondTitle {
                    Text(original).font(.custom("Baskerville-Italic", size: 21, relativeTo: .headline)).lineLimit(
                        1)
                }
                Text(item.programFacts).font(.caption).foregroundStyle(.white.opacity(0.95)).lineLimit(2)
                let buttonLayout =
                    largeText
                    ? AnyLayout(VStackLayout(alignment: .leading, spacing: 8))
                    : AnyLayout(HStackLayout(spacing: 10))
                buttonLayout {
                    if item.mediaDetailItem != nil {
                        Button(action: show) {
                            HStack {
                                Text("影片详情")
                                Image(systemName: "arrow.up.right").font(.caption)
                            }
                            .frame(minHeight: 42).padding(.horizontal, 14)
                            .foregroundStyle(.black).background(.white, in: RoundedRectangle(cornerRadius: 9))
                        }
                    }
                    if let url = item.playbackLink {
                        Link(destination: url) {
                            MediaServerBrandLabel(mediaServer: item.mediaServer)
                                .frame(minHeight: 42).padding(.horizontal, 14)
                                .background(.black.opacity(0.24), in: RoundedRectangle(cornerRadius: 9))
                                .overlay { RoundedRectangle(cornerRadius: 9).stroke(.white.opacity(0.48)) }
                        }
                    }
                }
                .font(.subheadline.weight(.semibold)).buttonStyle(.plain)
                .padding(.top, 10)
            }
            .padding(.horizontal, 20).padding(.bottom, 21)
            .transaction { $0.animation = nil }
        }
        .frame(minHeight: min(artHeight, 440))
        .foregroundStyle(.white)
        .background {
            HomeAuthenticatedRemoteImage(
                path: item.heroPath, baseURL: baseURL, api: api, fallbackPath: item.imagePath
            )
            .id(item.key).transition(.opacity)
            .overlay {
                LinearGradient(
                    stops: [
                        .init(color: .black.opacity(0.12), location: 0),
                        .init(color: .black.opacity(0.05), location: 0.24),
                        .init(color: .black.opacity(0.57), location: 0.59),
                        .init(color: .black.opacity(0.86), location: 1),
                    ], startPoint: .top, endPoint: .bottom)
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 17, style: .continuous))
        .contentShape(Rectangle())
        .simultaneousGesture(
            DragGesture(minimumDistance: 24).onEnded { value in
                let t = value.translation
                if canMove, abs(t.width) > 45, abs(t.width) > abs(t.height) * 1.4 {
                    move(t.width < 0 ? 1 : -1)
                }
            })
    }

    private func button(_ name: String, label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: name).font(.subheadline)
                .frame(width: 36, height: 36).background(.black.opacity(0.42), in: Circle())
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityLabel(label)
    }
}

struct LineupRow: View {
    let item: ForYouItem
    let number: Int
    let active: Bool
    let api: any AuthenticatedImageAPI
    let baseURL: URL?
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 11) {
                Text(String(format: "%02d", number)).font(.custom("Baskerville-Italic", size: 18))
                    .foregroundStyle(active ? Cinema.accent : Cinema.quiet).fixedSize().frame(minWidth: 23)
                HomeAuthenticatedRemoteImage(path: item.imagePath, baseURL: baseURL, api: api)
                    .frame(width: 36, height: 51)
                    .clipShape(RoundedRectangle(cornerRadius: 4)).rotationEffect(.degrees(active ? -4 : 0))
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.headline).font(.body.weight(.semibold)).lineLimit(2)
                    if let original = item.secondTitle {
                        Text(original).font(.custom("Baskerville-Italic", size: 16, relativeTo: .subheadline))
                            .foregroundStyle(Cinema.quiet).lineLimit(1)
                    } else if !item.lineupNote.isEmpty {
                        Text(item.lineupNote).font(.caption).foregroundStyle(Cinema.quiet).lineLimit(1)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                Text(item.year ?? "").font(.caption).monospacedDigit().fixedSize()
                Image(systemName: active ? "arrow.left" : "chevron.right").font(.caption).fixedSize()
            }
            .foregroundStyle(active ? Cinema.accent : Cinema.ink)
            .padding(.vertical, 10).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(active ? .isSelected : [])
        .accessibilityHint(active ? "查看影片详情" : "选中影片")
    }
}

struct ContinueRail: View {
    let items: [ForYouItem]
    let api: any AuthenticatedImageAPI
    let baseURL: URL?
    let show: (ForYouItem) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("继续观看").font(Cinema.heading(23)).padding(.horizontal, 18)
            ScrollView(.horizontal) {
                LazyHStack(spacing: 12) {
                    ForEach(items) { item in
                        Button {
                            show(item)
                        } label: {
                            VStack(alignment: .leading, spacing: 6) {
                                HomeAuthenticatedRemoteImage(
                                    path: item.heroPath, baseURL: baseURL, api: api,
                                    fallbackPath: item.imagePath
                                )
                                .frame(width: 190, height: 108).clipShape(RoundedRectangle(cornerRadius: 10))
                                .overlay(alignment: .bottom) {
                                    ProgressView(value: min(100, max(0, item.progressPercent)), total: 100)
                                        .tint(Cinema.vermilion).padding(.horizontal, 10).padding(.bottom, 7)
                                }
                                Text(item.headline).font(.subheadline.weight(.semibold)).lineLimit(1)
                            }.frame(width: 190, alignment: .leading)
                        }
                        .buttonStyle(.plain)
                    }
                }.scrollTargetLayout()
            }
            .contentMargins(.horizontal, 18, for: .scrollContent)
            .scrollTargetBehavior(.viewAligned).scrollIndicators(.hidden)
        }
    }
}
