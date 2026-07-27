import SwiftUI
import UIKit

typealias HomeViewAPI = HomeAPI & HomeFeaturedAPI & HomeDetailAPI & PlaybackAPI

struct HomeView: View {
    @State private var store: HomeStore
    @State private var featuredStore: HomeFeaturedStore
    @State private var playbackStore: PlaybackStore
    @State private var isShowingRegionSheet = false
    @State private var selectedItem: MediaDetailItem?
    @State private var selectedDetailDetent: PresentationDetent = .medium
    @State private var detailCache = HomeMediaDetailCache()

    private let detailAPI: any HomeDetailAPI
    private let imageBaseURL: URL?
    let onAmbientPosterPathsChange: ([String]) -> Void

    init(
        api: any HomeViewAPI,
        imageBaseURL: URL? = nil,
        onAmbientPosterPathsChange: @escaping ([String]) -> Void = { _ in }
    ) {
        _store = State(initialValue: HomeStore(api: api))
        _featuredStore = State(initialValue: HomeFeaturedStore(api: api))
        _playbackStore = State(initialValue: PlaybackStore(api: api))
        self.detailAPI = api
        self.imageBaseURL = imageBaseURL
        self.onAmbientPosterPathsChange = onAmbientPosterPathsChange
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if !playbackStore.sessions.isEmpty {
                    CurrentPlaybackSection(
                        sessions: playbackStore.sessions,
                        imageBaseURL: imageBaseURL
                    )
                    .padding(.horizontal)
                }

                if featuredStore.movie != nil || featuredStore.isLoading {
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
            .padding(.top, 12)
            .padding(.bottom, 24)
        }
        .scrollContentBackground(.hidden)
        .background(.clear)
        .navigationTitle("Home")
        .toolbar {
            if store.selectedGroup == .popular {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        isShowingRegionSheet = true
                    } label: {
                        Image(systemName: "globe")
                    }
                    .accessibilityLabel("Region")
                }
            }
        }
        .refreshable {
            await store.loadInitial()
            await playbackStore.load()
            await featuredStore.reloadCurrent()
        }
        .task {
            await store.loadIfNeeded()
            reportAmbientPosterPaths()
            await playbackStore.load()
        }
        .task {
            await featuredStore.loadIfNeeded()
            reportAmbientPosterPaths()
        }
        .onChange(of: store.items) { _, _ in
            reportAmbientPosterPaths()
        }
        .onChange(of: featuredStore.movie) { _, _ in
            reportAmbientPosterPaths()
        }
        .sheet(isPresented: $isShowingRegionSheet) {
            HomeRegionSelectionSheet(
                selection: store.regionSelection,
                effectiveRegion: store.effectiveRegion,
                onSelect: selectRegion
            )
        }
        .sheet(item: $selectedItem) { item in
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

    private func reportAmbientPosterPaths() {
        var paths: [String] = []
        if let backdropPath = featuredStore.movie?.backdropPath {
            paths.append(backdropPath)
        }
        if let posterPath = featuredStore.movie?.posterPath {
            paths.append(posterPath)
        }
        paths.append(contentsOf: HomeAmbientPosterPaths.paths(from: store.items))
        onAmbientPosterPathsChange(paths)
    }
}

enum HomeAmbientPosterPaths {
    static func paths(from items: [HomePosterItem], limit: Int = 48) -> [String] {
        var seenPaths = Set<String>()
        var posterPaths: [String] = []
        var backdropPaths: [String] = []

        for item in items {
            append(item.posterPath, to: &posterPaths, seenPaths: &seenPaths)
            append(item.backdropPath, to: &backdropPaths, seenPaths: &seenPaths)
            if posterPaths.count + backdropPaths.count >= limit {
                break
            }
        }

        return Array((backdropPaths + posterPaths).prefix(limit))
    }

    private static func append(_ path: String?, to paths: inout [String], seenPaths: inout Set<String>) {
        guard let path else {
            return
        }
        let normalizedPath = path.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !normalizedPath.isEmpty, seenPaths.insert(normalizedPath).inserted else {
            return
        }
        paths.append(normalizedPath)
    }
}

private struct CurrentPlaybackSection: View {
    let sessions: [MobilePlaybackSession]
    let imageBaseURL: URL?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("正在播放")
                .font(.headline)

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
            HomeRemoteImage(
                path: movie.backdropPath ?? movie.posterPath,
                baseURL: imageBaseURL,
                contentMode: .fill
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
                                Label(
                                    "Emby",
                                    systemImage: "play.rectangle.fill"
                                )
                                .padding(.horizontal, 12)
                                .frame(height: 34)
                            }
                            .buttonStyle(.plain)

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

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Picker("Feed", selection: $groupSelection) {
                ForEach(HomeFeedGroup.allCases) { group in
                    Text(group.title).tag(group)
                }
            }
            .pickerStyle(.segmented)

            if !filters.isEmpty || isRegionScoped {
                HStack(spacing: 10) {
                    if !filters.isEmpty {
                        Picker("Filter", selection: $filterSelection) {
                            ForEach(filters) { filter in
                                Text(filter.title).tag(filter)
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
    let title: String
    let displayText: String
    let logoAssetName: String?
    let url: URL?

    var id: String { "\(source)-\(title)" }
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
        case "tomatoes", "rt", "rottentomatoes":
            return "rotten_tomatoes"
        case "popcorn", "audience":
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
        let label = rating.label.trimmingCharacters(in: .whitespacesAndNewlines)
        let title = label.isEmpty ? displayText : "\(label) \(displayText)"
        return HomeDetailRatingBadge(
            source: rating.source,
            title: title,
            displayText: displayText,
            logoAssetName: HomeRatingLogo.assetName(for: rating.source),
            url: nil
        )
    }

    private static func fallbackBadge(for item: HomePosterItem, source: String) -> HomeDetailRatingBadge? {
        guard let voteText = item.voteText?.trimmingCharacters(in: .whitespacesAndNewlines),
              !voteText.isEmpty,
              voteText != "0" else {
            return nil
        }
        let label = displayName(for: source)
        return HomeDetailRatingBadge(
            source: source,
            title: "\(label) \(voteText)",
            displayText: voteText,
            logoAssetName: HomeRatingLogo.assetName(for: source),
            url: nil
        )
    }

    private static func displayName(for source: String) -> String {
        switch HomeRatingLogo.normalizedSource(for: source) {
        case "tmdb":
            "TMDB"
        case "trakt":
            "Trakt"
        case "douban":
            "Douban"
        case "bangumi":
            "Bangumi"
        default:
            source.uppercased()
        }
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
        let explicitBadges = ratings.compactMap { rating -> HomeDetailRatingBadge? in
            let displayText = rating.displayText.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !displayText.isEmpty, displayText != "0" else {
                return nil
            }
            let label = rating.label.trimmingCharacters(in: .whitespacesAndNewlines)
            let title = label.isEmpty ? displayText : "\(label) \(displayText)"
            return HomeDetailRatingBadge(
                source: rating.source,
                title: title,
                displayText: displayText,
                logoAssetName: HomeRatingLogo.assetName(for: rating.source),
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
              voteText != "0" else {
            return []
        }
        return [
            HomeDetailRatingBadge(
                source: "vote",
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

enum HomeDetailSubtitle {
    static func text(for item: HomePosterItem) -> String {
        text(for: item.mediaDetailItem)
    }

    static func text(for item: MediaDetailItem) -> String {
        var parts: [String] = [item.mediaType == "TV" ? "TV" : "Movie"]
        if let year = item.year, !year.isEmpty {
            parts.append(year)
        }
        return parts.joined(separator: " / ")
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
            if let logoAssetName = badge.logoAssetName {
                Image(logoAssetName)
                    .renderingMode(.original)
                    .resizable()
                    .scaledToFit()
                    .frame(width: 13, height: 13)
                    .padding(2)
                    .background(.white.opacity(0.94), in: Circle())
            }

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
            Button {
                print("[HomeDetailRating] tap source=\(badge.source) title=\"\(badge.title)\" url=\(url.absoluteString)")
                UIApplication.shared.open(url, options: [:]) { success in
                    print("[HomeDetailRating] open result source=\(badge.source) success=\(success) url=\(url.absoluteString)")
                }
            } label: {
                content
            }
            .buttonStyle(.plain)
            .accessibilityLabel(badge.title)
            .accessibilityHint("Open rating website")
            .accessibilityAddTraits(.isButton)
        } else {
            content
                .onTapGesture {
                    print("[HomeDetailRating] tap ignored source=\(badge.source) title=\"\(badge.title)\" missing-url")
                }
                .accessibilityLabel(badge.title)
                .opacity(0.78)
        }
    }

    private var content: some View {
        HStack(spacing: 6) {
            if let logoAssetName = badge.logoAssetName {
                Image(logoAssetName)
                    .renderingMode(.original)
                    .resizable()
                    .scaledToFit()
                    .frame(width: 16, height: 16)
                    .padding(3)
                    .background(.white.opacity(0.92), in: Circle())
            }

            Text(badge.logoAssetName == nil ? badge.title : badge.displayText)
                .font(.caption.weight(.bold))
                .lineLimit(1)
                .minimumScaleFactor(0.82)
        }
        .foregroundStyle(.white)
        .padding(.horizontal, 9)
        .padding(.vertical, 6)
        .background(.white.opacity(0.12), in: Capsule())
        .overlay(
            Capsule()
                .stroke(.white.opacity(0.16), lineWidth: 1)
        )
        .contentShape(Capsule())
    }
}

private struct HomeRatingFlowLayout: Layout {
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

enum HomeDetailSearchSubmissionState: Equatable {
    case idle
    case submitting
    case submitted
}

enum HomeDetailSearchActionTintRole: Equatable {
    case normal
    case success
}

enum HomeDetailSearchActionPresentation {
    static let showsSuccessAlert = false

    static func showsSubmittingSpinner(isSubmitting: Bool) -> Bool {
        false
    }

    static func showsSubmittingSpinner(state: HomeDetailSearchSubmissionState) -> Bool {
        false
    }

    static func isDisabled(isSubmitting: Bool) -> Bool {
        isSubmitting
    }

    static func isDisabled(state: HomeDetailSearchSubmissionState) -> Bool {
        state == .submitting
    }

    static func title(for state: HomeDetailSearchSubmissionState) -> String {
        state == .submitted ? "已提交" : "搜索"
    }

    static func systemImageName(for state: HomeDetailSearchSubmissionState) -> String {
        state == .submitted ? "checkmark.circle.fill" : "magnifyingglass"
    }

    static func tintRole(for state: HomeDetailSearchSubmissionState) -> HomeDetailSearchActionTintRole {
        state == .submitted ? .success : .normal
    }

    static func tintColor(for state: HomeDetailSearchSubmissionState) -> Color {
        switch tintRole(for: state) {
        case .normal:
            return .blue
        case .success:
            return .green
        }
    }
}

enum HomeDetailLayout {
    static let horizontalInset: CGFloat = 16
    static let compactActionSpacing: CGFloat = 10
    static let backdropAspectRatio: CGFloat = 16.0 / 9.0
    static let posterHeroHeight: CGFloat = 260
    static let minBackdropHeroHeight: CGFloat = 180
    static let maxBackdropHeroHeight: CGFloat = 260

    static func contentWidth(for containerWidth: CGFloat) -> CGFloat {
        max(0, containerWidth - horizontalInset * 2)
    }

    static func compactActionButtonWidth(for contentWidth: CGFloat) -> CGFloat {
        max(0, (contentWidth - compactActionSpacing) / 2)
    }

    static func heroImageContentMode(hasBackdrop: Bool) -> HomeRemoteImageContentMode {
        .fit
    }

    static func heroHeight(for contentWidth: CGFloat, hasBackdrop: Bool) -> CGFloat {
        guard hasBackdrop else {
            return posterHeroHeight
        }
        guard contentWidth > 0 else {
            return 0
        }
        return min(maxBackdropHeroHeight, max(minBackdropHeroHeight, contentWidth / backdropAspectRatio))
    }
}

struct HomeDetailHeroImageSelection: Equatable {
    let path: String?
    let hasBackdrop: Bool
}

enum HomeDetailHeroMedia {
    static func selection(for item: HomePosterItem, hydratedItem: HomePosterItem?) -> HomeDetailHeroImageSelection {
        selection(for: item.mediaDetailItem, hydratedItem: hydratedItem?.mediaDetailItem)
    }

    static func selection(for item: MediaDetailItem, hydratedItem: MediaDetailItem?) -> HomeDetailHeroImageSelection {
        if let initialBackdrop = nonEmpty(item.backdropPath) {
            return HomeDetailHeroImageSelection(path: initialBackdrop, hasBackdrop: true)
        }

        if let hydratedBackdrop = nonEmpty(hydratedItem?.backdropPath) {
            return HomeDetailHeroImageSelection(path: hydratedBackdrop, hasBackdrop: true)
        }

        if let initialPoster = nonEmpty(item.posterPath) {
            return HomeDetailHeroImageSelection(path: initialPoster, hasBackdrop: false)
        }

        return HomeDetailHeroImageSelection(path: nonEmpty(hydratedItem?.posterPath), hasBackdrop: false)
    }

    static func themeImageKey(for item: HomePosterItem, hydratedItem: HomePosterItem?) -> String {
        themeImageKey(for: item.mediaDetailItem, hydratedItem: hydratedItem?.mediaDetailItem)
    }

    static func themeImageKey(for item: MediaDetailItem, hydratedItem: MediaDetailItem?) -> String {
        [
            selection(for: item, hydratedItem: hydratedItem).path,
            item.tmdbID
        ]
        .compactMap { $0 }
        .joined(separator: "|")
    }

    private static func nonEmpty(_ value: String?) -> String? {
        guard let value else {
            return nil
        }
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty ? nil : value
    }
}

enum HomeDetailTheme {
    static func seed(for item: HomePosterItem) -> Double {
        seed(for: item.mediaDetailItem)
    }

    static func seed(for item: MediaDetailItem) -> Double {
        let source = [
            item.backdropPath,
            item.posterPath,
            item.tmdbID,
            item.mediaType,
            item.title
        ]
        .compactMap { $0 }
        .joined(separator: "|")

        let hash = source.unicodeScalars.reduce(5381) { partial, scalar in
            ((partial << 5) &+ partial) &+ Int(scalar.value)
        }
        return Double(abs(hash % 360)) / 360
    }

    static func gradientColors(for item: HomePosterItem) -> [Color] {
        gradientColors(for: item.mediaDetailItem)
    }

    static func gradientColors(for item: MediaDetailItem) -> [Color] {
        let seed = seed(for: item)
        let primary = Color(hue: seed, saturation: 0.58, brightness: 0.24)
        let secondary = Color(hue: seed.rotated(by: 0.08), saturation: 0.46, brightness: 0.18)
        let accent = Color(hue: seed.rotated(by: 0.18), saturation: 0.62, brightness: 0.13)
        return [primary, secondary, accent, .black]
    }

    static func averageColor(from data: Data) -> UIColor? {
        guard let image = UIImage(data: data), let cgImage = image.cgImage else {
            return nil
        }

        var pixel = [UInt8](repeating: 0, count: 4)
        guard let context = CGContext(
            data: &pixel,
            width: 1,
            height: 1,
            bitsPerComponent: 8,
            bytesPerRow: 4,
            space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ) else {
            return nil
        }

        context.interpolationQuality = .medium
        context.draw(cgImage, in: CGRect(x: 0, y: 0, width: 1, height: 1))

        return UIColor(
            red: CGFloat(pixel[0]) / 255,
            green: CGFloat(pixel[1]) / 255,
            blue: CGFloat(pixel[2]) / 255,
            alpha: 1
        )
    }

    static func gradientColors(from data: Data) -> [Color]? {
        guard let color = averageColor(from: data) else {
            return nil
        }

        var hue: CGFloat = 0
        var saturation: CGFloat = 0
        var brightness: CGFloat = 0
        var alpha: CGFloat = 0
        guard color.getHue(&hue, saturation: &saturation, brightness: &brightness, alpha: &alpha) else {
            return nil
        }

        let adjustedSaturation = max(0.38, min(0.76, saturation))
        let adjustedBrightness = max(0.12, min(0.30, brightness * 0.42))

        return [
            Color(hue: Double(hue), saturation: Double(adjustedSaturation), brightness: Double(adjustedBrightness + 0.08)),
            Color(hue: Double(hue).rotated(by: 0.08), saturation: Double(adjustedSaturation * 0.82), brightness: Double(adjustedBrightness)),
            Color(hue: Double(hue).rotated(by: 0.16), saturation: Double(adjustedSaturation), brightness: Double(max(0.10, adjustedBrightness - 0.04))),
            .black
        ]
    }
}

private struct HomeDetailInfoChips: View {
    let runtime: String?
    let genres: [String]

    private var chips: [String] {
        ([runtime].compactMap { $0?.nilIfEmpty } + genres.compactMap(\.nilIfEmpty))
    }

    var body: some View {
        if !chips.isEmpty {
            HomeRatingFlowLayout(spacing: 8) {
                ForEach(chips, id: \.self) { chip in
                    Text(chip)
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.white.opacity(0.86))
                        .padding(.horizontal, 10)
                        .padding(.vertical, 6)
                        .background(.white.opacity(0.12), in: Capsule())
                }
            }
            .accessibilityLabel("Media information")
        }
    }
}

private struct HomeDetailFactsSection: View {
    let facts: [HomeMediaFact]

    var body: some View {
        if !facts.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text("Details")
                    .font(.headline)

                VStack(spacing: 8) {
                    ForEach(facts, id: \.title) { fact in
                        HStack(alignment: .firstTextBaseline, spacing: 12) {
                            Text(fact.title)
                                .font(.caption.weight(.semibold))
                                .foregroundStyle(.white.opacity(0.58))
                                .frame(width: 86, alignment: .leading)

                            Text(fact.value)
                                .font(.subheadline)
                                .foregroundStyle(.white.opacity(0.82))
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                }
            }
            .foregroundStyle(.white)
        }
    }
}

private struct HomeDetailCrewSection: View {
    let crews: [HomeMediaCrew]

    var body: some View {
        if !crews.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text("Creators")
                    .font(.headline)

                LazyVGrid(columns: [GridItem(.adaptive(minimum: 132), spacing: 10)], alignment: .leading, spacing: 10) {
                    ForEach(crews) { crew in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(crew.title)
                                .font(.subheadline.weight(.semibold))
                                .foregroundStyle(.white)
                                .lineLimit(2)
                            Text(crew.name)
                                .font(.caption)
                                .foregroundStyle(.white.opacity(0.62))
                                .lineLimit(2)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(10)
                        .background(.white.opacity(0.10), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }
                }
            }
            .foregroundStyle(.white)
        }
    }
}

private struct HomeDetailActorsSection: View {
    let actors: [HomeMediaActor]
    let imageBaseURL: URL?

    var body: some View {
        if !actors.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text("Cast")
                    .font(.headline)

                ScrollView(.horizontal) {
                    LazyHStack(alignment: .top, spacing: 12) {
                        ForEach(actors) { actor in
                            VStack(alignment: .leading, spacing: 7) {
                                HomeRemoteImage(
                                    path: actor.imagePath,
                                    baseURL: imageBaseURL,
                                    contentMode: .fill
                                )
                                .frame(width: 76, height: 104)
                                .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))

                                Text(actor.name)
                                    .font(.caption.weight(.semibold))
                                    .foregroundStyle(.white)
                                    .lineLimit(2)

                                if let role = actor.role {
                                    Text(role)
                                        .font(.caption2)
                                        .foregroundStyle(.white.opacity(0.58))
                                        .lineLimit(2)
                                }
                            }
                            .frame(width: 86, alignment: .topLeading)
                        }
                    }
                    .padding(.vertical, 2)
                }
                .scrollIndicators(.hidden)
            }
            .foregroundStyle(.white)
        }
    }
}

private struct HomeDetailExternalLinksSection: View {
    let tmdbURL: URL?
    let doubanURL: URL?

    var body: some View {
        let links = linkItems
        if !links.isEmpty {
            HStack(spacing: 10) {
                ForEach(links) { link in
                    Link(destination: link.url) {
                        Label(link.title, systemImage: "safari")
                            .font(.subheadline.weight(.semibold))
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .tint(.white)
                }
            }
        }
    }

    private var linkItems: [HomeDetailExternalLink] {
        [
            tmdbURL.map { HomeDetailExternalLink(id: "tmdb", title: "TMDB", url: $0) },
            doubanURL.map { HomeDetailExternalLink(id: "douban", title: "Douban", url: $0) }
        ]
        .compactMap { $0 }
    }
}

private struct HomeDetailExternalLink: Identifiable {
    let id: String
    let title: String
    let url: URL
}

struct HomeMediaDetailView: View {
    let item: MediaDetailItem
    let api: any HomeDetailAPI
    @Binding var detailCache: HomeMediaDetailCache
    let imageBaseURL: URL?
    @Binding var selectedDetent: PresentationDetent

    @State private var searchSubmissionState: HomeDetailSearchSubmissionState = .idle
    @State private var isSubscribing = false
    @State private var alertTitle = ""
    @State private var alertMessage = ""
    @State private var isShowingAlert = false
    @State private var sampledThemeColors: [Color]?
    @State private var hydratedItem: MediaDetailItem?
    @State private var hydratedDetail: HomeMediaDetail?
    @State private var isLoadingDetail = false
    @State private var didLoadDetail = false
    @State private var detailLoadErrorMessage: String?

    var body: some View {
        GeometryReader { proxy in
            let containerWidth = proxy.size.width

            ZStack(alignment: .top) {
                themedBackground
                    .ignoresSafeArea()

                ScrollView {
                    detailContent(containerWidth: containerWidth)
                        .frame(width: containerWidth, alignment: .leading)
                }
                .scrollIndicators(.hidden)
            }
        }
        .alert(alertTitle, isPresented: $isShowingAlert) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(alertMessage)
        }
        .task(id: themeImageKey) {
            await loadThemeColors()
        }
        .task(id: detailTaskKey) {
            await loadMediaDetailIfNeeded()
        }
        .onAppear {
            print("[HomeDetail] appear tmdbID=\(item.tmdbID) id=\(item.id) type=\(item.mediaType) title=\"\(item.title)\"")
            Task {
                await loadMediaDetailIfNeeded()
            }
        }
    }

    private func detailContent(containerWidth: CGFloat) -> some View {
        let item = displayItem
        let contentWidth = HomeDetailLayout.contentWidth(for: containerWidth)
        let heroSelection = HomeDetailHeroMedia.selection(for: self.item, hydratedItem: hydratedItem)

        return VStack(alignment: .leading, spacing: 18) {
            ZStack(alignment: .bottomLeading) {
                HomeRemoteImage(
                    path: heroSelection.path,
                    baseURL: imageBaseURL,
                    contentMode: HomeDetailLayout.heroImageContentMode(hasBackdrop: heroSelection.hasBackdrop)
                )
                    .frame(maxWidth: .infinity)
                    .frame(height: HomeDetailLayout.heroHeight(for: contentWidth, hasBackdrop: heroSelection.hasBackdrop))
                    .clipped()

                LinearGradient(
                    colors: [.black.opacity(0.05), .black.opacity(0.86)],
                    startPoint: .top,
                    endPoint: .bottom
                )

                VStack(alignment: .leading, spacing: 8) {
                    Text(item.title)
                        .font(.largeTitle.weight(.bold))
                        .foregroundStyle(.white)
                        .lineLimit(3)
                        .minimumScaleFactor(0.72)
                        .frame(maxWidth: .infinity, alignment: .leading)

                    Text(detailSubtitle)
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.white.opacity(0.82))
                        .lineLimit(2)
                }
                .padding()
            }
            .frame(maxWidth: .infinity)
            .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
            .padding(.horizontal, HomeDetailLayout.horizontalInset)

            ratingBadges(contentWidth: contentWidth)

            actionButtons(contentWidth: contentWidth)

            if let overview = item.overview, !overview.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Overview")
                        .font(.headline)
                    Text(overview)
                        .font(.body)
                        .foregroundStyle(.white.opacity(0.72))
                        .fixedSize(horizontal: false, vertical: true)
                }
                .foregroundStyle(.white)
                .frame(width: contentWidth, alignment: .leading)
                .padding(.horizontal, HomeDetailLayout.horizontalInset)
            }

            if selectedDetent == .large {
                richDetailSections(contentWidth: contentWidth)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.top, 16)
        .padding(.bottom, 24)
    }

    @ViewBuilder
    private func richDetailSections(contentWidth: CGFloat) -> some View {
        let detail = hydratedDetail

        HomeDetailInfoChips(
            runtime: detail?.runtime,
            genres: detail?.genres ?? []
        )
        .frame(width: contentWidth, alignment: .leading)
        .padding(.horizontal, HomeDetailLayout.horizontalInset)

        HomeDetailFactsSection(facts: detail?.facts ?? [])
            .frame(width: contentWidth, alignment: .leading)
            .padding(.horizontal, HomeDetailLayout.horizontalInset)

        HomeDetailCrewSection(crews: detail?.crews ?? [])
            .frame(width: contentWidth, alignment: .leading)
            .padding(.horizontal, HomeDetailLayout.horizontalInset)

        HomeDetailActorsSection(
            actors: detail?.actors ?? [],
            imageBaseURL: imageBaseURL
        )
        .frame(width: contentWidth, alignment: .leading)
        .padding(.horizontal, HomeDetailLayout.horizontalInset)

        HomeDetailExternalLinksSection(
            tmdbURL: detail?.link,
            doubanURL: detail?.doubanLink
        )
        .frame(width: contentWidth, alignment: .leading)
        .padding(.horizontal, HomeDetailLayout.horizontalInset)
    }

    private func actionButtons(contentWidth: CGFloat) -> some View {
        let buttonWidth = HomeDetailLayout.compactActionButtonWidth(for: contentWidth)

        return HStack(spacing: HomeDetailLayout.compactActionSpacing) {
            searchButton
                .frame(width: buttonWidth)
            subscriptionButton
                .frame(width: buttonWidth)
        }
        .frame(width: contentWidth)
        .controlSize(.regular)
        .padding(.horizontal, HomeDetailLayout.horizontalInset)
    }

    @ViewBuilder
    private func ratingBadges(contentWidth: CGFloat) -> some View {
        if isLoadingDetail, hydratedItem == nil {
            ProgressView()
                .tint(.white)
                .frame(width: contentWidth, alignment: .leading)
                .padding(.horizontal, HomeDetailLayout.horizontalInset)
        } else if let detailLoadErrorMessage, !didLoadDetail {
            Text(detailLoadErrorMessage)
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.white.opacity(0.68))
                .frame(width: contentWidth, alignment: .leading)
                .padding(.horizontal, HomeDetailLayout.horizontalInset)
        } else if didLoadDetail, detailRatingBadges.isEmpty {
            Text("No ratings available")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.white.opacity(0.68))
                .frame(width: contentWidth, alignment: .leading)
                .padding(.horizontal, HomeDetailLayout.horizontalInset)
        } else if !detailRatingBadges.isEmpty {
            HomeRatingFlowLayout(spacing: 8) {
                ForEach(detailRatingBadges) { badge in
                    HomeDetailRatingBadgeView(badge: badge)
                }
            }
            .frame(width: contentWidth, alignment: .leading)
            .padding(.horizontal, HomeDetailLayout.horizontalInset)
            .accessibilityLabel("Ratings")
        }
    }

    private var themedBackground: some View {
        LinearGradient(
            colors: sampledThemeColors ?? HomeDetailTheme.gradientColors(for: displayItem),
            startPoint: .topLeading,
            endPoint: .bottomTrailing
        )
        .overlay(.black.opacity(0.28))
    }

    private var displayItem: MediaDetailItem {
        hydratedItem ?? item
    }

    private var detailRatingBadges: [HomeDetailRatingBadge] {
        guard let hydratedItem else {
            return []
        }
        return HomeDetailRating.badges(for: hydratedItem)
    }

    private var themeImageKey: String {
        HomeDetailHeroMedia.themeImageKey(for: item, hydratedItem: hydratedItem)
    }

    private var detailTaskKey: String {
        [item.tmdbID, item.mediaType, item.id].joined(separator: "|")
    }

    private func loadThemeColors() async {
        let heroSelection = HomeDetailHeroMedia.selection(for: item, hydratedItem: hydratedItem)
        guard let url = HomeImageURLResolver.resolvedURL(
            path: heroSelection.path,
            baseURL: imageBaseURL
        ) else {
            return
        }

        do {
            let (data, _) = try await URLSession.shared.data(from: url)
            guard let colors = HomeDetailTheme.gradientColors(from: data) else {
                return
            }
            await MainActor.run {
                sampledThemeColors = colors
            }
        } catch {
            return
        }
    }

    @MainActor
    private func loadMediaDetailIfNeeded() async {
        guard !isLoadingDetail, !didLoadDetail, hydratedItem == nil else {
            return
        }

        let cacheKey = HomeMediaDetailCacheKey(item: item)
        if let cachedDetail = detailCache.detail(for: cacheKey) {
            let ratingSummary = cachedDetail.ratings
                .map { "\($0.source):\($0.url?.absoluteString ?? "nil")" }
                .joined(separator: ",")
            print("[HomeDetail] detail cache hit tmdbID=\(item.tmdbID) type=\(item.mediaType) ratings=[\(ratingSummary)]")
            hydratedDetail = cachedDetail
            hydratedItem = item.merged(with: cachedDetail)
            didLoadDetail = true
            detailLoadErrorMessage = nil
            return
        }

        isLoadingDetail = true
        detailLoadErrorMessage = nil
        defer { isLoadingDetail = false }

        do {
            print("[HomeDetail] detail load start tmdbID=\(item.tmdbID) type=\(item.mediaType)")
            let response = try await api.fetchHomeMediaDetail(
                tmdbID: item.tmdbID,
                mediaType: item.mediaType
            )
            guard response.code == 0, let detail = response.data else {
                print("[HomeDetail] detail response missing data code=\(response.code) message=\(response.message ?? response.msg ?? "nil") tmdbID=\(item.tmdbID)")
                detailLoadErrorMessage = "Ratings unavailable"
                return
            }
            let ratingSummary = detail.ratings
                .map { "\($0.source):\($0.url?.absoluteString ?? "nil")" }
                .joined(separator: ",")
            print("[HomeDetail] detail loaded tmdbID=\(item.tmdbID) type=\(item.mediaType) ratings=[\(ratingSummary)]")
            detailCache.store(detail, for: cacheKey)
            hydratedDetail = detail
            hydratedItem = item.merged(with: detail)
            didLoadDetail = true
            detailLoadErrorMessage = nil
        } catch {
            print("[HomeDetail] detail load failed tmdbID=\(item.tmdbID) type=\(item.mediaType) error=\(error.localizedDescription)")
            detailLoadErrorMessage = "Ratings unavailable"
            return
        }
    }

    @ViewBuilder
    private var searchButtonLabel: some View {
        if HomeDetailSearchActionPresentation.showsSubmittingSpinner(state: searchSubmissionState) {
            ProgressView()
                .frame(maxWidth: .infinity)
        } else {
            Label(
                HomeDetailSearchActionPresentation.title(for: searchSubmissionState),
                systemImage: HomeDetailSearchActionPresentation.systemImageName(for: searchSubmissionState)
            )
                .lineLimit(1)
                .minimumScaleFactor(0.82)
                .frame(maxWidth: .infinity)
        }
    }

    @ViewBuilder
    private var subscriptionButtonLabel: some View {
        if isSubscribing {
            ProgressView()
                .frame(maxWidth: .infinity)
        } else {
            Label(subscriptionButtonTitle, systemImage: "bookmark")
                .lineLimit(1)
                .minimumScaleFactor(0.82)
                .frame(maxWidth: .infinity)
        }
    }

    private var searchButton: some View {
        Button {
            guard searchSubmissionState != .submitted else {
                return
            }
            Task {
                await searchResources()
            }
        } label: {
            searchButtonLabel
        }
        .buttonStyle(.borderedProminent)
        .tint(HomeDetailSearchActionPresentation.tintColor(for: searchSubmissionState))
        .frame(maxWidth: .infinity)
        .disabled(HomeDetailSearchActionPresentation.isDisabled(state: searchSubmissionState))
    }

    private var subscriptionButton: some View {
        Button {
            Task {
                await addSubscription()
            }
        } label: {
            subscriptionButtonLabel
        }
        .buttonStyle(.bordered)
        .frame(maxWidth: .infinity)
        .disabled(isSubscribing || displayItem.rssID != nil)
    }

    private var detailSubtitle: String {
        HomeDetailSubtitle.text(for: displayItem)
    }

    private var subscriptionButtonTitle: String {
        displayItem.rssID == nil ? "订阅" : "已订阅"
    }

    private func searchResources() async {
        guard searchSubmissionState != .submitting, searchSubmissionState != .submitted else {
            return
        }

        searchSubmissionState = .submitting

        do {
            let response = try await api.searchKeyword(
                displayItem.title,
                quickMode: false,
                tmdbID: displayItem.tmdbID,
                mediaType: displayItem.mediaType,
                searchID: nil
            )
            if response.isSuccess {
                searchSubmissionState = .submitted
            } else {
                searchSubmissionState = .idle
                showAlert(
                    title: "Request Failed",
                    message: response.message ?? response.msg ?? response.retmsg ?? "The server did not accept the request."
                )
            }
        } catch {
            searchSubmissionState = .idle
            showAlert(title: "Search Failed", message: error.localizedDescription)
        }
    }

    private func addSubscription() async {
        guard let mediaType = AddSubscriptionRequest.MediaType(homeType: displayItem.mediaType) else {
            showAlert(title: "Subscription Failed", message: "Unsupported media type.")
            return
        }

        isSubscribing = true
        defer { isSubscribing = false }

        do {
            let response = try await api.addSubscription(
                AddSubscriptionRequest(
                    name: displayItem.title,
                    mediaType: mediaType,
                    year: displayItem.year,
                    keyword: nil,
                    season: mediaType == .tv ? 1 : nil,
                    mediaID: displayItem.tmdbID
                )
            )
            showCommandResult(response, successMessage: "Subscription added.")
        } catch {
            showAlert(title: "Subscription Failed", message: error.localizedDescription)
        }
    }

    private func showCommandResult(_ response: NastoolCommandResponse, successMessage: String) {
        if response.isSuccess {
            showAlert(title: "Done", message: successMessage)
        } else {
            showAlert(
                title: "Request Failed",
                message: response.message ?? response.msg ?? response.retmsg ?? "The server did not accept the request."
            )
        }
    }

    private func showAlert(title: String, message: String) {
        alertTitle = title
        alertMessage = message
        isShowingAlert = true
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
            guard var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false) else {
                return nil
            }
            components.path = path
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

private extension AddSubscriptionRequest.MediaType {
    init?(homeType: String) {
        switch homeType.uppercased() {
        case "MOV", "MOVIE":
            self = .movie
        case "TV", "SHOW":
            self = .tv
        default:
            return nil
        }
    }
}

private extension Double {
    func rotated(by offset: Double) -> Double {
        let value = self + offset
        return value - floor(value)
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
