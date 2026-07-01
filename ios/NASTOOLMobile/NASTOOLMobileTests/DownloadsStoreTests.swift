import XCTest
@testable import NASTOOLMobile

@MainActor
final class DownloadsStoreTests: XCTestCase {
    func testLoadDownloadsUpdatesState() async {
        let api = DownloadsAPISpy()
        api.tasks = [
            DownloadTask(
                id: "abc",
                name: "Raw Name",
                title: "Movie",
                speedText: "↓1MB/s",
                state: "Downloading",
                progress: 12,
                tmdbID: "278",
                mediaType: "MOV",
                year: "1994"
            )
        ]
        let store = DownloadsStore(api: api)

        await store.load()

        XCTAssertEqual(store.tasks.map(\.id), ["abc"])
        XCTAssertEqual(store.tasks.first?.displayTitle, "Movie")
        XCTAssertEqual(store.tasks.first?.mediaDetailItem?.tmdbID, "278")
        XCTAssertEqual(store.tasks.first?.mediaDetailItem?.mediaType, "MOV")
        XCTAssertFalse(store.isLoading)
        XCTAssertNil(store.errorMessage)
    }

    func testLoadDownloadsAlsoLoadsRecentCompletedHistory() async {
        let api = DownloadsAPISpy()
        api.completedTasks = [
            CompletedDownloadTask(id: "old", title: "Older Movie", mediaType: "MOV", year: "2024", date: "2026-06-28 20:00:00", site: "OldSite", tmdbID: "11"),
            CompletedDownloadTask(id: "new", title: "New Movie", mediaType: "MOV", year: "2026", imagePath: "/poster.jpg", date: "2026-06-29 12:00:00", site: "NewSite", tmdbID: "22")
        ]
        let store = DownloadsStore(api: api)

        await store.load()

        XCTAssertEqual(api.historyPages, [1])
        XCTAssertEqual(store.completedTasks.map(\.id), ["new", "old"])
        XCTAssertEqual(store.completedTasks.first?.mediaDetailItem?.tmdbID, "22")
        XCTAssertEqual(store.completedTasks.first?.mediaDetailItem?.posterPath, "/poster.jpg")
        XCTAssertNil(store.errorMessage)
    }

    func testDownloadSnapshotsUpdateState() async {
        let api = DownloadsAPISpy()
        let events = DownloadEventsSpy()
        let subscribed = expectation(description: "Download event stream subscribed")
        events.onSubscribe = {
            subscribed.fulfill()
        }
        let store = DownloadsStore(api: api, events: events)

        store.connectEvents()
        await fulfillment(of: [subscribed], timeout: 1)
        events.send([
            DownloadTask(id: "live", name: "Raw Name", title: "Live Movie", speedText: "↓3MB/s", state: "Downloading", progress: 54)
        ])
        await waitForTaskIDs(["live"], in: store)

        XCTAssertEqual(store.tasks.map(\.id), ["live"])
        XCTAssertEqual(store.tasks.first?.progress, 54)
        XCTAssertNil(store.errorMessage)

        store.disconnectEvents()
    }

    private func waitForTaskIDs(_ ids: [String], in store: DownloadsStore, file: StaticString = #filePath, line: UInt = #line) async {
        for _ in 0..<20 {
            if store.tasks.map(\.id) == ids {
                return
            }
            await Task.yield()
            try? await Task.sleep(nanoseconds: 10_000_000)
        }
        XCTFail("Timed out waiting for download snapshot", file: file, line: line)
    }

    func testControlActionsCallAPI() async {
        let api = DownloadsAPISpy()
        let store = DownloadsStore(api: api)

        await store.start("start-id")
        await store.pause("pause-id")
        await store.remove("remove-id")

        XCTAssertEqual(api.startedIDs, ["start-id"])
        XCTAssertEqual(api.stoppedIDs, ["pause-id"])
        XCTAssertEqual(api.removedIDs, ["remove-id"])
    }

    func testLoadFailureSurfacesErrorMessage() async {
        let api = DownloadsAPISpy()
        api.error = NastoolAPIError.serverMessage("Downloader offline")
        let store = DownloadsStore(api: api)

        await store.load()

        XCTAssertEqual(store.errorMessage, "Downloader offline")
        XCTAssertFalse(store.isLoading)
    }
}

private final class DownloadsAPISpy: DownloadsAPI, @unchecked Sendable {
    var tasks: [DownloadTask] = []
    var completedTasks: [CompletedDownloadTask] = []
    var error: Error?
    var historyError: Error?
    var historyPages: [Int] = []
    var startedIDs: [String] = []
    var stoppedIDs: [String] = []
    var removedIDs: [String] = []

    func fetchDownloading() async throws -> NastoolResultResponse<[DownloadTask]> {
        if let error {
            throw error
        }
        return NastoolResultResponse(code: 0, success: true, message: nil, msg: nil, total: tasks.count, result: tasks)
    }

    func fetchDownloadHistory(page: Int) async throws -> DownloadHistoryResponse {
        historyPages.append(page)
        if let historyError {
            throw historyError
        }
        return DownloadHistoryResponse(code: 0, items: completedTasks)
    }

    func startDownload(id: String) async throws -> NastoolCommandResponse {
        startedIDs.append(id)
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func stopDownload(id: String) async throws -> NastoolCommandResponse {
        stoppedIDs.append(id)
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func removeDownload(id: String) async throws -> NastoolCommandResponse {
        removedIDs.append(id)
        return NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }
}

private final class DownloadEventsSpy: DownloadEventsAPI, @unchecked Sendable {
    var onSubscribe: (() -> Void)?
    private var continuation: AsyncThrowingStream<[DownloadTask], Error>.Continuation?

    func downloadSnapshots() -> AsyncThrowingStream<[DownloadTask], Error> {
        AsyncThrowingStream { continuation in
            self.continuation = continuation
            self.onSubscribe?()
        }
    }

    func send(_ tasks: [DownloadTask]) {
        continuation?.yield(tasks)
    }
}
