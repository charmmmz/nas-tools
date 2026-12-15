import Foundation
import Observation

protocol PlaybackAPI: Sendable {
    func fetchCurrentPlayback() async throws -> MobilePlaybackResponse
}

extension NastoolAPIClient: PlaybackAPI {}

@MainActor
@Observable
final class PlaybackStore {
    private let api: PlaybackAPI

    private(set) var sessions: [MobilePlaybackSession] = []
    private(set) var isLoading = false
    var errorMessage: String?

    init(api: PlaybackAPI) {
        self.api = api
    }

    func load() async {
        isLoading = true
        defer {
            isLoading = false
        }

        do {
            let response = try await api.fetchCurrentPlayback()
            guard response.code == 0 else {
                sessions = []
                errorMessage = "Playback refresh failed."
                return
            }
            sessions = response.result
            errorMessage = nil
        } catch {
            if Self.isCancellation(error) {
                return
            }
            sessions = []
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
}
