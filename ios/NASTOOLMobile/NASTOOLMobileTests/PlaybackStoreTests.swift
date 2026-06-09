import XCTest
@testable import NASTOOLMobile

@MainActor
final class PlaybackStoreTests: XCTestCase {
    func testLoadPlaybackUpdatesSessions() async {
        let api = PlaybackAPISpy()
        api.sessions = [
            MobilePlaybackSession(
                server: "emby",
                sessionID: "session-1",
                user: "Charm",
                device: "Living Room",
                client: "Emby",
                title: "Arrival",
                subtitle: "01:12:08 / 01:56:00",
                state: "playing",
                positionSeconds: 4328,
                durationSeconds: 6960,
                progress: 62.18,
                imagePath: "/emby/Items/1/Images/Primary",
                updatedAt: "2026-06-10T08:00:00"
            )
        ]

        let store = PlaybackStore(api: api)

        await store.load()

        XCTAssertEqual(store.sessions.map(\.title), ["Arrival"])
        XCTAssertFalse(store.isLoading)
        XCTAssertNil(store.errorMessage)
    }

    func testLoadPlaybackStoresErrors() async {
        let api = PlaybackAPISpy()
        api.error = URLError(.notConnectedToInternet)
        let store = PlaybackStore(api: api)

        await store.load()

        XCTAssertTrue(store.sessions.isEmpty)
        XCTAssertFalse(store.isLoading)
        XCTAssertNotNil(store.errorMessage)
    }
}

private final class PlaybackAPISpy: PlaybackAPI, @unchecked Sendable {
    var sessions: [MobilePlaybackSession] = []
    var error: Error?

    func fetchCurrentPlayback() async throws -> MobilePlaybackResponse {
        if let error {
            throw error
        }
        return MobilePlaybackResponse(code: 0, result: sessions)
    }
}
