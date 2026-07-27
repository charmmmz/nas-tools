import Foundation
import Observation

protocol HomeAPI: Sendable {
    func fetchHomeFeed(
        group: HomeFeedGroup,
        filter: HomeFeedFilter,
        region: String?,
        language: String?,
        page: Int
    ) async throws -> HomeFeedResponse
}

extension NastoolAPIClient: HomeAPI {}

protocol HomeFeaturedAPI: Sendable {
    func fetchLibraryFeaturedMovie(offset: Int) async throws -> LibraryFeaturedMovieResponse
    func addLibraryFeaturedMovieToContinue(
        itemID: String
    ) async throws -> NastoolCommandResponse
}

extension NastoolAPIClient: HomeFeaturedAPI {}

protocol HomeDetailAPI: Sendable {
    func fetchHomeMediaDetail(tmdbID: String, mediaType: String) async throws -> HomeMediaDetailResponse
    func searchKeyword(
        _ keyword: String,
        quickMode: Bool,
        tmdbID: String?,
        mediaType: String?,
        searchID: String?
    ) async throws -> NastoolCommandResponse
    func addSubscription(_ request: AddSubscriptionRequest) async throws -> NastoolCommandResponse
}

extension NastoolAPIClient: HomeDetailAPI {}

struct MediaDetailItem: Identifiable, Equatable, Hashable {
    let tmdbID: String
    let mediaType: String
    let title: String
    let year: String?
    let posterPath: String?
    let backdropPath: String?
    let overview: String?
    let voteText: String?
    let ratings: [HomeMediaRating]
    let isFavorite: Bool
    let rssID: String?

    var id: String {
        "\(mediaType.uppercased())-\(tmdbID)"
    }

    func merged(with detail: HomeMediaDetail) -> MediaDetailItem {
        MediaDetailItem(
            tmdbID: detail.tmdbID.nilIfEmpty ?? tmdbID,
            mediaType: mediaType,
            title: detail.title?.nilIfEmpty ?? title,
            year: detail.year?.nilIfEmpty ?? year,
            posterPath: detail.posterPath?.nilIfEmpty ?? posterPath,
            backdropPath: detail.backdropPath?.nilIfEmpty ?? backdropPath,
            overview: detail.overview?.nilIfEmpty ?? overview,
            voteText: detail.voteText?.nilIfEmpty ?? voteText,
            ratings: detail.ratings.isEmpty ? ratings : detail.ratings,
            isFavorite: detail.isFavorite ?? isFavorite,
            rssID: detail.rssID ?? rssID
        )
    }
}

extension HomePosterItem {
    var mediaDetailItem: MediaDetailItem {
        MediaDetailItem(
            tmdbID: tmdbID,
            mediaType: type,
            title: title,
            year: year,
            posterPath: posterPath,
            backdropPath: backdropPath,
            overview: overview,
            voteText: voteText,
            ratings: ratings,
            isFavorite: isFavorite,
            rssID: rssID
        )
    }
}

extension LibraryFeaturedMovie {
    var mediaDetailItem: MediaDetailItem {
        MediaDetailItem(
            tmdbID: tmdbID,
            mediaType: "MOV",
            title: title,
            year: year,
            posterPath: posterPath,
            backdropPath: backdropPath,
            overview: overview,
            voteText: ratings.first {
                $0.source.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() == "tmdb"
            }?.displayText,
            ratings: ratings,
            isFavorite: true,
            rssID: nil
        )
    }
}

struct HomeMediaDetailCacheKey: Hashable {
    let tmdbID: String
    let mediaType: String

    init(tmdbID: String, mediaType: String) {
        self.tmdbID = tmdbID.trimmingCharacters(in: .whitespacesAndNewlines)
        self.mediaType = mediaType.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
    }

    init(item: MediaDetailItem) {
        self.init(tmdbID: item.tmdbID, mediaType: item.mediaType)
    }

    init(item: HomePosterItem) {
        self.init(tmdbID: item.tmdbID, mediaType: item.type)
    }
}

struct HomeMediaDetailCache {
    private var storage: [HomeMediaDetailCacheKey: HomeMediaDetail] = [:]

    func detail(for key: HomeMediaDetailCacheKey) -> HomeMediaDetail? {
        storage[key]
    }

    @discardableResult
    mutating func store(_ detail: HomeMediaDetail, for key: HomeMediaDetailCacheKey) -> Bool {
        guard detail.isCacheableHomeDetail else {
            return false
        }
        storage[key] = detail
        return true
    }
}

private extension HomeMediaDetail {
    var isCacheableHomeDetail: Bool {
        !tmdbID.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ||
            Self.hasText(title) ||
            Self.hasText(year) ||
            Self.hasText(voteText) ||
            Self.hasText(posterPath) ||
            Self.hasText(backdropPath) ||
            Self.hasText(overview) ||
            isFavorite != nil ||
            rssID != nil ||
            !ratings.isEmpty
    }

    static func hasText(_ value: String?) -> Bool {
        guard let value else {
            return false
        }
        return !value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }
}

protocol HomeFeaturedPositionStorage {
    func loadOffset() -> Int
    func saveOffset(_ offset: Int)
}

struct UserDefaultsHomeFeaturedPositionStorage: HomeFeaturedPositionStorage {
    private let defaults: UserDefaults
    private let key: String

    init(defaults: UserDefaults = .standard, key: String = "home.library-featured.offset") {
        self.defaults = defaults
        self.key = key
    }

    func loadOffset() -> Int {
        max(0, defaults.integer(forKey: key))
    }

    func saveOffset(_ offset: Int) {
        defaults.set(max(0, offset), forKey: key)
    }
}

@MainActor
@Observable
final class HomeFeaturedStore {
    private let api: HomeFeaturedAPI
    private let positionStorage: HomeFeaturedPositionStorage
    private var didAttemptInitialLoad = false
    private var continueWatchingItemIDs = Set<String>()

    private(set) var movie: LibraryFeaturedMovie?
    private(set) var index = 0
    private(set) var total = 0
    private(set) var personalized = false
    private(set) var isLoading = true
    private(set) var isSwitching = false
    private(set) var isAddingToContinue = false
    private(set) var errorMessage: String?

    init(
        api: HomeFeaturedAPI,
        positionStorage: HomeFeaturedPositionStorage = UserDefaultsHomeFeaturedPositionStorage()
    ) {
        self.api = api
        self.positionStorage = positionStorage
    }

    var canLoadNext: Bool {
        total > 1 && !isLoading
    }

    var isCurrentInContinueWatching: Bool {
        guard let movie else {
            return false
        }
        return movie.playbackPositionTicks > 0
            || continueWatchingItemIDs.contains(movie.id)
    }

    func loadIfNeeded() async {
        guard !didAttemptInitialLoad else {
            return
        }
        didAttemptInitialLoad = true
        await load(offset: positionStorage.loadOffset())
    }

    func reloadCurrent() async {
        didAttemptInitialLoad = true
        await load(offset: index)
    }

    func loadNext() async {
        guard canLoadNext else {
            return
        }
        await load(offset: index + 1)
    }

    func addCurrentToContinueWatching() async {
        guard let movie,
              !isAddingToContinue,
              !isCurrentInContinueWatching else {
            return
        }
        isAddingToContinue = true
        defer {
            isAddingToContinue = false
        }
        do {
            let response = try await api.addLibraryFeaturedMovieToContinue(
                itemID: movie.id
            )
            guard response.isSuccess else {
                errorMessage = response.message
                    ?? response.msg
                    ?? response.retmsg
                    ?? "Failed to add to Continue Watching."
                return
            }
            continueWatchingItemIDs.insert(movie.id)
            errorMessage = nil
        } catch {
            if error is CancellationError {
                return
            }
            errorMessage = error.localizedDescription
        }
    }

    private func load(offset: Int) async {
        guard !isLoading || movie == nil else {
            return
        }

        isLoading = true
        isSwitching = movie != nil
        defer {
            isLoading = false
            isSwitching = false
        }

        do {
            let response = try await api.fetchLibraryFeaturedMovie(offset: max(0, offset))
            guard response.code == 0 else {
                errorMessage = response.message ?? "Library recommendation failed."
                return
            }

            personalized = response.data.personalized
            index = max(0, response.data.index)
            total = max(0, response.data.total)
            movie = response.data.item
            positionStorage.saveOffset(index)
            errorMessage = nil
        } catch {
            if error is CancellationError {
                return
            }
            if let urlError = error as? URLError, urlError.code == .cancelled {
                return
            }
            errorMessage = error.localizedDescription
        }
    }
}

enum HomeRegionSelection: Equatable, Hashable {
    case automatic
    case region(String)

    var storedRegionCode: String? {
        switch self {
        case .automatic:
            nil
        case .region(let code):
            Self.normalizedRegionCode(code)
        }
    }

    static func normalizedRegionCode(_ code: String?) -> String? {
        guard let code else {
            return nil
        }

        let normalized = code
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .uppercased()

        guard normalized.count == 2, normalized.allSatisfy(\.isLetter) else {
            return nil
        }
        return normalized
    }
}

protocol HomeRegionStorage {
    func loadRegionCode() -> String?
    func saveRegionCode(_ regionCode: String?)
}

struct UserDefaultsHomeRegionStorage: HomeRegionStorage {
    private let defaults: UserDefaults
    private let key: String

    init(defaults: UserDefaults = .standard, key: String = "home.region.override") {
        self.defaults = defaults
        self.key = key
    }

    func loadRegionCode() -> String? {
        HomeRegionSelection.normalizedRegionCode(defaults.string(forKey: key))
    }

    func saveRegionCode(_ regionCode: String?) {
        if let regionCode = HomeRegionSelection.normalizedRegionCode(regionCode) {
            defaults.set(regionCode, forKey: key)
        } else {
            defaults.removeObject(forKey: key)
        }
    }
}

@MainActor
@Observable
final class HomeStore {
    private let api: HomeAPI
    private let localeRegionProvider: () -> String?
    private let localeLanguageProvider: () -> String?
    private let regionStorage: HomeRegionStorage
    private var loadGeneration = 0
    private var loadedFeedKey: HomeFeedRequestKey?

    var selectedGroup: HomeFeedGroup = .trending
    var selectedFilter: HomeFeedFilter = .today
    var regionSelection: HomeRegionSelection {
        didSet {
            regionStorage.saveRegionCode(regionSelection.storedRegionCode)
        }
    }

    private(set) var items: [HomePosterItem] = []
    private(set) var page = 0
    private(set) var hasMore = false
    private(set) var isLoading = false
    private(set) var isRefreshingItems = false
    var errorMessage: String?

    init(
        api: HomeAPI,
        localeRegionProvider: @escaping () -> String? = {
            Locale.autoupdatingCurrent.region?.identifier
        },
        localeLanguageProvider: @escaping () -> String? = {
            HomeStore.systemLanguageCode()
        },
        regionStorage: HomeRegionStorage = UserDefaultsHomeRegionStorage()
    ) {
        self.api = api
        self.localeRegionProvider = localeRegionProvider
        self.localeLanguageProvider = localeLanguageProvider
        self.regionStorage = regionStorage

        if let storedRegionCode = regionStorage.loadRegionCode() {
            regionSelection = .region(storedRegionCode)
        } else {
            regionSelection = .automatic
        }
    }

    var filters: [HomeFeedFilter] {
        switch selectedGroup {
        case .recommend:
            []
        case .trending:
            [.today, .week]
        case .popular:
            [.streaming, .theaters]
        }
    }

    var effectiveRegion: String? {
        switch regionSelection {
        case .automatic:
            HomeRegionSelection.normalizedRegionCode(localeRegionProvider())
        case .region(let code):
            HomeRegionSelection.normalizedRegionCode(code)
        }
    }

    var requestLanguage: String? {
        Self.normalizedLanguageCode(localeLanguageProvider())
    }

    var requestRegion: String? {
        switch selectedGroup {
        case .recommend, .trending:
            nil
        case .popular:
            effectiveRegion
        }
    }

    func select(group: HomeFeedGroup) {
        selectedGroup = group
        selectedFilter = defaultFilter(for: group)
    }

    func select(filter: HomeFeedFilter) {
        guard filters.contains(filter) else {
            return
        }
        selectedFilter = filter
    }

    func loadInitial() async {
        loadGeneration += 1
        await load(page: 1, replacingExistingItems: true, generation: loadGeneration)
    }

    func loadIfNeeded() async {
        let feedKey = currentFeedKey
        guard loadedFeedKey != feedKey || page == 0 else {
            return
        }
        await loadInitial()
    }

    func loadMore() async {
        guard hasMore, !isLoading else {
            return
        }
        await load(page: page + 1, replacingExistingItems: false, generation: loadGeneration)
    }

    private func load(page: Int, replacingExistingItems: Bool, generation: Int) async {
        isLoading = true
        if replacingExistingItems {
            isRefreshingItems = true
        }
        defer {
            if generation == loadGeneration {
                isLoading = false
                if replacingExistingItems {
                    isRefreshingItems = false
                }
            }
        }

        do {
            let requestStartedAt = Date()
            print("[HomeStore] feed load start group=\(selectedGroup.rawValue) filter=\(selectedFilter.rawValue) page=\(page) region=\(requestRegion ?? "nil") language=\(requestLanguage ?? "nil")")
            let response = try await api.fetchHomeFeed(
                group: selectedGroup,
                filter: selectedFilter,
                region: requestRegion,
                language: requestLanguage,
                page: page
            )
            print("[HomeStore] feed load response group=\(selectedGroup.rawValue) filter=\(selectedFilter.rawValue) page=\(page) code=\(response.code) items=\(response.data.items.count) cost=\(String(format: "%.2f", Date().timeIntervalSince(requestStartedAt)))s")

            guard generation == loadGeneration else {
                return
            }

            guard response.code == 0 else {
                errorMessage = response.message ?? "Home feed failed."
                return
            }

            self.page = response.data.page
            hasMore = response.data.hasMore
            if replacingExistingItems {
                items = response.data.items
                loadedFeedKey = currentFeedKey
            } else {
                items.append(contentsOf: response.data.items)
            }
            errorMessage = nil
        } catch {
            if Self.isCancellation(error) {
                return
            }
            print("[HomeStore] feed load failed group=\(selectedGroup.rawValue) filter=\(selectedFilter.rawValue) page=\(page) error=\(error.localizedDescription)")
            errorMessage = error.localizedDescription
        }
    }

    private static func isCancellation(_ error: Error) -> Bool {
        if error is CancellationError {
            return true
        }

        if let urlError = error as? URLError {
            return urlError.code == .cancelled
        }

        return false
    }

    private func defaultFilter(for group: HomeFeedGroup) -> HomeFeedFilter {
        switch group {
        case .recommend:
            .trakt
        case .trending:
            .today
        case .popular:
            .streaming
        }
    }

    private var currentFeedKey: HomeFeedRequestKey {
        HomeFeedRequestKey(
            group: selectedGroup,
            filter: selectedFilter,
            region: requestRegion,
            language: requestLanguage
        )
    }

    static func systemLanguageCode() -> String? {
        normalizedLanguageCode(Locale.preferredLanguages.first ?? Locale.autoupdatingCurrent.identifier)
    }

    static func normalizedLanguageCode(_ code: String?) -> String? {
        guard let code else {
            return nil
        }

        let parts = code
            .replacingOccurrences(of: "_", with: "-")
            .split(separator: "-")
            .map(String.init)

        guard let language = parts.first?.lowercased(),
              language.count >= 2,
              language.count <= 3,
              language.allSatisfy(\.isLetter) else {
            return nil
        }

        let script = parts.dropFirst().first { part in
            part.count == 4 && part.allSatisfy(\.isLetter)
        }?.lowercased()
        let region = parts.dropFirst().first { part in
            part.count == 2 && part.allSatisfy(\.isLetter)
        }?.uppercased()

        if language == "zh" {
            if let region {
                return "zh-\(region)"
            }
            if script == "hant" {
                return "zh-TW"
            }
            return "zh-CN"
        }

        if let region {
            return "\(language)-\(region)"
        }
        return language
    }
}

private struct HomeFeedRequestKey: Equatable {
    let group: HomeFeedGroup
    let filter: HomeFeedFilter
    let region: String?
    let language: String?
}
