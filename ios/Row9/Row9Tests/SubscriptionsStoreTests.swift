import XCTest
@testable import Row9

@MainActor
final class SubscriptionsStoreTests: XCTestCase {
    func testCalendarUsesLocalDaysAndCompleteMondayFirstWeeks() throws {
        let day = try XCTUnwrap(BroadcastDay.parse("2024-02-29"))
        XCTAssertEqual(day, BroadcastDay.calendar.startOfDay(for: day))
        XCTAssertNil(BroadcastDay.parse("2025-02-29"))
        XCTAssertNil(BroadcastDay.parse("2026-13-01"))
        XCTAssertNil(BroadcastDay.parse("2026-12"))
        let month = BroadcastDay.days(around: day, month: true)
        XCTAssertEqual(month.count, 35)
        XCTAssertEqual(month.first, BroadcastDay.parse("2024-01-29"))
        XCTAssertEqual(month.last, BroadcastDay.parse("2024-03-03"))
        let week = BroadcastDay.days(around: try XCTUnwrap(BroadcastDay.parse("2027-01-01")), month: false)
        XCTAssertEqual(week.count, 7)
        XCTAssertEqual(week.first, BroadcastDay.parse("2026-12-28"))
        XCTAssertEqual(week.last, BroadcastDay.parse("2027-01-03"))
    }

    func testScheduleKeepsDifferentSeasonsAndSameDayEpisodesAndRefreshesCache() async throws {
        let api = SubscriptionsAPISpy()
        api.movies = ["1": try makeSubscription(id: "1", name: "Film", mediaID: "42")]
        api.tvShows = [
            "1": try makeSubscription(id: "1", name: "Series", season: "S01", mediaID: "42"),
            "2": try makeSubscription(id: "2", name: "Series", season: "2", mediaID: "42"),
            "3": try makeSubscription(id: "3", name: "Series", season: "S02", mediaID: "42")
        ]
        let store = SubscriptionsStore(api: api)
        await store.load()
        await store.load()
        let calls = await api.schedule.requests
        XCTAssertEqual(calls.count, 3)
        XCTAssertEqual(store.events.map(\.broadcast.label), ["数字发行", "S01E01", "S01E02", "S02E01", "S02E02"])
        XCTAssertEqual(Set(store.events.map(\.id)).count, 5)
        api.tvShows = [:]
        await store.load(refresh: true)
        let refreshed = await api.schedule.requests
        XCTAssertEqual(refreshed.count, 4)
        XCTAssertEqual(store.events.map(\.item.name), ["Film"])
    }

    func testScheduleDistinguishesUnknownDatesFromFailedLookups() async throws {
        let api = SubscriptionsAPISpy()
        api.movies = [
            "1": try makeSubscription(id: "1", name: "Film", mediaID: "42"),
            "2": try makeSubscription(id: "2", name: "Failed", mediaID: "43"),
            "3": try makeSubscription(id: "3", name: "Undated", mediaID: "DB:44"),
            "4": try makeSubscription(id: "4", name: "Keyword")
        ]
        let store = SubscriptionsStore(api: api)
        await store.load()
        let keys = await api.schedule.requests
        XCTAssertEqual(Set(keys.map(\.mediaID)), ["42", "43", "DB:44"])
        XCTAssertEqual(store.scheduleFailures, 1)
        XCTAssertEqual(store.events.map(\.item.name), ["Film"])
        XCTAssertEqual(store.unscheduled.map(\.name), ["Keyword", "Undated"])
        XCTAssertFalse(store.isLoadingSchedule)
        XCTAssertNil(store.errorMessage)
    }

    func testLoadSeparatesMovieAndTVSubscriptions() async throws {
        let api = SubscriptionsAPISpy()
        api.movies = ["1": try makeSubscription(id: "1", name: "Movie One")]
        api.tvShows = ["2": try makeSubscription(id: "2", name: "Show One", season: "1")]
        let store = SubscriptionsStore(api: api)

        await store.load()

        XCTAssertEqual(store.movies.map(\.name), ["Movie One"])
        XCTAssertEqual(store.tvShows.map(\.name), ["Show One"])
    }

    func testAddAndRemoveCallAPI() async throws {
        let api = SubscriptionsAPISpy()
        let store = SubscriptionsStore(api: api)
        let request = AddSubscriptionRequest(name: "Dune", mediaType: .movie, year: "2024", keyword: nil, season: nil, mediaID: nil)
        let item = try makeSubscription(id: "10", name: "Dune")

        await store.add(request)
        await store.remove(item, mediaType: .movie)

        XCTAssertEqual(api.addedRequests, [request])
        XCTAssertEqual(api.removed, ["10:MOV"])
    }
}

private actor ScheduleProbe {
    private(set) var requests = [SubscriptionSource]()

    func fetch(_ key: SubscriptionSource) throws -> [Broadcast] {
        requests.append(key)
        if key.mediaID == "43" { throw URLError(.timedOut) }
        if key.mediaID == "DB:44" { return [] }
        let day = Date(timeIntervalSince1970: 0)
        if key.isMovie { return [Broadcast(date: day, episode: nil, label: "数字发行")] }
        return [2, 1, 2].map { (number: Int) in
            Broadcast(date: day, episode: number, label: "S0\(key.season)E0\(number)")
        }
    }
}

private final class SubscriptionsAPISpy: SubscriptionsAPI, @unchecked Sendable {
    var movies: [String: SubscriptionItem] = [:]
    var tvShows: [String: SubscriptionItem] = [:]
    var addedRequests: [AddSubscriptionRequest] = []
    var removed: [String] = []
    let schedule = ScheduleProbe()
    func fetchBroadcasts(for source: SubscriptionSource, name: String) async throws -> [Broadcast] {
        try await schedule.fetch(source)
    }

    func fetchMovieSubscriptions() async throws -> NastoolResultResponse<[String: SubscriptionItem]> {
        NastoolResultResponse(code: 0, success: true, message: nil, msg: nil, total: movies.count, result: movies)
    }

    func fetchTVSubscriptions() async throws -> NastoolResultResponse<[String: SubscriptionItem]> {
        NastoolResultResponse(code: 0, success: true, message: nil, msg: nil, total: tvShows.count, result: tvShows)
    }

    func addSubscription(_ request: AddSubscriptionRequest) async throws -> NastoolCommandResponse {
        addedRequests.append(request)
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func removeSubscription(id: String, mediaType: AddSubscriptionRequest.MediaType) async throws -> NastoolCommandResponse {
        removed.append("\(id):\(mediaType.rawValue)")
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }
}

private func makeSubscription(id: String, name: String, season: String? = nil, mediaID: String? = nil) throws -> SubscriptionItem {
    let seasonJSON = season.map { "\"season\": \"\($0)\"," } ?? ""
    let data = Data("""
    {
      "id": "\(id)",
      "name": "\(name)",
      "tmdbid": "\(mediaID ?? "")",
      "year": "2024",
      \(seasonJSON)
      "state": "R",
      "poster": "/poster.jpg",
      "overview": "Subscribed.",
      "total_ep": 10,
      "current_ep": 2,
      "lack": 8
    }
    """.utf8)
    return try JSONDecoder().decode(SubscriptionItem.self, from: data)
}
