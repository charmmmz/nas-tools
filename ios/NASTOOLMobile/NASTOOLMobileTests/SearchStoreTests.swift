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

    func testSearchResultsResponseKeepsTorrentSeasonAndQualityGroups() throws {
        let data = Data("""
        {
          "code": 0,
          "success": true,
          "data": {
            "total": 2,
            "result": {
              "Arrival": {
                "key": "101",
                "title": "Arrival",
                "year": "2016",
                "type": "Movie",
                "poster": "/poster.jpg",
                "exist": false,
                "torrent_dict": [
                  [
                    "MOV",
                    {
                      "webdl_1080p": {
                        "group_info": {
                          "restype": "WEB-DL",
                          "respix": "1080p"
                        },
                        "group_total": 2,
                        "group_torrents": {
                          "unique-1": {
                            "torrent_list": [
                              {
                                "id": "torrent-1",
                                "site": "PTSite",
                                "torrent_name": "Arrival.2016.1080p.WEB-DL.H265",
                                "size": "8 GB",
                                "respix": "1080p",
                                "restype": "WEB-DL",
                                "video_encode": "H.265",
                                "seeders": 24,
                                "downloadvalue": 0.0,
                                "uploadvalue": 1.0
                              }
                            ]
                          },
                          "unique-2": {
                            "torrent_list": [
                              {
                                "id": "torrent-2",
                                "site": "OtherPT",
                                "torrent_name": "Arrival.2016.1080p.WEB-DL.H264",
                                "size": "9 GB",
                                "respix": "1080p",
                                "restype": "WEB-DL",
                                "video_encode": "H.264",
                                "seeders": 12,
                                "downloadvalue": 1.0,
                                "uploadvalue": 2.0
                              }
                            ]
                          }
                        }
                      }
                    }
                  ]
                ]
              }
            }
          }
        }
        """.utf8)

        let response = try JSONDecoder().decode(SearchResultsResponse.self, from: data)
        let result = try XCTUnwrap(response.result["Arrival"])

        XCTAssertEqual(result.torrents.map(\.id), ["torrent-1", "torrent-2"])
        XCTAssertEqual(result.torrentSections.count, 1)
        XCTAssertEqual(result.torrentSections.first?.seasonKey, "MOV")
        XCTAssertEqual(result.torrentSections.first?.groups.first?.groupKey, "webdl_1080p")
        XCTAssertEqual(result.torrentSections.first?.groups.first?.restype, "WEB-DL")
        XCTAssertEqual(result.torrentSections.first?.groups.first?.respix, "1080p")
        XCTAssertEqual(result.torrentSections.first?.groups.first?.total, 2)
        XCTAssertEqual(result.torrentSections.first?.groups.first?.torrents.map(\.id), ["torrent-1", "torrent-2"])
    }

    func testSearchTorrentGroupExpansionStateStartsCollapsedAndUsesSeasonQualifiedKeys() {
        let firstGroupID = SearchTorrentGroupExpansionState.groupID(seasonKey: "S01", groupKey: "webdl_1080p")
        let secondGroupID = SearchTorrentGroupExpansionState.groupID(seasonKey: "S02", groupKey: "webdl_1080p")

        var state = SearchTorrentGroupExpansionState()
        state.seedInitialGroupExpansionState(for: "arrival")

        XCTAssertNotEqual(firstGroupID, secondGroupID)
        XCTAssertFalse(state.isExpanded(firstGroupID))
        XCTAssertFalse(state.isExpanded(secondGroupID))

        state.toggle(firstGroupID)

        XCTAssertTrue(state.isExpanded(firstGroupID))
        XCTAssertFalse(state.isExpanded(secondGroupID))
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

    func testSelectingMediaCandidateSubmitsSearchTaskWithTMDBIdentity() async throws {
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
        XCTAssertEqual(api.fetchedSearchResultIDs, [])
        XCTAssertEqual(store.results, [])
        XCTAssertEqual(store.candidates, [])
        XCTAssertNil(store.selectedCandidate)
        XCTAssertEqual(store.statusMessage, "Search task submitted.")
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

    func testDownloadHTTP500WithoutSuccessfulCommandBodySurfacesError() async throws {
        let api = SearchAPISpy()
        api.downloadError = NastoolAPIError.httpStatus(500)
        let result = try makeSearchResult(id: "202", title: "Dune")
        let store = SearchStore(api: api)

        await store.download(result)

        XCTAssertEqual(api.downloadedRequests, [
            SearchAPISpy.DownloadRequest(id: "202", searchID: nil)
        ])
        XCTAssertEqual(store.errorMessage, "Server returned HTTP 500.")
        XCTAssertNil(store.statusMessage)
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
    var downloadError: Error?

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
        if let downloadError {
            throw downloadError
        }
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
