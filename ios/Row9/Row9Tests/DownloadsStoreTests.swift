import XCTest
@testable import Row9

@MainActor
final class DownloadsStoreTests: XCTestCase {
    func testActivitySectionsRespectDownloadPermission() {
        XCTAssertEqual(InboxSection.available(downloads: true), [.recent, .downloads, .issues])
        XCTAssertEqual(InboxSection.available(downloads: false), [.recent, .issues])
    }

    func testTransferDetailUsesOnlyUnambiguousReleaseClaims() throws {
        let jobs = try JSONDecoder().decode(ActivityQueue.Snapshot.self, from: Data("""
        {"items":[
            {"id":"a","name":"Interstellar.2160p.HDR10.DTS-HD.MA.5.1","title":"Interstellar","state":"Downloading",
             "specs":{"basis":"release","res":"2160p","hdr":"HDR10","audio":"DTS-HD MA 5.1"},
             "queuePosition":2,"client":"Qbittorrent","forced":true,"down":14800000,"progress":64.2},
            {"id":"b","name":"Film","title":"Film","state":"Stoped","down":1250,
             "specs":{"basis":"release","res":"1080p","hdr":"HDR","audio":"DD+ / TrueHD Atmos"}},
            {"id":"c","state":"Queued","down":0,"specs":{"basis":"server","audio":"Dolby Atmos","hdr":"HDR10"}},
            {"id":"d","state":"Downloading","resolution":"720p","down":0}
        ]}
        """.utf8)).items
        let movie = jobs[0]
        XCTAssertEqual(movie.queueLabel, "qBittorrent · 第 2 位")
        XCTAssertEqual(movie.detailStatus, "强制下载中")
        XCTAssertEqual(movie.releaseName, movie.task.name)
        XCTAssertEqual(movie.progress, 64.2)
        let formats = movie.advertisedFormats(record: nil)
        XCTAssertEqual(formats.resolutionMark, .uhd)
        XCTAssertEqual(formats.range, .logo(.hdr))
        XCTAssertEqual(formats.audio, .ma)
        XCTAssertEqual(formats.channels, "5.1")
        let pack = jobs[1].advertisedFormats(record: nil)
        XCTAssertEqual(pack.resolutionMark, .fhd)
        XCTAssertEqual(pack.range, .text("HDR"))
        XCTAssertFalse(pack.hasSound)
        XCTAssertNil(jobs[1].releaseName)
        XCTAssertNil(jobs[1].downloadSpeed)
        XCTAssertTrue(jobs[2].advertisedFormats(record: nil).isEmpty)
        XCTAssertNil(jobs[2].downloadSpeed)
        XCTAssertEqual(jobs[3].advertisedFormats(record: nil).resolutionMark, .hd)
        XCTAssertEqual(jobs[3].downloadSpeed, "0 B/s")
    }

    func testTransferStatusAndTaskIdentity() throws {
        let page = try JSONDecoder().decode(ActivityQueue.Snapshot.self, from: Data("""
        {"items":[
            {"id":"a","identity":"one","trackingID":"123","name":"release","title":"流人","episode":"S04E06",
             "year":2024,"state":"Downloading","progress":34,"down":4800000,"eta":421,"size":3200000000},
            {"id":"a","identity":"two","state":"Stoped","progress":0,"eta":8640000},
            {"id":"b","name":"raw.mkv","state":"Metadata","identity":"three","noprogress":true},
            {"id":"c","identity":"readonly","nomenu":true,"state":"Downloading","noprogress":true},
            {"id":"d","identity":"check","state":"Checking","progress":105}
        ]}
        """.utf8))
        let jobs = page.items
        XCTAssertNotEqual(jobs[0].id, jobs[1].id)
        XCTAssertEqual(jobs[0].title, "流人 · S04E06")
        XCTAssertEqual(jobs[0].liveTask.id, "123")
        XCTAssertTrue(jobs[0].matches("s04e06"))
        XCTAssertTrue(jobs[0].matches("2024"))
        XCTAssertEqual(jobs[0].action, "pause")
        XCTAssertEqual(jobs[0].remaining, "8 分钟")
        XCTAssertEqual(jobs[1].action, "resume")
        XCTAssertNil(jobs[1].remaining)
        XCTAssertEqual(jobs[1].progress, 0)
        XCTAssertNil(jobs[2].progress)
        XCTAssertEqual(jobs[2].liveTask.liveActivityTitle, "Row 9 下载")
        XCTAssertNil(jobs[3].action)
        XCTAssertNil(jobs[4].action)
        XCTAssertEqual(jobs[4].progress, 100)
    }

    func testQueueFiltersAndSortingKeepTiesAndUnknownValuesLast() throws {
        let rows = try JSONDecoder().decode(ActivityQueue.Snapshot.self, from: Data("""
        {"items":[
            {"id":"a","identity":"a","title":"Arrival","state":"Downloading","progress":0,
             "queuePosition":3,"down":220,"size":550,"added":60,"forced":true,"controls":["cancel-force","unknown"]},
            {"id":"b","identity":"b","state":"Metadata","progress":0,"noprogress":true,"size":0,"added":0},
            {"id":"c","identity":"c","title":"Arrival 2","state":"Stoped","progress":55,
             "queuePosition":1,"down":0,"size":850,"added":10,"site":"Archive","nomenu":true,"controls":["priority-down"]},
            {"id":"d","identity":"d","state":"Downloading","progress":55,"down":110,"size":550,"added":90},
            {"id":"e","identity":"e","state":"Checking","controls":["force-start"]}
        ]}
        """.utf8)).items
        var filter = QueueFilter()
        func ids(_ term: String = "") -> [String] { filter.apply(rows, term: term).map(\.id) }
        XCTAssertEqual(ids(), ["a", "b", "c", "d", "e"])
        XCTAssertEqual(ids("  arrivaL  "), ["a", "c"])
        filter.state = "已暂停"
        XCTAssertEqual(ids("Arrival"), ["c"])
        XCTAssertEqual(ids("arch"), ["c"])
        filter.state = ""
        filter.order(by: .progress)
        XCTAssertEqual(ids(), ["c", "d", "a", "b", "e"])
        filter.order(by: .progress)
        XCTAssertEqual(ids(), ["a", "c", "d", "b", "e"])
        filter.order(by: .speed)
        XCTAssertEqual(ids(), ["a", "d", "c", "b", "e"])
        filter.order(by: .size)
        XCTAssertEqual(ids(), ["c", "a", "d", "b", "e"])
        filter.order(by: .added)
        XCTAssertEqual(ids(), ["d", "a", "c", "b", "e"])
        filter.order(by: .position)
        XCTAssertEqual(ids(), ["c", "a", "b", "d", "e"])
        filter.order(by: .original)
        XCTAssertEqual(ids(), rows.map(\.id))
        XCTAssertEqual(rows[0].controls, [.cancelForce])
        XCTAssertTrue(rows.dropFirst().allSatisfy { $0.controls.isEmpty })
        XCTAssertTrue(rows[0].queueStatus.contains("强制开始"))
    }

    func testManagedQueueJoinsByActivityAndRemovesWithoutFiles() async throws {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [ActivityTestProtocol.self]
        let api = NastoolAPIClient(baseURL: try XCTUnwrap(URL(string: "https://row.invalid")),
            session: URLSession(configuration: config), token: "personal", fallbackToken: "shared")
        let session = CompanionSession(api: api)
        let queue = ActivityQueue()
        await queue.refresh(session)
        XCTAssertFalse(queue.loaded)
        await session.connect()
        XCTAssertTrue(session.activityTools)
        await queue.refresh(session)
        XCTAssertTrue(queue.loaded)
        XCTAssertEqual(queue.totalSpeed, 4000)
        XCTAssertEqual(queue.extraIssues.map(\.id), ["standalone"])
        let retry = try XCTUnwrap(queue.extraIssues.first)
        XCTAssertEqual(retry.action, "retry")
        let linked = try XCTUnwrap(queue.entries.first(where: { $0.id == "linked" }))
        XCTAssertNil(linked.action)
        XCTAssertEqual(linked.info?.activity, 25)
        let moving = try XCTUnwrap(queue.entries.first(where: { $0.id == "moving" }))
        XCTAssertEqual(moving.controls, [.up, .top])
        let unsupported = await queue.perform(moving, session: session, control: .force)
        XCTAssertFalse(unsupported)
        let moved = await queue.perform(moving, session: session, control: .up)
        XCTAssertTrue(moved)
        let receipt = try await queue.removalTicket(retry, session: session)
        XCTAssertEqual(receipt, "signed")
        let success = await queue.perform(retry, session: session, ticket: receipt)
        XCTAssertTrue(success)
        XCTAssertEqual(queue.client, "Transmission")
        await queue.selectClient("ListOnly", session: session)
        XCTAssertTrue(queue.readOnly)
        XCTAssertTrue(queue.entries.isEmpty)
        let stale = await queue.perform(moving, session: session, control: .up)
        XCTAssertFalse(stale)
        queue.clear()
        XCTAssertFalse(queue.readOnly)
        XCTAssertTrue(queue.entries.isEmpty)
        XCTAssertFalse(queue.loaded)
    }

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

private final class ActivityTestProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}
    override func startLoading() {
        guard let url = request.url else { return }
        XCTAssertEqual(request.value(forHTTPHeaderField: "Authorization"), "personal")
        XCTAssertTrue(url.path.hasPrefix("/api/v1/mobile/companion/"))
        let json: String
        switch url.lastPathComponent {
        case "capabilities":
            json = #"{"permissions":["下载管理"],"activityTools":true}"#
        case "manager":
            if URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.contains(
                URLQueryItem(name: "client", value: "ListOnly")) == true {
                json = #"{"client":"ListOnly","read_only":true,"items":[]}"#
                break
            }
            json = """
            {"client":"Transmission","clients":[
                {"id":"Transmission","label":"Transmission"},{"id":"ListOnly","label":"List only"}],
             "items":[
                {"id":"a","identity":"standalone","client":"Transmission","state":"Error","retry":true},
                {"id":"b","identity":"linked","state":"Error","retry":false,"activity":25,"issue":true},
                {"id":"c","identity":"moving","client":"Transmission","state":"Downloading","down":4000,
                 "queuePosition":2,"controls":["priority-up","priority-top","future-action"]},
                {"id":"d","identity":"paused","state":"Stoped","down":222}
            ]}
            """
        case "review-remove", "remove", "priority-up":
            XCTAssertEqual(request.httpMethod, "POST")
            var data = request.httpBody ?? Data()
            if let stream = request.httpBodyStream {
                stream.open()
                defer { stream.close() }
                var buffer = [UInt8](repeating: 0, count: 1024)
                while stream.hasBytesAvailable {
                    let n = stream.read(&buffer, maxLength: buffer.count)
                    guard n > 0 else { break }
                    data.append(contentsOf: buffer.prefix(n))
                }
            }
            let body = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
            if url.lastPathComponent == "priority-up" {
                XCTAssertEqual(body?["id"] as? String, "c")
                XCTAssertEqual(body?["identity"] as? String, "moving")
                XCTAssertEqual(body?["client"] as? String, "Transmission")
                XCTAssertNil(body?["erase"])
                XCTAssertNil(body?["ticket"])
                json = #"{"submitted":true}"#
                break
            }
            XCTAssertEqual(body?["id"] as? String, "a")
            XCTAssertEqual(body?["identity"] as? String, "standalone")
            XCTAssertEqual(body?["client"] as? String, "Transmission")
            XCTAssertEqual(body?["erase"] as? Bool, false)
            if url.lastPathComponent == "remove" {
                XCTAssertEqual(body?["ticket"] as? String, "signed")
                json = #"{"submitted":true}"#
            } else { json = #"{"ticket":"signed"}"# }
        default:
            XCTFail("Unexpected request \(url.path)")
            json = "{}"
        }
        let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: nil)!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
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
