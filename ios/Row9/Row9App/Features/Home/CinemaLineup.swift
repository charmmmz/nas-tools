import ImageIO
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

struct LineupPage {
    static let size = 5
    let items: [ForYouItem]
    let selectedIndex: Int

    init(items: [ForYouItem], selection: String?) {
        self.items = items
        selectedIndex = items.firstIndex { $0.key == selection } ?? 0
    }

    var start: Int { selectedIndex / Self.size * Self.size }
    var visible: ArraySlice<ForYouItem> { items.dropFirst(start).prefix(Self.size) }
    var rangeLabel: String { "\(start + 1)–\(start + visible.count)" }

    func adjacent(_ direction: Int) -> ForYouItem? {
        let target = start + direction * Self.size
        return items.indices.contains(target) ? items[target] : nil
    }
}

struct CinemaLineup: View {
    let store: ForYouStore
    let api: any AuthenticatedImageAPI
    let baseURL: URL?
    let show: (ForYouItem) -> Void
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var selection: String?
    @State private var showingAll = false

    var body: some View {
        let page = LineupPage(items: store.lineup, selection: selection)
        VStack(alignment: .leading, spacing: 10) {
            if store.canUndoFeedback {
                HStack {
                    Text("已隐藏推荐").font(.subheadline)
                    Spacer()
                    Button("撤销") { Task { await store.undoLastFeedback() } }
                }
                .padding(12).background(Cinema.wash, in: RoundedRectangle(cornerRadius: 12))
                .padding(.horizontal, 18)
            } else if let message = store.errorMessage ?? store.statusMessage {
                Text(message).font(.footnote).foregroundStyle(Cinema.quiet).padding(.horizontal, 18)
            }
            if !page.items.isEmpty {
                let active = page.items[page.selectedIndex]
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 0) {
                        heading(page.items.count).fixedSize()
                        Spacer(minLength: 4)
                        controls(page, active: active)
                    }
                    VStack(alignment: .leading, spacing: 0) {
                        heading(page.items.count)
                        controls(page, active: active)
                    }
                }
                .padding(.leading, 18).padding(.trailing, 6)
                VStack(spacing: 0) {
                    ForEach(Array(page.visible.enumerated()), id: \.element.key) { offset, item in
                        LineupPreviewRow(item: item, number: page.start + offset + 1, active: active.key == item.key,
                                         api: api, baseURL: baseURL) {
                            if active.key == item.key { show(item) } else { select(item) }
                        }
                    }
                }
                .simultaneousGesture(
                    DragGesture(minimumDistance: 24).onEnded { value in
                        let delta = value.translation
                        guard abs(delta.width) > 44, abs(delta.width) > abs(delta.height) * 1.5,
                              let target = page.adjacent(delta.width < 0 ? 1 : -1) else { return }
                        select(target)
                    })
            }
        }
        .sheet(isPresented: $showingAll) {
            NavigationStack {
                ScrollView {
                    LazyVStack(spacing: 0) {
                        ForEach(Array(page.items.enumerated()), id: \.element.key) { index, item in
                            LineupRow(item: item, number: index + 1, active: index == page.selectedIndex,
                                      api: api, baseURL: baseURL) {
                                select(item)
                                showingAll = false
                            }
                            Divider()
                        }
                    }
                    .padding(.horizontal, 18)
                }
                .background(Cinema.paper)
                .navigationTitle(store.lineupTitle)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .confirmationAction) { Button("关闭") { showingAll = false } }
                }
            }
            .presentationDragIndicator(.visible)
        }
    }

    private func heading(_ count: Int) -> some View {
        Button { showingAll = true } label: {
            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 10) {
                    Text("电影")
                    Rectangle().frame(width: 24, height: 1)
                    Text("共 \(count) 部").monospacedDigit()
                }
                .font(.caption.weight(.semibold)).tracking(1.4).foregroundStyle(Cinema.accent)
                HStack(spacing: 6) {
                    Text(store.lineupTitle).font(Cinema.heading())
                    Image(systemName: "chevron.right").font(.body.weight(.semibold))
                }
                .foregroundStyle(Cinema.ink)
            }
        }
        .buttonStyle(.plain)
        .accessibilityLabel("\(store.lineupTitle)，查看全部 \(count) 部电影")
        .accessibilityIdentifier("cinema.all")
    }

    private func controls(_ page: LineupPage, active: ForYouItem) -> some View {
        HStack(spacing: 0) {
            if page.items.count > LineupPage.size {
                pageButton("chevron.left", label: "上一页", target: page.adjacent(-1))
                Text(page.rangeLabel).font(.subheadline.monospacedDigit()).fixedSize()
                pageButton("chevron.right", label: "下一页", target: page.adjacent(1))
            }
            Menu {
                if let url = active.playbackLink {
                    Link(destination: url) { MediaServerBrandLabel(mediaServer: active.mediaServer) }
                }
                Button("加入继续观看", systemImage: "text.badge.plus") {
                    Task {
                        store.select(active)
                        guard store.currentCard?.item.key == active.key else { return }
                        await store.addCurrentToContinueWatching()
                    }
                }
                .disabled(store.isInContinueWatching(active))
                Button("不感兴趣", systemImage: "hand.thumbsdown") {
                    Task {
                        store.select(active)
                        guard store.currentCard?.item.key == active.key else { return }
                        await store.hideCurrent()
                    }
                }
            } label: {
                Image(systemName: "ellipsis").frame(width: 44, height: 44).contentShape(Rectangle())
            }
            .accessibilityLabel("影片操作，\(active.headline)")
            .disabled(store.isSendingFeedback || store.isAddingToContinue || store.isLoading)
        }
        .foregroundStyle(Cinema.quiet)
    }

    private func pageButton(_ symbol: String, label: String, target: ForYouItem?) -> some View {
        Button {
            if let target { select(target) }
        } label: {
            Image(systemName: symbol).font(.subheadline.weight(.medium))
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }
        .buttonStyle(.plain).disabled(target == nil).opacity(target == nil ? 0.3 : 1)
        .accessibilityLabel(label)
    }

    private func select(_ item: ForYouItem) {
        withAnimation(reduced ? nil : .easeInOut(duration: 0.21)) { selection = item.key }
    }
}

private struct LineupPreviewRow: View {
    let item: ForYouItem
    let number: Int
    let active: Bool
    let api: any AuthenticatedImageAPI
    let baseURL: URL?
    let action: () -> Void
    @Environment(\.displayScale) private var scale
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.accessibilityReduceMotion) private var reduced
    @ScaledMetric(relativeTo: .body) private var expandedHeight = 94.0
    @ScaledMetric(relativeTo: .body) private var rowHeight = 66.0
    @State private var poster: CGImage?
    @State private var scene: CGImage?

    private var facts: String {
        [item.year?.nilIfEmpty, item.genres.first?.nilIfEmpty,
         item.runtimeMinutes > 0 ? "\(item.runtimeMinutes) 分钟" : nil]
            .compactMap { $0 }.joined(separator: " · ")
    }

    var body: some View {
        let posterURL = HomeImageURLResolver.resolvedURL(path: item.imagePath, baseURL: baseURL)
        let sceneURL = HomeImageURLResolver.resolvedURL(path: item.heroPath, baseURL: baseURL)
        Button(action: action) {
            GeometryReader { proxy in
                let wide = proxy.size.width >= 610
                let artWidth = min(proxy.size.width * 0.65, expandedHeight * 3.9)
                HStack(spacing: 11) {
                    Text(String(format: "%02d", number)).font(.custom("Baskerville-Italic", fixedSize: 19))
                        .foregroundStyle(active ? Cinema.accent : Cinema.quiet).frame(width: 23)
                    if !active {
                        ZStack {
                            RoundedRectangle(cornerRadius: 4).fill(Cinema.wash)
                            if let poster {
                                Image(decorative: poster, scale: scale).resizable().scaledToFill()
                            } else {
                                Image(systemName: "film").font(.caption).foregroundStyle(Cinema.quiet)
                            }
                        }
                        .frame(width: 32, height: 46).clipShape(RoundedRectangle(cornerRadius: 4))
                        .rotationEffect(.degrees(-4))
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.headline).font(.body.weight(.semibold)).lineLimit(2)
                            .foregroundStyle(active ? Cinema.accent : Cinema.ink)
                        if let original = item.secondTitle, !typeSize.isAccessibilitySize {
                            Text(original).font(.custom("Baskerville-Italic", size: 14, relativeTo: .subheadline))
                                .lineLimit(1)
                        } else if !active && !item.lineupNote.isEmpty && !typeSize.isAccessibilitySize {
                            Text(item.lineupNote).font(.caption).lineLimit(1)
                        }
                        if active {
                            Text(wide ? item.programFacts : facts)
                                .font(.caption).lineLimit(typeSize.isAccessibilitySize ? 2 : 1).minimumScaleFactor(0.8)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    if active {
                        Spacer(minLength: artWidth * (typeSize.isAccessibilitySize ? 0.28 : 0.6) - 34)
                    } else if !typeSize.isAccessibilitySize {
                        Text(item.year ?? "").font(.caption).monospacedDigit().fixedSize()
                    }
                    Image(systemName: active ? "arrow.up.right" : "chevron.right")
                        .font(.caption.weight(.semibold)).foregroundStyle(active ? .white : Cinema.quiet)
                        .shadow(color: active ? .black.opacity(0.7) : .clear, radius: 2)
                }
                .padding(.horizontal, 18)
                .frame(width: proxy.size.width, height: proxy.size.height)
                .background(alignment: .trailing) {
                    ZStack {
                        LinearGradient(colors: [Cinema.wash, Cinema.quiet], startPoint: .leading, endPoint: .trailing)
                        if let image = scene ?? poster {
                            Image(decorative: image, scale: scale).resizable().scaledToFill()
                        }
                    }
                    .frame(width: artWidth, height: expandedHeight).clipped()
                    .overlay {
                        LinearGradient(colors: [.clear, .black.opacity(0.45)],
                                       startPoint: UnitPoint(x: 0.8, y: 0.5), endPoint: .trailing)
                    }
                    .mask {
                        LinearGradient(stops: [
                            .init(color: .clear, location: 0),
                            .init(color: .black.opacity(0.12), location: 0.35),
                            .init(color: .black, location: 0.69)
                        ], startPoint: .leading, endPoint: .trailing)
                    }
                    .opacity(active ? (typeSize.isAccessibilitySize ? 0.22 : 1) : 0)
                    .accessibilityHidden(true)
                }
            }
            .frame(height: active ? expandedHeight : max(56, rowHeight))
            .clipped().contentShape(Rectangle())
            .overlay(alignment: .top) { Divider().padding(.horizontal, 18) }
        }
        .foregroundStyle(Cinema.quiet).buttonStyle(.plain)
        .accessibilityLabel([String(number), item.headline, item.secondTitle, active ? item.programFacts : item.year]
            .compactMap { $0 }.joined(separator: "，"))
        .accessibilityAddTraits(active ? .isSelected : [])
        .accessibilityHint(active ? "查看影片详情" : "展开影片")
        .accessibilityIdentifier("cinema.row.\(number)")
        // The five mounted rows keep both crops ready, even while their backdrop is transparent.
        .task(id: posterURL) {
            poster = nil
            let value = await thumbnail(posterURL, size: 100)
            if !Task.isCancelled { poster = value }
        }
        .task(id: sceneURL, priority: .utility) {
            scene = nil
            guard sceneURL != posterURL else { return }
            let value = await thumbnail(sceneURL, size: 420)
            guard !Task.isCancelled else { return }
            withAnimation(reduced ? nil : .easeOut(duration: 0.18)) { scene = value }
        }
    }

    private func thumbnail(_ url: URL?, size: CGFloat) async -> CGImage? {
        guard let url, let data = try? await api.fetchAuthenticatedImage(from: url), !Task.isCancelled else {
            return nil
        }
        return await Self.decode(data, maxPixels: Int(size * scale))
    }

    private nonisolated static func decode(_ data: Data, maxPixels: Int) async -> CGImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        return CGImageSourceCreateThumbnailAtIndex(source, 0, [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceShouldCacheImmediately: true,
            kCGImageSourceThumbnailMaxPixelSize: maxPixels
        ] as CFDictionary)
    }
}

struct LineupPlaceholder: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeading(title: "片库精选", eyebrow: "电影")
            VStack(spacing: 0) {
                ForEach(0..<5) { index in
                    HStack(spacing: 12) {
                        RoundedRectangle(cornerRadius: 4).frame(width: 32, height: 46)
                        Capsule().frame(width: index.isMultiple(of: 2) ? 112 : 156, height: 10)
                    }
                    .foregroundStyle(Cinema.wash).frame(height: index == 0 ? 94 : 66)
                }
            }.padding(.leading, 34)
        }
        .padding(.horizontal, 18)
        .redacted(reason: .placeholder)
        .accessibilityElement(children: .ignore).accessibilityLabel("正在加载片单")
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
                Image(systemName: active ? "checkmark" : "chevron.right").font(.caption).fixedSize()
            }
            .foregroundStyle(active ? Cinema.accent : Cinema.ink)
            .padding(.vertical, 10).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(active ? .isSelected : [])
        .accessibilityHint("选中影片")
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
