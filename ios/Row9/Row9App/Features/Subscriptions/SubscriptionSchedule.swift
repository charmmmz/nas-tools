import Foundation

extension SubscriptionItem {
    var isPaused: Bool { state == "P" || state == "Q" }
    // The API's current_ep is an inclusive lower bound, not a completed count.
    var firstEpisode: Int { max(1, currentEpisode ?? 1) }
    var progress: (completed: Int, total: Int)? {
        guard !upgrading, let totalEpisodes, totalEpisodes >= firstEpisode,
              let missingEpisodes, missingEpisodes >= 0 else { return nil }
        let total = totalEpisodes - firstEpisode + 1
        return (max(0, total - missingEpisodes), total)
    }
}

/// A server date is a calendar day, never a timestamp to convert from UTC.
enum BroadcastDay {
    static var calendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.firstWeekday = 2
        return calendar
    }

    static func parse(_ raw: String?) -> Date? {
        guard let raw, raw.utf8.count == 10 else { return nil }
        let parts = raw.split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 3, parts[0].count == 4, parts[1].count == 2, parts[2].count == 2,
              let y = Int(parts[0]), let m = Int(parts[1]), let d = Int(parts[2]), y > 0 else { return nil }
        let components = DateComponents(year: y, month: m, day: d)
        guard components.isValidDate(in: calendar) else { return nil }
        return calendar.date(from: components)
    }

    static func days(around date: Date, month: Bool) -> [Date] {
        let cal = calendar
        guard let interval = cal.dateInterval(of: month ? .month : .weekOfYear, for: date),
              let first = cal.dateInterval(of: .weekOfYear, for: interval.start)?.start else { return [] }
        let length = cal.dateComponents([.day], from: first, to: interval.end).day ?? 7
        return (0..<((length + 6) / 7 * 7)).compactMap { cal.date(byAdding: .day, value: $0, to: first) }
    }

    static func label(_ date: Date) -> String {
        "\(calendar.component(.month, from: date)) 月 \(calendar.component(.day, from: date)) 日"
    }
}

struct SubscriptionSource: Hashable, Sendable {
    let mediaID: String
    let season: Int
    var isMovie: Bool { season == 0 }

    init?(_ item: SubscriptionItem, kind: AddSubscriptionRequest.MediaType) {
        guard let id = item.tmdbID, id.wholeMatch(of: /(?:DB:)?[1-9][0-9]{0,15}/) != nil else { return nil }
        mediaID = id
        if kind == .tv {
            var text = (item.season ?? "").uppercased()
            if text.hasPrefix("S") { text.removeFirst() }
            guard let number = Int(text), (1...999).contains(number) else { return nil }
            season = number
        } else {
            season = 0
        }
    }
}

struct Broadcast: Hashable, Sendable {
    let date: Date
    let episode: Int?
    let label: String
}

struct BroadcastResponse: Decodable {
    struct Payload: Decodable {
        struct Episode: Decodable {
            let title: String?
            let start: String?
        }

        let events: [Episode]?
        let start: String?
        let release_type: String?
    }

    let data: Payload

    func broadcasts(for source: SubscriptionSource) -> [Broadcast] {
        if let events = data.events, !source.isMovie {
            return events.compactMap { event in
                guard let date = BroadcastDay.parse(event.start) else { return nil }
                // The existing TV endpoint encodes the episode as the final 第…集 in its title.
                let digits = event.title?.firstMatch(of: /第([0-9]{1,4})集$/)?.1
                let episode = digits.flatMap { Int($0) }
                let label = episode.map { String(format: "S%02dE%02d", source.season, $0) }
                    ?? "第 \(source.season) 季"
                return Broadcast(date: date, episode: episode, label: label)
            }
        }
        guard let date = BroadcastDay.parse(data.start) else { return [] }
        let label = source.isMovie ? (data.release_type?.nilIfEmpty ?? "上映") : "首播"
        return [Broadcast(date: date, episode: nil, label: label)]
    }
}

struct ScheduledSubscription: Identifiable {
    let item: SubscriptionItem
    let source: SubscriptionSource
    let broadcast: Broadcast
    var id: String { "\(source.mediaID):\(source.season):\(broadcast.date.timeIntervalSince1970):\(broadcast.label)" }
}

extension NastoolAPIClient: SubscriptionsAPI {
    func fetchBroadcasts(for source: SubscriptionSource, name: String) async throws -> [Broadcast] {
        var fields = ["id": source.mediaID]
        if !source.isMovie {
            fields["season"] = String(source.season)
            fields["name"] = name
        }
        let kind = source.isMovie ? "movie" : "tv"
        do {
            let response: BroadcastResponse = try await postForm(path: "/api/v1/subscribe/\(kind)/date", fields: fields)
            return response.broadcasts(for: source)
        } catch NastoolAPIError.serverMessage(let message)
            where ["数字发行日期不正确", "上映日期不正确"].contains(message) {
            return []
        }
    }
}
