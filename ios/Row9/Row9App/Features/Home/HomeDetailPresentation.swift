import SwiftUI
import UIKit

enum HomeDetailSearchSubmissionState: Equatable {
    case idle
    case submitting
    case submitted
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
        switch state {
        case .idle: "查找资源"
        case .submitting: "提交中…"
        case .submitted: "已提交"
        }
    }

    static func systemImageName(for state: HomeDetailSearchSubmissionState) -> String {
        state == .submitted ? "checkmark.circle.fill" : "magnifyingglass"
    }
}

struct FilmDetailScores {
    let primary: [HomeDetailRatingBadge]
    let facts: [HomeDetailRatingBadge]

    init(film: CompanionFilm, home: MediaDetailItem?, vote: Double?, douban: HomeMediaRating?, external: [HomeMediaRating]) {
        guard let id = film.catalogID else {
            self.init(badges: home.map { HomeDetailRating.badges(for: $0) } ?? [])
            return
        }
        var ratings = [douban, film.rating].compactMap { $0 } + (home?.ratings ?? []) + external
        if let vote, vote > 0 && vote <= 10 {
            let source = id.hasPrefix("DB:") ? "douban" : "tmdb"
            ratings.insert(HomeMediaRating(source: source, label: HomeRatingLogo.displayName(for: source),
                                           displayText: String(format: "%.1f", vote)), at: 0)
        }
        let item = MediaDetailItem(
            tmdbID: id, mediaType: film.type, title: film.title, year: film.released,
            posterPath: nil, backdropPath: nil, overview: nil, voteText: home?.voteText,
            ratings: ratings, isFavorite: false, rssID: nil)
        self.init(badges: HomeDetailRating.badges(for: item))
    }

    init(badges: [HomeDetailRatingBadge]) {
        // Apply this order only to detail cards. Posters keep the feed's score.
        let order = ["douban", "imdb", "rotten_tomatoes", "tmdb", "rotten_popcorn",
                     "metacritic", "letterboxd", "rogerebert"]
        func rank(_ badge: HomeDetailRatingBadge) -> Int {
            let key = HomeRatingLogo.normalizedSource(for: badge.source.nilIfEmpty ?? badge.label)
            return order.firstIndex(of: key) ?? order.count
        }
        let sorted = badges.sorted { rank($0) < rank($1) }
        primary = Array(sorted.prefix(8))
        facts = Array(sorted.dropFirst(primary.count))
    }
}

struct FilmScoreFacts: View {
    let badges: [HomeDetailRatingBadge]

    var body: some View {
        ForEach(badges) { badge in
            HStack(alignment: .firstTextBaseline, spacing: 14) {
                Text(badge.label)
                    .foregroundStyle(Cinema.quiet)
                if let url = badge.url {
                    Link(badge.displayText, destination: url).tint(Cinema.accent)
                } else {
                    Text(badge.displayText)
                }
            }
        }
    }
}

enum HomeDetailLayout {
    static let horizontalInset: CGFloat = 20
    static let backdropAspectRatio: CGFloat = 16.0 / 9.0
    static let posterHeroHeight: CGFloat = 260
    static let minBackdropHeroHeight: CGFloat = 180
    static let maxBackdropHeroHeight: CGFloat = 470

    static func inset(for width: CGFloat) -> CGFloat { width > 550 ? 32 : horizontalInset }

    static func contentWidth(for containerWidth: CGFloat) -> CGFloat {
        max(0, containerWidth - inset(for: containerWidth) * 2)
    }

    static func ratingColumns(count: Int, width: CGFloat, minimum: CGFloat) -> Int {
        let capacity = max(1, Int(width / max(1, minimum)))
        // Two balanced rows are easier to scan than three columns and an orphan.
        let columns = capacity >= 4 ? 4 : capacity == 3 && count > 3 ? 2 : capacity
        return max(1, min(count, columns))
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

struct HomeDetailHeroImageSelection: Hashable {
    let path: String?
    let hasBackdrop: Bool
}

enum HomeDetailHeroMedia {
    static func selection(for item: HomePosterItem, hydratedItem: HomePosterItem?) -> HomeDetailHeroImageSelection {
        selection(for: item.mediaDetailItem, hydratedItem: hydratedItem?.mediaDetailItem)
    }

    static func selection(for item: MediaDetailItem, hydratedItem: MediaDetailItem?) -> HomeDetailHeroImageSelection {
        if let initialBackdrop = nonEmpty(item.backdropPath), initialBackdrop != item.posterPath {
            return HomeDetailHeroImageSelection(path: initialBackdrop, hasBackdrop: true)
        }

        if let hydratedBackdrop = nonEmpty(hydratedItem?.backdropPath), hydratedBackdrop != hydratedItem?.posterPath,
            hydratedBackdrop != item.posterPath {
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

extension AddSubscriptionRequest.MediaType {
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

enum HomeDetailSubtitle {
    private static let genreNames = [
        "Action": "动作", "Adventure": "冒险", "Animation": "动画", "Comedy": "喜剧",
        "Crime": "犯罪", "Documentary": "纪录片", "Drama": "剧情", "Family": "家庭",
        "Fantasy": "奇幻", "History": "历史", "Horror": "恐怖", "Music": "音乐",
        "Mystery": "悬疑", "Romance": "爱情", "Science Fiction": "科幻", "TV Movie": "电视电影",
        "Thriller": "惊悚", "War": "战争", "Western": "西部", "Action & Adventure": "动作冒险",
        "Kids": "儿童", "News": "新闻", "Reality": "真人秀", "Sci-Fi & Fantasy": "科幻奇幻",
        "Soap": "肥皂剧", "Talk": "脱口秀", "War & Politics": "战争政治",
    ]

    static func kind(_ mediaType: String) -> String {
        switch mediaType.uppercased() {
        case "TV", "SHOW": "剧集"
        default: "电影"
        }
    }

    static func text(for item: MediaDetailItem, detail: HomeMediaDetail? = nil) -> String {
        return filmLine(item.year?.nilIfEmpty, detail?.runtime?.nilIfEmpty, genres(detail?.genres))
    }

    static func genres(_ values: [String]?) -> String? {
        values?.compactMap { value -> String? in
            guard let name = value.trimmingCharacters(in: .whitespacesAndNewlines).nilIfEmpty else { return nil }
            return genreNames[name] ?? name
        }.joined(separator: " / ")
    }
}

struct HomeDetailCredit: Identifiable, Equatable {
    let person: String
    var jobs: [String]
    var id: String { person }

    private static let roles = [
        "Director": "导演", "Creator": "创剧人", "Writer": "编剧", "Screenplay": "编剧",
        "Story": "故事", "Novel": "原著", "Producer": "制片人", "Executive Producer": "执行制片人",
        "Editor": "剪辑", "Director of Photography": "摄影指导", "Original Music Composer": "原创音乐",
        "Music": "音乐", "Production Design": "美术指导", "Costume Design": "服装设计",
    ]
    private static let priority = ["导演", "创剧人", "编剧", "故事", "原著", "制片人", "执行制片人"]

    static func credits(for crews: [HomeMediaCrew]) -> [Self] {
        var credits: [Self] = []
        for crew in crews {
            guard let key = crew.title.trimmingCharacters(in: .whitespacesAndNewlines).nilIfEmpty,
                let value = crew.name.trimmingCharacters(in: .whitespacesAndNewlines).nilIfEmpty
            else { continue }
            // Older servers also sent {role: person}. Only reverse a recognized job.
            let reversed = roles[key] != nil || roles.values.contains(key)
            let (person, job) = reversed ? (value, key) : (key, value)
            let role = roles[job] ?? job
            if let index = credits.firstIndex(where: { $0.person == person }) {
                if !credits[index].jobs.contains(role) { credits[index].jobs.append(role) }
            } else {
                credits.append(Self(person: person, jobs: [role]))
            }
        }
        func rank(_ job: String) -> Int { priority.firstIndex(of: job) ?? priority.count }
        for index in credits.indices {
            credits[index].jobs.sort { rank($0) < rank($1) }
        }
        return credits.sorted { rank($0.jobs.first ?? "") < rank($1.jobs.first ?? "") }
    }
}
