import XCTest
@testable import NASTOOLMobile

@MainActor
final class SearchStoreTests: XCTestCase {
    func testSearchResultsResponseDecodesApiActionWrappedResult() throws {
        let data = Data("""
        {
          "code": 0,
          "success": true,
          "message": "",
          "data": {
            "total": 1,
            "result": {
              "Arrival": {
                "key": "101",
                "title": "Arrival",
                "year": "2016",
                "type": "Movie",
                "poster": "/poster.jpg",
                "overview": "A movie.",
                "exist": false
              }
            }
          }
        }
        """.utf8)

        let response = try JSONDecoder().decode(SearchResultsResponse.self, from: data)

        XCTAssertEqual(response.total, 1)
        XCTAssertEqual(response.result["Arrival"]?.id, "101")
    }

    func testSearchHistoryResponseDecodesApiActionWrappedResult() throws {
        let data = Data("""
        {
          "code": 0,
          "success": true,
          "message": "",
          "data": {
            "total": 1,
            "result": [
              {
                "search_id": "search-123",
                "title": "Arrival (2016)",
                "media_count": 1,
                "torrent_count": 12,
                "site_count": 2,
                "search_time": "2026-06-09 20:10:00",
                "latest_id": 99,
                "poster": "/arrival.jpg"
              }
            ]
          }
        }
        """.utf8)

        let response = try JSONDecoder().decode(SearchHistoryResponse.self, from: data)

        XCTAssertEqual(response.total, 1)
        XCTAssertEqual(response.result.first?.id, "search-123")
        XCTAssertEqual(response.result.first?.title, "Arrival (2016)")
        XCTAssertEqual(response.result.first?.searchTime, "2026-06-09 20:10:00")
        XCTAssertEqual(response.result.first?.torrentCount, 12)
    }

    func testLoadHistoryListsSearchHistory() async throws {
        let api = SearchAPISpy()
        api.histories = SearchHistoryResponse(code: 0, total: 1, result: [
            SearchHistoryItem(
                searchID: "search-123",
                title: "Arrival (2016)",
                mediaCount: 1,
                torrentCount: 12,
                siteCount: 2,
                latestID: 99,
                posterPath: "/arrival.jpg"
            )
        ])
        let store = SearchStore(api: api)

        await store.loadHistory()

        XCTAssertEqual(api.fetchHistoryCallCount, 1)
        XCTAssertEqual(store.histories.map(\.searchID), ["search-123"])
        XCTAssertEqual(store.results, [])
        XCTAssertFalse(store.isSearching)
        XCTAssertNil(store.errorMessage)
    }

    func testSubmitSearchLoadsMediaCandidatesBeforeResourceSearch() async throws {
        let api = SearchAPISpy()
        api.candidates = [
            MediaCandidate(
                id: "101",
                title: "Arrival",
                year: "2016",
                mediaType: "电影",
                vote: "7.6",
                posterPath: "https://image.tmdb.org/t/p/w500/poster.jpg",
                tmdbID: "101",
                overview: "A movie.",
                link: "https://www.themoviedb.org/movie/101"
            )
        ]
        let store = SearchStore(api: api)

        await store.submitSearch(keyword: "Arrival")

        XCTAssertEqual(api.mediaCandidateKeywords, ["Arrival"])
        XCTAssertEqual(api.searchedRequests.count, 0)
        XCTAssertEqual(store.candidates.map(\.title), ["Arrival"])
        XCTAssertEqual(store.results, [])
        XCTAssertFalse(store.isSearching)
        XCTAssertNil(store.errorMessage)
    }

    func testSelectingMediaCandidateSearchesResourcesWithTMDBIdentity() async throws {
        let api = SearchAPISpy()
        let result = try makeSearchResult(id: "101", title: "Arrival")
        api.results = SearchResultsResponse(code: 0, total: 1, result: ["Arrival": result])
        let store = SearchStore(api: api)
        let candidate = MediaCandidate(
            id: "101",
            title: "Arrival",
            year: "2016",
            mediaType: "电影",
            vote: "7.6",
            posterPath: "/poster.jpg",
            tmdbID: "101",
            overview: "A movie.",
            link: "https://www.themoviedb.org/movie/101"
        )

        await store.searchResources(for: candidate)

        XCTAssertEqual(api.searchedRequests, [
            SearchAPISpy.SearchRequest(keyword: "Arrival", quickMode: false, tmdbID: "101", mediaType: "电影")
        ])
        XCTAssertEqual(api.fetchedSearchResultIDs, ["search-123"])
        XCTAssertEqual(store.results.map(\.title), ["Arrival"])
        XCTAssertEqual(store.candidates, [])
        XCTAssertEqual(store.selectedCandidate?.id, "101")
        XCTAssertFalse(store.isSearching)
        XCTAssertNil(store.errorMessage)
    }

    func testSelectingHistoryLoadsScopedResults() async throws {
        let api = SearchAPISpy()
        let result = try makeSearchResult(id: "202", title: "Dune")
        api.results = SearchResultsResponse(code: 0, total: 1, result: ["Dune": result])
        let store = SearchStore(api: api)
        let history = SearchHistoryItem(
            searchID: "search-456",
            title: "Dune (2021)",
            mediaCount: 1,
            torrentCount: 8,
            siteCount: 1,
            latestID: 55,
            posterPath: "/dune.jpg"
        )

        await store.openHistory(history)

        XCTAssertEqual(api.fetchedSearchResultIDs, ["search-456"])
        XCTAssertEqual(store.results.map(\.title), ["Dune"])
        XCTAssertEqual(store.selectedHistory?.searchID, "search-456")
        XCTAssertEqual(store.candidates, [])
        XCTAssertNil(store.selectedCandidate)
    }

    func testDownloadSelectedResultCallsAPI() async throws {
        let api = SearchAPISpy()
        let result = try makeSearchResult(id: "202", title: "Dune")
        let store = SearchStore(api: api)
        let history = SearchHistoryItem(
            searchID: "search-456",
            title: "Dune (2021)",
            mediaCount: 1,
            torrentCount: 8,
            siteCount: 1,
            latestID: 55,
            posterPath: "/dune.jpg"
        )

        await store.openHistory(history)
        await store.download(result)

        XCTAssertEqual(api.downloadedRequests, [
            SearchAPISpy.DownloadRequest(id: "202", searchID: "search-456")
        ])
    }
}

private final class SearchAPISpy: SearchAPI, @unchecked Sendable {
    struct SearchRequest: Equatable {
        let keyword: String
        let quickMode: Bool
        let tmdbID: String?
        let mediaType: String?
    }

    struct DownloadRequest: Equatable {
        let id: String
        let searchID: String?
    }

    var mediaCandidateKeywords: [String] = []
    var searchedRequests: [SearchRequest] = []
    var fetchHistoryCallCount = 0
    var fetchedSearchResultIDs: [String?] = []
    var downloadedRequests: [DownloadRequest] = []
    var candidates: [MediaCandidate] = []
    var histories = SearchHistoryResponse(code: 0, total: 0, result: [])
    var results = SearchResultsResponse(code: 0, total: 0, result: [:])
    var error: Error?

    func fetchMediaCandidates(keyword: String, source: String?) async throws -> NastoolResultResponse<[MediaCandidate]> {
        if let error {
            throw error
        }
        mediaCandidateKeywords.append(keyword)
        return NastoolResultResponse(code: 0, success: true, message: nil, msg: nil, total: candidates.count, result: candidates)
    }

    func fetchSearchHistory() async throws -> SearchHistoryResponse {
        if let error {
            throw error
        }
        fetchHistoryCallCount += 1
        return histories
    }

    func searchKeyword(_ keyword: String, quickMode: Bool, tmdbID: String?, mediaType: String?) async throws -> NastoolCommandResponse {
        if let error {
            throw error
        }
        searchedRequests.append(SearchRequest(keyword: keyword, quickMode: quickMode, tmdbID: tmdbID, mediaType: mediaType))
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil, searchID: "search-123")
    }

    func fetchSearchResults(searchID: String?) async throws -> SearchResultsResponse {
        if let error {
            throw error
        }
        fetchedSearchResultIDs.append(searchID)
        return results
    }

    func downloadSearchResult(id: String, searchID: String?, directory: String?, setting: String?) async throws -> NastoolCommandResponse {
        downloadedRequests.append(DownloadRequest(id: id, searchID: searchID))
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil, searchID: nil)
    }
}

private func makeSearchResult(id: String, title: String) throws -> SearchMediaResult {
    let data = Data("""
    {
      "key": "\(id)",
      "title": "\(title)",
      "year": "2024",
      "type": "Movie",
      "poster": "/poster.jpg",
      "overview": "A movie.",
      "exist": false
    }
    """.utf8)
    return try JSONDecoder().decode(SearchMediaResult.self, from: data)
}
