import SwiftUI
import UIKit

typealias HomeViewAPI = HomeAPI & HomeFeaturedAPI & HomeDetailAPI
    & PlaybackAPI & ForYouAPI & AuthenticatedImageAPI

struct HomeView: View {
    @Environment(\.openURL) private var openURL
    @State private var store: HomeStore
    @State private var featuredStore: HomeFeaturedStore
    let forYouStore: ForYouStore
    @State private var playbackStore: PlaybackStore
    @State private var isShowingRegionSheet = false
    @State private var selectedItem: MediaDetailItem?
    @State private var fullLineupStart: String?
    @State private var lineupArtwork = LineupArtwork()
    @State private var lineupDetail: MediaDetailItem?
    @State private var selectedDetailDetent: PresentationDetent = .medium
    @State private var detailCache = HomeMediaDetailCache()

    private let detailAPI: any HomeDetailAPI
    private let authenticatedImageAPI: any AuthenticatedImageAPI
    private let imageBaseURL: URL?

    init(
        api: any HomeViewAPI,
        imageBaseURL: URL? = nil,
        recommendations: ForYouStore? = nil
    ) {
        _store = State(initialValue: HomeStore(api: api))
        _featuredStore = State(initialValue: HomeFeaturedStore(api: api))
        forYouStore = recommendations ?? ForYouStore(api: api)
        _playbackStore = State(initialValue: PlaybackStore(api: api))
        self.detailAPI = api
        self.authenticatedImageAPI = api
        self.imageBaseURL = imageBaseURL
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if !forYouStore.lineup.isEmpty || forYouStore.canUndoFeedback {
                    CinemaLineup(store: forYouStore, api: authenticatedImageAPI, baseURL: imageBaseURL,
                                 display: .preview { fullLineupStart = $0 }, artwork: lineupArtwork, show: openFilm)
                } else if forYouStore.isLoading {
                    LineupPlaceholder()
                } else if featuredStore.movie != nil || featuredStore.isLoading {
                    HomeFeaturedSection(
                        movie: featuredStore.movie,
                        personalized: featuredStore.personalized,
                        isLoading: featuredStore.isLoading,
                        isSwitching: featuredStore.isSwitching,
                        canLoadNext: featuredStore.canLoadNext,
                        isAddingToContinue: featuredStore.isAddingToContinue,
                        isInContinueWatching:
                            featuredStore.isCurrentInContinueWatching,
                        imageBaseURL: imageBaseURL,
                        imageAPI: authenticatedImageAPI,
                        onShowDetails: { movie in
                            selectedDetailDetent = .medium
                            selectedItem = movie.mediaDetailItem
                        },
                        onOpenMediaServer: { url in
                            UIApplication.shared.open(url, options: [:])
                        },
                        onAddToContinue: {
                            Task {
                                await featuredStore
                                    .addCurrentToContinueWatching()
                            }
                        },
                        onLoadNext: {
                            Task {
                                await featuredStore.loadNext()
                            }
                        }
                    )
                    .padding(.horizontal)
                }

                if !forYouStore.inProgress.isEmpty {
                    ContinueRail(items: forYouStore.inProgress, api: authenticatedImageAPI, baseURL: imageBaseURL) { film in
                        if let url = film.playbackLink { openURL(url) } else { openFilm(film) }
                    }
                }
                if !playbackStore.sessions.isEmpty {
                    CurrentPlaybackSection(
                        sessions: playbackStore.sessions,
                        imageBaseURL: imageBaseURL
                    )
                    .padding(.horizontal)
                }

                SectionHeading(title: "探索", eyebrow: "DISCOVER")
                    .padding(.horizontal, 18).padding(.top, 12)
                HomeHeader(
                    groupSelection: groupSelection,
                    filterSelection: filterSelection,
                    filters: store.filters,
                    regionTitle: regionTitle,
                    isRegionScoped: store.selectedGroup == .popular,
                    onRegionTap: {
                        isShowingRegionSheet = true
                    }
                )

                if let errorMessage = store.errorMessage {
                    Text(errorMessage)
                        .font(.footnote)
                        .foregroundStyle(.red)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal)
                }

                if store.items.isEmpty {
                    HomeEmptyState(isLoading: store.isLoading)
                        .frame(maxWidth: .infinity)
                        .padding(.top, 56)
                } else {
                    HomePosterWall(
                        items: store.items,
                        ratingSource: store.selectedGroup.posterRatingSource,
                        isRefreshing: HomePosterLoadingPresentation.showsRefreshOverlay(
                            isRefreshingItems: store.isRefreshingItems,
                            itemCount: store.items.count
                        ),
                        imageBaseURL: imageBaseURL,
                        onSelect: { item in
                            let ratingSources = item.ratings.map(\.source).joined(separator: ",")
                            print("[Home] selected tmdbID=\(item.tmdbID) id=\(item.id) type=\(item.type) title=\"\(item.title)\" ratings=\(ratingSources)")
                            selectedDetailDetent = .medium
                            selectedItem = item.mediaDetailItem
                        },
                        onLastItemAppear: {
                            Task {
                                await store.loadMore()
                            }
                        }
                    )
                    .padding(.horizontal)

                    if HomePosterLoadingPresentation.showsPaginationSpinner(
                        isLoading: store.isLoading,
                        isRefreshingItems: store.isRefreshingItems,
                        itemCount: store.items.count
                    ) {
                        ProgressView()
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 18)
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.top, 12)
            .padding(.bottom, 24)
        }
        .scrollContentBackground(.hidden)
        .background(.clear)
        .background(Cinema.paper)
        .foregroundStyle(Cinema.ink)
        .refreshable {
            await forYouStore.reload()
            if forYouStore.lineup.isEmpty { await featuredStore.reloadCurrent() }
            await store.loadInitial()
            await playbackStore.load()
        }
        .task { await store.loadIfNeeded() }
        .task { await playbackStore.load() }
        .task {
            await forYouStore.loadIfNeeded()
            if forYouStore.lineup.isEmpty { await featuredStore.loadIfNeeded() }
        }
        .sheet(isPresented: $isShowingRegionSheet) {
            HomeRegionSelectionSheet(
                selection: store.regionSelection,
                effectiveRegion: store.effectiveRegion,
                onSelect: selectRegion
            )
        }
        .navigationDestination(item: $fullLineupStart) { start in
            ScrollView {
                CinemaLineup(store: forYouStore, api: authenticatedImageAPI, baseURL: imageBaseURL,
                             display: .full(start: start), artwork: lineupArtwork, show: openFilm)
                    .padding(.bottom, 24)
            }
            .background(Cinema.paper)
            .navigationTitle(forYouStore.lineupTitle)
            .navigationBarTitleDisplayMode(.inline)
            .sheet(item: $lineupDetail, content: filmDetail)
        }
        .sheet(item: $selectedItem, content: filmDetail)
    }

    private func filmDetail(_ item: MediaDetailItem) -> some View {
        HomeMediaDetailView(
            item: item,
            api: detailAPI,
            detailCache: $detailCache,
            imageBaseURL: imageBaseURL,
            selectedDetent: $selectedDetailDetent
        )
        .presentationDetents([.medium, .large], selection: $selectedDetailDetent)
        .presentationDragIndicator(.visible)
        .presentationCornerRadius(28)
    }

    private func openFilm(_ film: ForYouItem) {
        if let item = film.mediaDetailItem {
            selectedDetailDetent = .medium
            if fullLineupStart != nil { lineupDetail = item } else { selectedItem = item }
        } else if let url = film.playbackLink {
            openURL(url)
        }
    }

    private var groupSelection: Binding<HomeFeedGroup> {
        Binding {
            store.selectedGroup
        } set: { group in
            guard group != store.selectedGroup else {
                return
            }
            store.select(group: group)
            Task {
                await store.loadInitial()
            }
        }
    }

    private var filterSelection: Binding<HomeFeedFilter> {
        Binding {
            store.selectedFilter
        } set: { filter in
            guard filter != store.selectedFilter else {
                return
            }
            store.select(filter: filter)
            Task {
                await store.loadInitial()
            }
        }
    }

    private var regionTitle: String {
        switch store.regionSelection {
        case .automatic:
            if let effectiveRegion = store.effectiveRegion {
                return "Auto \(effectiveRegion)"
            }
            return "Auto"
        case .region(let code):
            return HomeRegionSelection.normalizedRegionCode(code) ?? code
        }
    }

    private func selectRegion(_ selection: HomeRegionSelection) {
        store.regionSelection = selection
        if store.selectedGroup == .popular {
            Task {
                await store.loadInitial()
            }
        }
    }

}

private struct CurrentPlaybackSection: View {
    let sessions: [MobilePlaybackSession]
    let imageBaseURL: URL?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("正在播放")
                .font(Cinema.heading(23))

            VStack(spacing: 0) {
                ForEach(sessions) { session in
                    CurrentPlaybackRow(session: session, imageBaseURL: imageBaseURL)

                    if session.id != sessions.last?.id {
                        Divider()
                            .padding(.leading, 74)
                    }
                }
            }
            .background(.background, in: RoundedRectangle(cornerRadius: 8, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 8, style: .continuous)
                    .stroke(Color.secondary.opacity(0.12), lineWidth: 1)
            )
        }
    }
}

private struct CurrentPlaybackRow: View {
    let session: MobilePlaybackSession
    let imageBaseURL: URL?

    var body: some View {
        HStack(alignment: .center, spacing: 12) {
            HomeRemoteImage(
                path: session.imagePath,
                baseURL: imageBaseURL,
                contentMode: .fit
            )
            .aspectRatio(HomePosterLayout.posterAspectRatio, contentMode: .fit)
            .frame(width: 54)
            .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))

            VStack(alignment: .leading, spacing: 6) {
                HStack(spacing: 8) {
                    Text(session.title.isEmpty ? "正在播放" : session.title)
                        .font(.subheadline.weight(.semibold))
                        .lineLimit(1)

                    Spacer(minLength: 8)

                    Label(PlaybackDisplay.stateText(for: session), systemImage: PlaybackDisplay.stateIcon(for: session))
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.secondary)
                        .labelStyle(.titleAndIcon)
                        .lineLimit(1)
                }

                Text(PlaybackDisplay.detailText(for: session))
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)

                ProgressView(value: PlaybackDisplay.progressValue(for: session))
                    .tint(.accentColor)

                Text(PlaybackDisplay.timeText(for: session))
                    .font(.caption2)
                    .foregroundStyle(.tertiary)
                    .lineLimit(1)
            }
        }
        .padding(12)
        .accessibilityElement(children: .combine)
    }
}

enum PlaybackDisplay {
    static func progressValue(for session: MobilePlaybackSession) -> Double {
        min(1, max(0, session.progress / 100))
    }

    static func detailText(for session: MobilePlaybackSession) -> String {
        [
            session.user,
            session.device,
            session.client
        ]
        .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
        .filter { !$0.isEmpty }
        .joined(separator: " / ")
    }

    static func timeText(for session: MobilePlaybackSession) -> String {
        if let subtitle = session.subtitle?.trimmingCharacters(in: .whitespacesAndNewlines),
           !subtitle.isEmpty {
            return subtitle
        }

        guard session.durationSeconds > 0 else {
            return "\(Int(session.progress.rounded()))%"
        }

        return "\(format(seconds: session.positionSeconds)) / \(format(seconds: session.durationSeconds))"
    }

    static func stateText(for session: MobilePlaybackSession) -> String {
        switch session.state.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() {
        case "paused", "pause":
            return "暂停"
        case "idle", "stopped", "stop":
            return "停止"
        default:
            return "播放"
        }
    }

    static func stateIcon(for session: MobilePlaybackSession) -> String {
        switch session.state.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() {
        case "paused", "pause":
            return "pause.fill"
        case "idle", "stopped", "stop":
            return "stop.fill"
        default:
            return "play.fill"
        }
    }

    private static func format(seconds: Int) -> String {
        let safeSeconds = max(0, seconds)
        let hours = safeSeconds / 3600
        let minutes = (safeSeconds % 3600) / 60
        let remainingSeconds = safeSeconds % 60

        if hours > 0 {
            return String(format: "%d:%02d:%02d", hours, minutes, remainingSeconds)
        }
        return String(format: "%d:%02d", minutes, remainingSeconds)
    }
}

enum HomeFeaturedHeroLayout {
    static let height: CGFloat = 330
}

private struct HomeFeaturedSection: View {
    @Environment(\.accessibilityReduceMotion) private var accessibilityReduceMotion

    let movie: LibraryFeaturedMovie?
    let personalized: Bool
    let isLoading: Bool
    let isSwitching: Bool
    let canLoadNext: Bool
    let isAddingToContinue: Bool
    let isInContinueWatching: Bool
    let imageBaseURL: URL?
    let imageAPI: any AuthenticatedImageAPI
    let onShowDetails: (LibraryFeaturedMovie) -> Void
    let onOpenMediaServer: (URL) -> Void
    let onAddToContinue: () -> Void
    let onLoadNext: () -> Void

    var body: some View {
        ZStack {
            if let movie {
                HomeFeaturedHero(
                    movie: movie,
                    personalized: personalized,
                    canLoadNext: canLoadNext,
                    isAddingToContinue: isAddingToContinue,
                    isInContinueWatching: isInContinueWatching,
                    imageBaseURL: imageBaseURL,
                    imageAPI: imageAPI,
                    onShowDetails: {
                        onShowDetails(movie)
                    },
                    onOpenMediaServer: {
                        if let url = movie.mediaServerURL {
                            onOpenMediaServer(url)
                        }
                    },
                    onAddToContinue: onAddToContinue,
                    onLoadNext: onLoadNext
                )
                .id(movie.id)
                .transition(.opacity.combined(with: .scale(scale: 0.995)))
                .opacity(isSwitching ? 0.46 : 1)
                .scaleEffect(isSwitching ? 0.995 : 1)
                .allowsHitTesting(!isSwitching)
            } else {
                HomeFeaturedSkeleton()
            }
        }
        .frame(maxWidth: .infinity)
        .frame(height: HomeFeaturedHeroLayout.height)
        .animation(
            accessibilityReduceMotion ? nil : .easeInOut(duration: 0.28),
            value: movie?.id
        )
        .animation(
            accessibilityReduceMotion ? nil : .easeInOut(duration: 0.2),
            value: isSwitching
        )
        .accessibilityElement(children: .contain)
        .accessibilityLabel(movie == nil && isLoading ? "Loading library recommendation" : "Library recommendation")
    }
}

private struct HomeFeaturedHero: View {
    let movie: LibraryFeaturedMovie
    let personalized: Bool
    let canLoadNext: Bool
    let isAddingToContinue: Bool
    let isInContinueWatching: Bool
    let imageBaseURL: URL?
    let imageAPI: any AuthenticatedImageAPI
    let onShowDetails: () -> Void
    let onOpenMediaServer: () -> Void
    let onAddToContinue: () -> Void
    let onLoadNext: () -> Void

    private var ratingBadges: [HomeDetailRatingBadge] {
        HomeDetailRating.badges(for: movie.mediaDetailItem, limit: 3)
    }

    private var facts: String {
        var values: [String] = []
        if let year = movie.year?.nilIfEmpty {
            values.append(year)
        }
        values.append(contentsOf: movie.genres.prefix(2))
        if movie.runtimeMinutes > 0 {
            values.append("\(movie.runtimeMinutes) min")
        }
        return values.joined(separator: " · ")
    }

    var body: some View {
        ZStack(alignment: .bottomLeading) {
            HomeAuthenticatedRemoteImage(
                path: movie.backdropPath ?? movie.posterPath,
                baseURL: imageBaseURL,
                api: imageAPI
            )

            LinearGradient(
                colors: [
                    .black.opacity(0.22),
                    .black.opacity(0.58),
                    .black.opacity(0.94)
                ],
                startPoint: .top,
                endPoint: .bottom
            )

            LinearGradient(
                colors: [
                    .black.opacity(0.88),
                    .black.opacity(0.34),
                    .clear
                ],
                startPoint: .leading,
                endPoint: .trailing
            )

            VStack(alignment: .leading, spacing: 9) {
                Text(personalized ? "FOR YOU" : "LIBRARY PICK")
                    .font(.caption2.weight(.bold))
                    .tracking(1.4)
                    .foregroundStyle(.white.opacity(0.76))

                Text(movie.title)
                    .font(.title2.weight(.bold))
                    .foregroundStyle(.white)
                    .lineLimit(2)
                    .multilineTextAlignment(.leading)

                if let reason = movie.reason?.nilIfEmpty {
                    Text(reason)
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.white)
                        .padding(.horizontal, 9)
                        .padding(.vertical, 5)
                        .background(.blue.opacity(0.72), in: Capsule())
                        .lineLimit(1)
                }

                if !facts.isEmpty {
                    Text(facts)
                        .font(.caption)
                        .foregroundStyle(.white.opacity(0.76))
                        .lineLimit(1)
                }

                if let overview = movie.overview?.nilIfEmpty {
                    Text(overview)
                        .font(.footnote)
                        .foregroundStyle(.white.opacity(0.84))
                        .lineLimit(2)
                }

                if !ratingBadges.isEmpty {
                    HomeRatingFlowLayout(spacing: 7) {
                        ForEach(ratingBadges) { badge in
                            HomeDetailRatingBadgeView(badge: badge)
                        }
                    }
                }

                HStack(spacing: 10) {
                    Button("Details", action: onShowDetails)
                        .buttonStyle(.borderedProminent)
                        .tint(.white)
                        .foregroundStyle(.black)

                    if movie.mediaServerURL != nil {
                        HStack(spacing: 0) {
                            Button(action: onOpenMediaServer) {
                                MediaServerBrandLabel(mediaServer: movie.mediaServer)
                                    .padding(.horizontal, 12)
                                    .frame(height: 34)
                            }
                            .buttonStyle(.plain)

                            if movie.mediaServer == "emby" {
                                Rectangle()
                                    .fill(.white.opacity(0.34))
                                    .frame(width: 1, height: 20)

                                Button(action: onAddToContinue) {
                                    Group {
                                        if isAddingToContinue {
                                            ProgressView()
                                                .tint(.white)
                                        } else {
                                            Image(
                                                systemName: isInContinueWatching
                                                    ? "checkmark"
                                                    : "plus"
                                            )
                                        }
                                    }
                                    .frame(width: 38, height: 34)
                                    .contentShape(Rectangle())
                                }
                                .buttonStyle(.plain)
                                .disabled(
                                    isAddingToContinue || isInContinueWatching
                                )
                                .accessibilityLabel(
                                    isInContinueWatching
                                        ? "Already in Continue Watching"
                                        : "Add to Continue Watching"
                                )
                            }
                        }
                        .foregroundStyle(.white)
                        .background(.black.opacity(0.08))
                        .clipShape(
                            RoundedRectangle(
                                cornerRadius: 8,
                                style: .continuous
                            )
                        )
                        .overlay {
                            RoundedRectangle(
                                cornerRadius: 8,
                                style: .continuous
                            )
                            .stroke(.white.opacity(0.86), lineWidth: 1)
                        }
                    }

                    Button(action: onLoadNext) {
                        Label("Next", systemImage: "arrow.clockwise")
                    }
                    .buttonStyle(.bordered)
                    .tint(.white)
                    .disabled(!canLoadNext)
                }
                .font(.subheadline.weight(.semibold))
            }
            .padding(18)
            .frame(maxWidth: 560, alignment: .leading)
        }
        .frame(maxWidth: .infinity)
        .frame(height: HomeFeaturedHeroLayout.height)
        .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
        .overlay {
            RoundedRectangle(cornerRadius: 20, style: .continuous)
                .strokeBorder(.white.opacity(0.12), lineWidth: 1)
        }
        .shadow(color: .black.opacity(0.24), radius: 18, y: 10)
    }
}

private struct HomeFeaturedSkeleton: View {
    var body: some View {
        ZStack(alignment: .bottomLeading) {
            RoundedRectangle(cornerRadius: 20, style: .continuous)
                .fill(.white.opacity(0.08))

            LinearGradient(
                colors: [.clear, .black.opacity(0.68)],
                startPoint: .top,
                endPoint: .bottom
            )
            .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))

            VStack(alignment: .leading, spacing: 10) {
                RoundedRectangle(cornerRadius: 4)
                    .frame(width: 72, height: 10)
                RoundedRectangle(cornerRadius: 8)
                    .frame(width: 230, height: 32)
                RoundedRectangle(cornerRadius: 5)
                    .frame(width: 174, height: 20)
                RoundedRectangle(cornerRadius: 4)
                    .frame(maxWidth: 310)
                    .frame(height: 12)
                RoundedRectangle(cornerRadius: 8)
                    .frame(width: 206, height: 32)
            }
            .foregroundStyle(.white.opacity(0.16))
            .padding(18)
            .redacted(reason: .placeholder)

            ProgressView()
                .tint(.white)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .frame(maxWidth: .infinity)
        .frame(height: HomeFeaturedHeroLayout.height)
        .accessibilityHidden(true)
    }
}

private struct HomeHeader: View {
    @Binding var groupSelection: HomeFeedGroup
    @Binding var filterSelection: HomeFeedFilter

    let filters: [HomeFeedFilter]
    let regionTitle: String
    let isRegionScoped: Bool
    let onRegionTap: () -> Void
    private let labels: [HomeFeedFilter: String] = [.trakt:"Trakt", .today:"今天", .week:"本周", .streaming:"流媒体", .theaters:"院线"]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            CinemaFilter(items: [(.trending, "趋势"), (.popular, "热门"), (.recommend, "推荐")],
                         selection: $groupSelection)

            if !filters.isEmpty || isRegionScoped {
                HStack(spacing: 10) {
                    if !filters.isEmpty {
                        Picker("Filter", selection: $filterSelection) {
                            ForEach(filters) { filter in
                                Text(labels[filter] ?? filter.title).tag(filter)
                            }
                        }
                        .pickerStyle(.segmented)
                    }

                    if isRegionScoped {
                        Button(action: onRegionTap) {
                            Label(regionTitle, systemImage: "globe")
                        }
                        .buttonStyle(.bordered)
                        .accessibilityLabel("Region \(regionTitle)")
                    }
                }
            }
        }
        .padding(.horizontal)
    }
}

private struct HomePosterWall: View {
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass

    let items: [HomePosterItem]
    let ratingSource: String?
    let isRefreshing: Bool
    let imageBaseURL: URL?
    let onSelect: (HomePosterItem) -> Void
    let onLastItemAppear: () -> Void

    var body: some View {
        let columns = Self.makeColumns(items: items, count: columnCount)

        ZStack {
            HStack(alignment: .top, spacing: 12) {
                ForEach(columns.indices, id: \.self) { columnIndex in
                    LazyVStack(spacing: 12) {
                        ForEach(columns[columnIndex]) { item in
                            Button {
                                onSelect(item)
                            } label: {
                                HomePosterCard(
                                    item: item,
                                    ratingSource: ratingSource,
                                    imageBaseURL: imageBaseURL
                                )
                            }
                            .buttonStyle(.plain)
                            .onAppear {
                                if item.id == items.last?.id {
                                    onLastItemAppear()
                                }
                            }
                        }
                    }
                    .frame(maxWidth: .infinity)
                }
            }
            .opacity(isRefreshing ? 0.46 : 1)
            .allowsHitTesting(!isRefreshing)

            if isRefreshing {
                HomePosterRefreshOverlay()
            }
        }
        .animation(.easeInOut(duration: 0.18), value: isRefreshing)
    }

    private var columnCount: Int {
        horizontalSizeClass == .regular ? 3 : 2
    }

    private static func makeColumns(items: [HomePosterItem], count: Int) -> [[HomePosterItem]] {
        guard count > 1 else {
            return [items]
        }

        var columns = Array(repeating: [HomePosterItem](), count: count)

        for (index, item) in items.enumerated() {
            columns[index % count].append(item)
        }

        return columns
    }
}

extension HomeFeedGroup {
    var posterRatingSource: String {
        switch self {
        case .recommend:
            "trakt"
        case .trending, .popular:
            "tmdb"
        }
    }
}

enum HomePosterLayout {
    static let posterAspectRatio: CGFloat = 2.0 / 3.0
}

enum HomePosterLoadingPresentation {
    static func showsRefreshOverlay(isRefreshingItems: Bool, itemCount: Int) -> Bool {
        isRefreshingItems && itemCount > 0
    }

    static func showsPaginationSpinner(isLoading: Bool, isRefreshingItems: Bool, itemCount: Int) -> Bool {
        isLoading && !isRefreshingItems && itemCount > 0
    }
}

struct HomeDetailRatingBadge: Equatable, Hashable, Identifiable {
    let source: String
    let label: String
    let title: String
    let displayText: String
    let logoAssetName: String?
    let url: URL?

    var id: String { "\(source)-\(title)" }
    var isWordmark: Bool { logoAssetName == "rating-imdb" }
}

struct HomeRatingMark: View {
    let badge: HomeDetailRatingBadge
    let size: CGFloat

    var body: some View {
        if let asset = badge.logoAssetName {
            // Show just the lettering in the center of the square IMDb mark.
            let side = badge.isWordmark ? size * 2.3 : size
            Image(asset)
                .renderingMode(.template)
                .resizable().scaledToFit()
                .frame(width: side, height: side)
                .frame(width: badge.isWordmark ? size * 1.9 : size, height: size)
                .clipped()
                .accessibilityHidden(true)
        }
    }
}

enum HomeRatingLogo {
    static func assetName(for source: String) -> String? {
        switch normalizedSource(for: source) {
        case "tmdb":
            return "rating-tmdb"
        case "trakt":
            return "rating-trakt"
        case "douban":
            return "rating-douban"
        case "bangumi":
            return "rating-bangumi"
        case "mdblist":
            return "rating-mdblist"
        case "rotten_tomatoes":
            return "rating-rotten_tomatoes"
        case "rotten_popcorn":
            return "rating-rotten_popcorn"
        case "metacritic":
            return "rating-metacritic"
        case "metacritic_user":
            return "rating-metacritic_user"
        case "imdb":
            return "rating-imdb"
        case "letterboxd":
            return "rating-letterboxd"
        case "rogerebert":
            return "rating-rogerebert"
        case "myanimelist":
            return "rating-myanimelist"
        case "vote":
            return "rating-vote"
        default:
            return nil
        }
    }

    static func normalizedSource(for source: String) -> String {
        switch source.trimmingCharacters(in: .whitespacesAndNewlines).lowercased().replacingOccurrences(of: " ", with: "_") {
        case "豆瓣":
            return "douban"
        case "评分":
            return "vote"
        case "媒体库":
            return "library"
        case "tomatoes", "rt", "rottentomatoes", "烂番茄":
            return "rotten_tomatoes"
        case "popcorn", "audience", "爆米花":
            return "rotten_popcorn"
        case "metacriticuser":
            return "metacritic_user"
        case "mdb":
            return "mdblist"
        case "mal":
            return "myanimelist"
        case "roger_ebert":
            return "rogerebert"
        default:
            return source.trimmingCharacters(in: .whitespacesAndNewlines).lowercased().replacingOccurrences(of: " ", with: "_")
        }
    }

    static func displayName(for source: String, label: String = "") -> String {
        let fallback = label.trimmingCharacters(in: .whitespacesAndNewlines)
        return switch normalizedSource(for: source.nilIfEmpty ?? fallback) {
        case "tmdb": "TMDB"
        case "trakt": "Trakt"
        case "douban": "Douban"
        case "bangumi": "Bangumi"
        case "rotten_tomatoes": "RT"
        case "rotten_popcorn": "Popcorn"
        case "library": "Library"
        case "vote": normalizedSource(for: fallback) == "library" ? "Library" : "Rating"
        default: fallback.nilIfEmpty ?? source.uppercased()
        }
    }
}

enum HomePosterRating {
    static func badge(for item: HomePosterItem, source: String?) -> HomeDetailRatingBadge? {
        let requestedSource = HomeRatingLogo.normalizedSource(for: source ?? "")
        if !requestedSource.isEmpty {
            if let explicitBadge = item.ratings.compactMap({ badge(for: $0, matching: requestedSource) }).first {
                return explicitBadge
            }
            return fallbackBadge(for: item, source: requestedSource)
        }

        return HomeDetailRating.badges(for: item, limit: 1).first
    }

    private static func badge(for rating: HomeMediaRating, matching requestedSource: String) -> HomeDetailRatingBadge? {
        let ratingSource = HomeRatingLogo.normalizedSource(for: rating.source)
        guard ratingSource == requestedSource else {
            return nil
        }
        let displayText = rating.displayText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !displayText.isEmpty, displayText != "0" else {
            return nil
        }
        let label = HomeRatingLogo.displayName(for: rating.source, label: rating.label)
        let title = label.isEmpty ? displayText : "\(label) \(displayText)"
        return HomeDetailRatingBadge(
            source: rating.source,
            label: label,
            title: title,
            displayText: displayText,
            logoAssetName: HomeRatingLogo.assetName(for: rating.source),
            url: nil
        )
    }

    private static func fallbackBadge(for item: HomePosterItem, source: String) -> HomeDetailRatingBadge? {
        guard let voteText = item.voteText?.trimmingCharacters(in: .whitespacesAndNewlines),
              !voteText.isEmpty,
              voteText.wholeMatch(of: /0(?:\.0+)?%?/) == nil else {
            return nil
        }
        let label = HomeRatingLogo.displayName(for: source)
        return HomeDetailRatingBadge(
            source: source,
            label: label,
            title: "\(label) \(voteText)",
            displayText: voteText,
            logoAssetName: HomeRatingLogo.assetName(for: source),
            url: nil
        )
    }
}

enum HomeDetailRating {
    static func badges(for item: HomePosterItem, limit: Int? = nil) -> [HomeDetailRatingBadge] {
        badges(
            ratings: item.ratings,
            voteText: item.voteText,
            limit: limit,
            fallbackURL: { rating in
                fallbackURL(for: rating, item: item)
            }
        )
    }

    static func badges(for item: MediaDetailItem, limit: Int? = nil) -> [HomeDetailRatingBadge] {
        badges(
            ratings: item.ratings,
            voteText: item.voteText,
            limit: limit,
            fallbackURL: { rating in
                fallbackURL(for: rating, item: item)
            }
        )
    }

    private static func badges(
        ratings: [HomeMediaRating],
        voteText: String?,
        limit: Int?,
        fallbackURL: (HomeMediaRating) -> URL?
    ) -> [HomeDetailRatingBadge] {
        var seen = Set<String>()
        let explicitBadges = ratings.compactMap { rating -> HomeDetailRatingBadge? in
            let displayText = rating.displayText.trimmingCharacters(in: .whitespacesAndNewlines)
            let key = HomeRatingLogo.normalizedSource(for: rating.source.nilIfEmpty ?? rating.label)
            guard !displayText.isEmpty, displayText.wholeMatch(of: /0(?:\.0+)?%?/) == nil,
                seen.insert(key).inserted else { return nil }
            let label = HomeRatingLogo.displayName(for: key, label: rating.label)
            let title = label.isEmpty ? displayText : "\(label) \(displayText)"
            return HomeDetailRatingBadge(
                source: rating.source,
                label: label,
                title: title,
                displayText: displayText,
                logoAssetName: HomeRatingLogo.assetName(for: key),
                url: rating.url ?? fallbackURL(rating)
            )
        }
        if !explicitBadges.isEmpty {
            if let limit {
                return Array(explicitBadges.prefix(max(0, limit)))
            }
            return explicitBadges
        }

        guard let voteText = voteText?.trimmingCharacters(in: .whitespacesAndNewlines),
              !voteText.isEmpty,
              voteText.wholeMatch(of: /0(?:\.0+)?%?/) == nil else {
            return []
        }
        return [
            HomeDetailRatingBadge(
                source: "vote",
                label: HomeRatingLogo.displayName(for: "vote"),
                title: voteText,
                displayText: voteText,
                logoAssetName: HomeRatingLogo.assetName(for: "vote"),
                url: nil
            )
        ]
    }

    private static func fallbackURL(for rating: HomeMediaRating, item: MediaDetailItem) -> URL? {
        switch HomeRatingLogo.normalizedSource(for: rating.source) {
        case "tmdb":
            let mediaPath = item.mediaType == "TV" ? "tv" : "movie"
            return URL(string: "https://www.themoviedb.org/\(mediaPath)/\(item.tmdbID)")
        case "trakt":
            let idType = item.mediaType == "TV" ? "show" : "movie"
            return URL(string: "https://trakt.tv/search/tmdb/\(item.tmdbID)?id_type=\(idType)")
        default:
            return nil
        }
    }

    private static func fallbackURL(for rating: HomeMediaRating, item: HomePosterItem) -> URL? {
        switch HomeRatingLogo.normalizedSource(for: rating.source) {
        case "tmdb":
            let mediaPath = item.type == "TV" ? "tv" : "movie"
            return URL(string: "https://www.themoviedb.org/\(mediaPath)/\(item.tmdbID)")
        case "trakt":
            let idType = item.type == "TV" ? "show" : "movie"
            return URL(string: "https://trakt.tv/search/tmdb/\(item.tmdbID)?id_type=\(idType)")
        default:
            return nil
        }
    }
}

private struct HomePosterRefreshOverlay: View {
    var body: some View {
        VStack(spacing: 10) {
            ProgressView()
                .controlSize(.large)
                .tint(.white)

            Text("Loading")
                .font(.caption.weight(.bold))
                .foregroundStyle(.white.opacity(0.92))
        }
        .padding(.horizontal, 18)
        .padding(.vertical, 14)
        .background(.black.opacity(0.58), in: Capsule())
        .overlay(
            Capsule()
                .stroke(.white.opacity(0.14), lineWidth: 1)
        )
        .shadow(color: .black.opacity(0.24), radius: 16, y: 8)
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Loading")
    }
}

private struct HomePosterCard: View {
    let item: HomePosterItem
    let ratingSource: String?
    let imageBaseURL: URL?

    var body: some View {
        ZStack(alignment: .bottomLeading) {
            HomeRemoteImage(
                path: item.posterPath,
                baseURL: imageBaseURL,
                contentMode: .fit
            )
            .aspectRatio(HomePosterLayout.posterAspectRatio, contentMode: .fit)

            LinearGradient(
                colors: [.clear, .black.opacity(0.82)],
                startPoint: .center,
                endPoint: .bottom
            )

            if let badge = HomePosterRating.badge(for: item, source: ratingSource) {
                VStack {
                    HStack {
                        Spacer()
                        HomePosterRatingBadgeView(badge: badge)
                    }
                    Spacer()
                }
                .padding(9)
            }

            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 6) {
                    if let year = item.year, !year.isEmpty {
                        Text(year)
                    }
                }
                .font(.caption2.weight(.semibold))
                .foregroundStyle(.white.opacity(0.82))

                Text(item.title)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(.white)
                    .lineLimit(2)
                    .multilineTextAlignment(.leading)

                HStack(spacing: 5) {
                    if item.isFavorite {
                        Image(systemName: "checkmark.circle.fill")
                            .foregroundStyle(.green)
                    }
                    Text(item.type == "TV" ? "TV" : "Movie")
                        .font(.caption2.weight(.bold))
                        .foregroundStyle(.white.opacity(0.82))
                }
            }
            .padding(10)
        }
        .background(Color.secondary.opacity(0.12))
        .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        .contentShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        .shadow(color: .black.opacity(0.12), radius: 9, y: 5)
        .accessibilityElement(children: .combine)
    }
}

private struct HomePosterRatingBadgeView: View {
    let badge: HomeDetailRatingBadge

    var body: some View {
        HStack(spacing: 5) {
            HomeRatingMark(badge: badge, size: 15)

            Text(badge.logoAssetName == nil ? badge.title : badge.displayText)
                .font(.caption2.weight(.bold))
                .lineLimit(1)
                .minimumScaleFactor(0.82)
        }
        .foregroundStyle(.white)
        .padding(.horizontal, 7)
        .padding(.vertical, 5)
        .background(.black.opacity(0.62), in: Capsule())
        .overlay(
            Capsule()
                .stroke(.white.opacity(0.14), lineWidth: 1)
        )
        .shadow(color: .black.opacity(0.22), radius: 8, y: 3)
        .accessibilityLabel(badge.title)
    }
}

private struct HomeDetailRatingBadgeView: View {
    let badge: HomeDetailRatingBadge

    var body: some View {
        if let url = badge.url {
            Link(destination: url) { content }.buttonStyle(.plain)
        } else {
            content
        }
    }

    private var content: some View {
        HStack(spacing: 6) {
            HomeRatingMark(badge: badge, size: 17)
            Text(badge.logoAssetName == nil ? badge.title : badge.displayText)
                .font(.caption.weight(.bold))
        }
        .foregroundStyle(.white)
        .frame(minHeight: 36)
        .contentShape(Rectangle())
        .accessibilityLabel(badge.title)
    }
}

struct HomeRatingFlowLayout: Layout {
    let spacing: CGFloat

    init(spacing: CGFloat = 8) {
        self.spacing = spacing
    }

    func sizeThatFits(
        proposal: ProposedViewSize,
        subviews: Subviews,
        cache: inout Void
    ) -> CGSize {
        arrangement(for: subviews, maxWidth: proposal.width).size
    }

    func placeSubviews(
        in bounds: CGRect,
        proposal: ProposedViewSize,
        subviews: Subviews,
        cache: inout Void
    ) {
        let arrangement = arrangement(for: subviews, maxWidth: bounds.width)
        for item in arrangement.items {
            subviews[item.index].place(
                at: CGPoint(x: bounds.minX + item.origin.x, y: bounds.minY + item.origin.y),
                proposal: ProposedViewSize(item.size)
            )
        }
    }

    private func arrangement(for subviews: Subviews, maxWidth: CGFloat?) -> (items: [LayoutItem], size: CGSize) {
        let availableWidth = maxWidth ?? .infinity
        var items: [LayoutItem] = []
        var x: CGFloat = 0
        var y: CGFloat = 0
        var rowHeight: CGFloat = 0
        var contentWidth: CGFloat = 0

        for index in subviews.indices {
            let size = subviews[index].sizeThatFits(.unspecified)
            if x > 0, x + size.width > availableWidth {
                x = 0
                y += rowHeight + spacing
                rowHeight = 0
            }

            items.append(LayoutItem(index: index, origin: CGPoint(x: x, y: y), size: size))
            x += size.width + spacing
            rowHeight = max(rowHeight, size.height)
            contentWidth = max(contentWidth, x - spacing)
        }

        return (
            items,
            CGSize(
                width: maxWidth ?? contentWidth,
                height: y + rowHeight
            )
        )
    }

    private struct LayoutItem {
        let index: Subviews.Index
        let origin: CGPoint
        let size: CGSize
    }
}

enum HomeDetailActionLayout: Equatable {
    case horizontal
    case vertical

    static func preferred(for horizontalSizeClass: UserInterfaceSizeClass?) -> HomeDetailActionLayout {
        horizontalSizeClass == .regular ? .horizontal : .vertical
    }
}

private struct HomeRegionSelectionSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""

    let selection: HomeRegionSelection
    let effectiveRegion: String?
    let onSelect: (HomeRegionSelection) -> Void

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Button {
                        onSelect(.automatic)
                        dismiss()
                    } label: {
                        HomeRegionRow(
                            title: "Automatic",
                            subtitle: effectiveRegion.map { "System \($0)" },
                            isSelected: selection == .automatic
                        )
                    }
                    .buttonStyle(.plain)
                }

                Section("Regions") {
                    ForEach(filteredRegions) { region in
                        Button {
                            onSelect(.region(region.code))
                            dismiss()
                        } label: {
                            HomeRegionRow(
                                title: region.name,
                                subtitle: region.code,
                                isSelected: selection.storedRegionCode == region.code
                            )
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            .searchable(text: $query, prompt: "Region")
            .navigationTitle("Region")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Close") {
                        dismiss()
                    }
                }
            }
        }
    }

    private var filteredRegions: [HomeRegionOption] {
        let trimmedQuery = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedQuery.isEmpty else {
            return HomeRegionOption.all
        }

        return HomeRegionOption.all.filter { region in
            region.code.localizedCaseInsensitiveContains(trimmedQuery)
                || region.name.localizedCaseInsensitiveContains(trimmedQuery)
        }
    }
}

private struct HomeRegionRow: View {
    let title: String
    let subtitle: String?
    let isSelected: Bool

    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 3) {
                Text(title)
                    .foregroundStyle(.primary)
                if let subtitle {
                    Text(subtitle)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }

            Spacer()

            if isSelected {
                Image(systemName: "checkmark")
                    .font(.headline)
                    .foregroundStyle(.tint)
            }
        }
        .contentShape(Rectangle())
    }
}

private struct HomeEmptyState: View {
    let isLoading: Bool

    var body: some View {
        if isLoading {
            ProgressView("Loading")
        } else {
            ContentUnavailableView("No Posters", systemImage: "film.stack")
        }
    }
}

enum HomeImageURLResolver {
    static func resolvedURL(path: String?, baseURL: URL?) -> URL? {
        guard let path, !path.isEmpty else {
            return nil
        }
        if let absoluteURL = URL(string: path), absoluteURL.scheme != nil {
            if let proxiedURL = tmdbProxyURL(for: absoluteURL, baseURL: baseURL) {
                return proxiedURL
            }
            return absoluteURL
        }
        guard let baseURL else {
            return nil
        }
        if path.hasPrefix("/") {
            guard var components = URLComponents(
                url: baseURL,
                resolvingAgainstBaseURL: false
            ), let relativeComponents = URLComponents(string: path) else {
                return nil
            }
            components.percentEncodedPath = relativeComponents.percentEncodedPath
            components.percentEncodedQuery = relativeComponents.percentEncodedQuery
            return components.url
        }
        return URL(string: path, relativeTo: baseURL)?.absoluteURL
    }

    private static func tmdbProxyURL(for url: URL, baseURL: URL?) -> URL? {
        guard let baseURL,
              let host = url.host,
              ["image.tmdb.org", "media.themoviedb.org"].contains(host),
              url.path.hasPrefix("/t/p/"),
              var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false)
        else {
            return nil
        }
        components.path = "/tmdb/image"
        components.queryItems = [URLQueryItem(name: "url", value: url.absoluteString)]
        return components.url
    }
}

enum HomeRemoteImageContentMode: Equatable {
    case fill
    case fit
}

struct HomeRemoteImage: View {
    let path: String?
    let baseURL: URL?
    let contentMode: HomeRemoteImageContentMode

    init(
        path: String?,
        baseURL: URL?,
        contentMode: HomeRemoteImageContentMode = .fill
    ) {
        self.path = path
        self.baseURL = baseURL
        self.contentMode = contentMode
    }

    var body: some View {
        Group {
            if let url = resolvedURL {
                AsyncImage(url: url) { phase in
                    switch phase {
                    case .success(let image):
                        renderedImage(image)
                    case .failure:
                        placeholder
                    case .empty:
                        ProgressView()
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                    @unknown default:
                        placeholder
                    }
                }
            } else {
                placeholder
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.secondary.opacity(0.14))
    }

    @ViewBuilder
    private func renderedImage(_ image: Image) -> some View {
        switch contentMode {
        case .fill:
            image
                .resizable()
                .scaledToFill()
        case .fit:
            image
                .resizable()
                .scaledToFit()
        }
    }

    private var placeholder: some View {
        Image(systemName: "film")
            .font(.largeTitle)
            .foregroundStyle(.secondary)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var resolvedURL: URL? {
        HomeImageURLResolver.resolvedURL(path: path, baseURL: baseURL)
    }
}

struct MediaServerBrandLabel: View {
    let mediaServer: String?
    var title: String? = nil

    private var brand: (name: String, logo: String)? {
        switch mediaServer {
        case "emby": return ("Emby", "mark-emby")
        case "jellyfin": return ("Jellyfin", "jellyfin-logo")
        default: return nil
        }
    }

    var body: some View {
        Label {
            Text(title ?? brand?.name ?? "Open")
        } icon: {
            if let brand {
                Image(brand.logo)
                    .renderingMode(.template)
                    .resizable()
                    .scaledToFit()
                    .frame(width: 17, height: 17)
            } else {
                Image(systemName: "play.tv")
            }
        }
    }
}

struct HomeAuthenticatedRemoteImage: View {
    let path: String?
    let baseURL: URL?
    let api: any AuthenticatedImageAPI
    var fallbackPath: String? = nil
    var onPrimaryFailure: (() -> Void)? = nil

    @State private var image: UIImage?
    @State private var isLoading = false
    @State private var didFail = false

    var body: some View {
        GeometryReader { proxy in
            Group {
                if let image {
                    Image(uiImage: image)
                        .resizable()
                        .scaledToFill()
                } else if isLoading {
                    ProgressView()
                        .tint(.white)
                } else {
                    Image(
                        systemName:
                            didFail
                                ? "photo.badge.exclamationmark"
                                : "film"
                    )
                    .font(.largeTitle)
                    .foregroundStyle(.white.opacity(0.54))
                }
            }
            .frame(
                width: proxy.size.width,
                height: proxy.size.height
            )
            .clipped()
        }
        .background(Color.black)
        .clipped()
        .task(id: resolvedURL) {
            image = nil
            didFail = false
            guard let resolvedURL else {
                return
            }
            isLoading = true
            defer {
                isLoading = false
            }
            let fallback = HomeImageURLResolver.resolvedURL(path: fallbackPath, baseURL: baseURL)
            for url in [resolvedURL, fallback == resolvedURL ? nil : fallback].compactMap({ $0 }) {
                if Task.isCancelled { return }
                guard let data = try? await api.fetchAuthenticatedImage(from: url),
                      let loaded = UIImage(data: data) else {
                    if !Task.isCancelled, url == resolvedURL { onPrimaryFailure?() }
                    continue
                }
                guard !Task.isCancelled else { return }
                image = loaded
                return
            }
            if !Task.isCancelled { didFail = true }
        }
    }

    private var resolvedURL: URL? {
        HomeImageURLResolver.resolvedURL(path: path, baseURL: baseURL)
    }
}

private struct HomeRegionOption: Identifiable, Hashable {
    let code: String
    let name: String

    var id: String { code }

    static let all: [HomeRegionOption] = Locale.Region.isoRegions
        .map(\.identifier)
        .filter { code in
            code.count == 2 && code.allSatisfy(\.isLetter)
        }
        .map { code in
            HomeRegionOption(
                code: code,
                name: Locale.autoupdatingCurrent.localizedString(forRegionCode: code) ?? code
            )
        }
        .sorted { lhs, rhs in
            lhs.name.localizedStandardCompare(rhs.name) == .orderedAscending
        }
}

#Preview {
    NavigationStack {
        HomeView(api: PreviewHomeAPI(), imageBaseURL: URL(string: "https://nas.example.com"))
    }
}

private struct PreviewHomeAPI: HomeViewAPI {
    func fetchLibraryFeaturedMovie(offset: Int) async throws -> LibraryFeaturedMovieResponse {
        LibraryFeaturedMovieResponse(
            code: 0,
            success: true,
            message: nil,
            data: LibraryFeaturedMoviePayload(
                personalized: true,
                index: offset,
                total: 8,
                item: LibraryFeaturedMovie(
                    id: "featured-1",
                    tmdbID: "10404",
                    title: "大红灯笼高高挂",
                    year: "1991",
                    overview: "A young woman enters a powerful household where attention and privilege are fiercely contested.",
                    genres: ["剧情"],
                    runtimeMinutes: 125,
                    posterPath: nil,
                    backdropPath: nil,
                    ratings: [
                        HomeMediaRating(
                            source: "tmdb",
                            label: "TMDB",
                            value: 7.9,
                            maxValue: 10,
                            displayText: "7.9",
                            url: URL(string: "https://www.themoviedb.org/movie/10404")
                        )
                    ],
                    reason: "因为你常看剧情 · 高分未看"
                )
            )
        )
    }

    func addLibraryFeaturedMovieToContinue(
        itemID: String
    ) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(
            code: 0,
            retcode: nil,
            success: true,
            message: "Added to Continue Watching",
            msg: nil,
            retmsg: nil
        )
    }

    func fetchHomeFeed(
        group: HomeFeedGroup,
        filter: HomeFeedFilter,
        region: String?,
        language: String?,
        page: Int
    ) async throws -> HomeFeedResponse {
        HomeFeedResponse(
            code: 0,
            success: true,
            message: nil,
            data: HomeFeedPayload(
                group: group,
                filter: filter,
                region: region,
                page: page,
                hasMore: false,
                items: [
                    HomePosterItem(
                        id: "movie-1",
                        title: "The Electric State",
                        type: "MOV",
                        mediaType: "Movie",
                        year: "2025",
                        voteText: "7.2",
                        posterPath: nil,
                        overview: "A drifter searches for a missing sibling across a strange machine-haunted landscape."
                    ),
                    HomePosterItem(
                        id: "tv-1",
                        title: "The Last of Us",
                        type: "TV",
                        mediaType: "TV",
                        year: "2025",
                        voteText: "8.6",
                        posterPath: nil,
                        overview: "Survivors cross a changed world."
                    )
                ]
            )
        )
    }

    func searchKeyword(
        _ keyword: String,
        quickMode: Bool,
        tmdbID: String?,
        mediaType: String?,
        searchID: String?
    ) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func fetchHomeMediaDetail(tmdbID: String, mediaType: String) async throws -> HomeMediaDetailResponse {
        HomeMediaDetailResponse(
            code: 0,
            success: true,
            message: nil,
            msg: nil,
            data: HomeMediaDetail(
                tmdbID: tmdbID,
                title: nil,
                year: nil,
                voteText: "7.2",
                posterPath: nil,
                backdropPath: nil,
                overview: nil,
                ratings: [
                    HomeMediaRating(source: "tmdb", label: "TMDB", value: 7.2, maxValue: 10, displayText: "7.2")
                ]
            )
        )
    }

    func addSubscription(_ request: AddSubscriptionRequest) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func fetchForYou(limit: Int) async throws -> ForYouResponse {
        ForYouResponse(
            code: 0,
            success: true,
            message: nil,
            data: ForYouPayload(
                personalized: true,
                sections: [
                    ForYouSection(
                        id: "top_picks",
                        title: "馆内精选",
                        subtitle: "优先从你的媒体库中挑选",
                        items: [
                            ForYouItem(
                                key: "local:preview-1",
                                local: true,
                                itemID: "preview-1",
                                tmdbID: "10404",
                                title: "大红灯笼高高挂",
                                year: "1991",
                                overview: "在一座深宅里，目光、规矩与命运交错。",
                                imagePath: "/preview-poster",
                                rating: HomeMediaRating(
                                    source: "vote",
                                    label: "媒体库",
                                    value: 8.2,
                                    maxValue: 10,
                                    displayText: "8.2"
                                ),
                                reason: "因为你常看剧情",
                                mediaServer: "emby",
                                mediaServerURL: URL(
                                    string:
                                        "https://emby.example.com/web/index.html#!/item?id=preview-1"
                                )
                            ),
                            ForYouItem(
                                key: "local:preview-2",
                                local: true,
                                itemID: "preview-2",
                                tmdbID: "12493",
                                title: "霸王别姬",
                                year: "1993",
                                overview: "半个世纪的舞台与人生。",
                                imagePath: "/preview-poster",
                                reason: "高分未看",
                                mediaServer: "emby",
                                mediaServerURL: URL(
                                    string:
                                        "https://emby.example.com/web/index.html#!/item?id=preview-2"
                                )
                            )
                        ]
                    )
                ]
            )
        )
    }

    func hideForYouItem(
        itemKey: String,
        section: String
    ) async throws -> ForYouFeedbackResponse {
        ForYouFeedbackResponse(
            code: 0,
            success: true,
            message: nil,
            data: ForYouFeedbackPayload(undoToken: "preview-undo")
        )
    }

    func undoForYouFeedback(
        token: String
    ) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(
            code: 0,
            retcode: nil,
            success: true,
            message: nil,
            msg: nil,
            retmsg: nil
        )
    }

    func addForYouItemToContinue(
        itemID: String
    ) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(
            code: 0,
            retcode: nil,
            success: true,
            message: nil,
            msg: nil,
            retmsg: nil
        )
    }

    func fetchAuthenticatedImage(from url: URL) async throws -> Data {
        let size = CGSize(width: 720, height: 1080)
        return UIGraphicsImageRenderer(size: size).jpegData(
            withCompressionQuality: 0.9
        ) { context in
            let colors = [
                UIColor(red: 0.12, green: 0.08, blue: 0.24, alpha: 1).cgColor,
                UIColor(red: 0.58, green: 0.10, blue: 0.22, alpha: 1).cgColor,
                UIColor(red: 0.04, green: 0.03, blue: 0.08, alpha: 1).cgColor
            ]
            let gradient = CGGradient(
                colorsSpace: CGColorSpaceCreateDeviceRGB(),
                colors: colors as CFArray,
                locations: [0, 0.48, 1]
            )
            if let gradient {
                context.cgContext.drawLinearGradient(
                    gradient,
                    start: .zero,
                    end: CGPoint(x: size.width, y: size.height),
                    options: []
                )
            }

            UIColor.white.withAlphaComponent(0.13).setFill()
            context.cgContext.fillEllipse(
                in: CGRect(x: 380, y: 90, width: 250, height: 250)
            )
            context.cgContext.fillEllipse(
                in: CGRect(x: 90, y: 360, width: 360, height: 360)
            )
        }
    }

    func fetchCurrentPlayback() async throws -> MobilePlaybackResponse {
        MobilePlaybackResponse(
            code: 0,
            result: [
                MobilePlaybackSession(
                    server: "emby",
                    sessionID: "preview",
                    user: "Charm",
                    device: "Living Room",
                    client: "Emby",
                    title: "The Electric State",
                    subtitle: "18:23 / 01:42:00",
                    state: "playing",
                    progress: 18.0,
                    imagePath: nil
                )
            ]
        )
    }
}
