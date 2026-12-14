import Foundation
import Testing

@testable import NASTOOLMobile

struct CompanionTests {
    @Test func downloadCapacityHonorsBinaryUnitsAndUnknownSpace() {
        #expect(DownloadChoice.parseBytes("1.5 GiB") == 1_610_612_736)
        #expect(DownloadChoice.parseBytes(" 800 MB ") == 838_860_800)
        #expect(DownloadChoice.parseBytes("unknown") == nil)
        let volume = DownloadLocation(path: "/media", free: 1_073_741_824)
        #expect(!volume.fits(DownloadChoice.parseBytes("1.5 GB")))
        #expect(volume.fits(DownloadChoice.parseBytes("1 GiB")))
        #expect(DownloadLocation(path: "/remote", free: nil).fits(1))
    }

    @Test func shelfSeparatesAnUpgradeFromTheCopyOnDisk() throws {
        let row = try JSONDecoder().decode(
            CompanionFilm.self,
            from: Data(
                """
                {"key":"library:8","type":"MOV","title":"火星救援","year":2015,"tmdbid":286217,
                 "local":true,"resolution":"4K","effect":"SDR","subscriptions":[{"id":11}],
                 "task":{"state":"running","resolution":"4K","effect":"HDR10","progress":62}}
                """.utf8))
        #expect(row.ownedSpec == "4K SDR")
        #expect(row.task?.target == "4K HDR10")
        #expect(row.released == "2015")
        #expect(row.mediaID == "286217")
    }

    @Test func downloadHistoryDoesNotProveOwnership() throws {
        let row = try JSONDecoder().decode(
            CompanionFilm.self,
            from: Data(
                """
                {"key":"MOV:5","title":"A","type":"MOV","resolution":"4K","task":{"state":"complete"}}
                """.utf8))
        #expect(row.local == nil)
        #expect(row.ownedSpec.isEmpty)
        #expect(row.task?.target == "下载完成")
    }

    @Test(arguments: [8, 9])
    func seasonOnlyCountsConfirmedEpisodes(count: Int) throws {
        let episodes = Dictionary(uniqueKeysWithValues: (1...count).map { (String($0), [String]()) })
        let data = try JSONSerialization.data(
            withJSONObject: [
                "local": true, "complete": true, "versions": [], "episodes": episodes,
            ] as [String: Any])
        let holdings = try JSONDecoder().decode(FilmHoldings.self, from: data)
        #expect(holdings.label(tv: true, season: 1, total: 10) == "S01 · \(count)/10")
        #expect(holdings.label(tv: true, season: 1, total: nil) == "S01 · \(count) 集")
        #expect(holdings.label(tv: true, season: 1, total: 5) == "S01 · \(count) 集")
    }

    @Test func partialLibraryDoesNotShowMisleadingCounts() throws {
        let data = Data(#"{"complete":false,"local":true,"versions":[],"episodes":{"1":[]}}"#.utf8)
        let holdings = try JSONDecoder().decode(FilmHoldings.self, from: data)
        #expect(holdings.label(tv: true, season: 1, total: 10).isEmpty)
    }

    @Test func acknowledgedDownloadsHaveOneStartEvent() throws {
        let data = Data(
            """
            {"id":8,"title":"A","revision":19,"state":"awaiting","unread":true,
             "events":[{"kind":"awaiting","time":2},{"kind":"submitted","time":1},{"kind":"match","time":0}]}
            """.utf8)
        let row = try JSONDecoder().decode(InboxItem.self, from: data)
        #expect(row.timeline.map(\.kind) == ["awaiting", "match"])
        #expect(row.action?.name == "开始下载")
    }

    @Test(arguments: ["running", "paused", "complete", "sorted", "ready", "conflict", "awaiting"])
    func onlyOfferActionsTheServerCanVerify(stage: String) throws {
        let data = Data(
            """
            {"id":8,"title":"A","revision":19,"state":"\(stage)","unread":true,
             "events":[{"kind":"\(stage)","time":1,"detail":""}],"live":{"progress":62,"speed":100}}
            """.utf8)
        let row = try JSONDecoder().decode(InboxItem.self, from: data)
        let actions = [
            "running": "pause", "paused": "resume", "complete": "organize", "sorted": "sync",
            "awaiting": "resume",
        ]
        #expect(row.action?.code == actions[stage])
        #expect(row.progress == 62)
    }
}
