import Foundation
import Observation

protocol SearchAPI: Sendable {
    func fetchMediaCandidates(keyword: String, source: String?) async throws -> NastoolResultResponse<[MediaCandidate]>
    func searchKeyword(_ keyword: String, quickMode: Bool, tmdbID: String?, mediaType: String?) async throws -> NastoolCommandResponse
    func fetchSearchResults(searchID: String?) async throws -> SearchResultsResponse
    func fetchSearchHistory() async throws -> SearchHistoryResponse
    func downloadSearchResult(id: String, searchID: String?, directory: String?, setting: String?) async throws -> NastoolCommandResponse
}

extension NastoolAPIClient: SearchAPI {}

@MainActor
@Observable
final class SearchStore {
    private let api: SearchAPI

    var query = ""
    private(set) var candidates: [MediaCandidate] = []
    private(set) var selectedCandidate: MediaCandidate?
    private(set) var histories: [SearchHistoryItem] = []
    private(set) var selectedHistory: SearchHistoryItem?
    private(set) var results: [SearchMediaResult] = []
    private(set) var isSearching = false
    private(set) var downloadingIDs: Set<String> = []
    private(set) var statusMessage: String?
    var errorMessage: String?
    private var activeSearchID: String?

    init(api: SearchAPI) {
        self.api = api
    }

    func loadHistory() async {
        isSearching = true
        defer { isSearching = false }

        do {
            let response = try await api.fetchSearchHistory()
            histories = response.result
            errorMessage = nil
            statusMessage = nil
        } catch {
            errorMessage = error.localizedDescription
            statusMessage = nil
        }
    }

    func showHistory() {
        selectedCandidate = nil
        selectedHistory = nil
        results = []
        candidates = []
        activeSearchID = nil
        statusMessage = nil
    }

    func submitSearch() async {
        await submitSearch(keyword: query)
    }

    func submitSearch(keyword: String) async {
        let trimmedKeyword = keyword.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedKeyword.isEmpty else {
            return
        }

        query = trimmedKeyword
        isSearching = true
        defer { isSearching = false }

        do {
            let response = try await api.fetchMediaCandidates(keyword: trimmedKeyword, source: "tmdb")
            candidates = response.result
            selectedCandidate = nil
            selectedHistory = nil
            results = []
            activeSearchID = nil
            errorMessage = nil
            statusMessage = nil
        } catch {
            errorMessage = error.localizedDescription
            statusMessage = nil
        }
    }

    func searchResources(for candidate: MediaCandidate) async {
        isSearching = true
        defer { isSearching = false }

        do {
            let command = try await api.searchKeyword(
                candidate.title,
                quickMode: false,
                tmdbID: candidate.tmdbID,
                mediaType: candidate.mediaType
            )
            guard command.isSuccess else {
                errorMessage = command.message ?? command.msg ?? command.retmsg ?? "Search failed."
                statusMessage = nil
                return
            }

            candidates = []
            selectedCandidate = nil
            selectedHistory = nil
            activeSearchID = command.searchID
            errorMessage = nil
            statusMessage = command.message ?? command.msg ?? command.retmsg ?? "Search task submitted."
        } catch {
            errorMessage = error.localizedDescription
            statusMessage = nil
        }
    }

    func openHistory(_ history: SearchHistoryItem) async {
        isSearching = true
        defer { isSearching = false }

        do {
            let response = try await api.fetchSearchResults(searchID: history.searchID)
            results = response.result.values.sorted { lhs, rhs in
                lhs.title.localizedStandardCompare(rhs.title) == .orderedAscending
            }
            candidates = []
            selectedCandidate = nil
            selectedHistory = history
            activeSearchID = history.searchID
            errorMessage = nil
            statusMessage = nil
        } catch {
            errorMessage = error.localizedDescription
            statusMessage = nil
        }
    }

    func download(_ result: SearchMediaResult) async {
        await download(id: result.id)
    }

    func download(_ torrent: SearchTorrent) async {
        await download(id: torrent.id)
    }

    private func download(id: String) async {
        downloadingIDs.insert(id)
        defer { downloadingIDs.remove(id) }

        do {
            let response = try await api.downloadSearchResult(id: id, searchID: activeSearchID, directory: nil, setting: nil)
            guard response.isSuccess else {
                errorMessage = response.message ?? response.msg ?? response.retmsg ?? "Download failed."
                statusMessage = nil
                return
            }
            errorMessage = nil
            statusMessage = nil
        } catch {
            errorMessage = error.localizedDescription
            statusMessage = nil
        }
    }
}
