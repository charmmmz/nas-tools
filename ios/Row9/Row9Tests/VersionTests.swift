import Foundation
import Testing

@testable import Row9

struct VersionTests {
    private func option(
        _ id: Int, group: String = "Orbit", media: String = "11", episode: String = "",
        kind: String = "MOV", seeds: Int = 42
    ) throws -> ReleaseOption {
        let remux = group == "Orbit"
        let row: [String: Any] = [
            "id": id, "tmdbid": media, "kind": kind, "episode": episode, "releasegroup": group,
            "torrent_name": "Film.2014.2160p.UHD.\(remux ? "Remux" : "BluRay").DV.HDR10.HEVC-TEST",
            "specs": ["res": "2160p", "hdr": "DV / HDR10", "codec": "HEVC",
                      "source": remux ? "UHD Remux" : "UHD Blu-ray", "basis": "release"],
            "audio_tags": [remux ? "TrueHD Atmos" : "DTS:X"], "seeders": seeds, "size": "67.8 GB",
        ]
        return try JSONDecoder().decode(ReleaseOption.self, from: JSONSerialization.data(withJSONObject: row))
    }

    @Test func matchesWebScoreAndLinkedWeights() throws {
        let orbit = try option(1)
        let luma = try option(2, group: "Luma", seeds: 75)
        let a = RecommendationScore(orbit, weight: 15)
        #expect(a.points == [.audio: 35, .resolution: 25, .range: 15, .seeds: 12, .source: 10])
        #expect(a.label == "97")
        #expect(RecommendationScore(luma, weight: 15).label == "98")
        #expect(RecommendationScore(orbit, weight: 5).label == "99")
        #expect(RecommendationScore(luma, weight: 5).label == "96")
        #expect(orbit.unsupported(by: nil).isEmpty)
        #expect(orbit.unsupported(by: PlaybackProfile()) == ["杜比视界", "TrueHD"])
    }

    @Test func missingTagsDoNotImplySDRorZeroSeeders() throws {
        let x = try JSONDecoder().decode(
            ReleaseOption.self,
            from: Data(#"{"id":1,"torrent_name":"Example.1080p","specs":{"res":"1080p"},"seeders":null,"audio_tags":["未标注"]}"#.utf8))
        #expect(x.specs[.range] == "未知")
        #expect(x.specs[.audio] == "未知")
        #expect(RecommendationScore(x, weight: 15).label == "15+")
        #expect(x.target.lookup == nil)
    }

    @Test(arguments: ["S01", "S01E01E02", "S01E01-E04", "S00E4", "S01E0", ""])
    func packsHaveNoSingleFile(_ ep: String) throws {
        #expect(try option(1, episode: ep, kind: "TV").target.lookup == nil)
    }

    @MainActor @Test func selectionIsBoundToOneTitleAndEpisode() throws {
        let session = CompanionSession(api: NastoolAPIClient(baseURL: URL(fileURLWithPath: "/")))
        let store = VersionStore(session: session, entry: VersionEntry(title: "Film", searchID: "selection"))
        let a = try option(1)
        let b = try option(2, group: "Luma")
        store.toggle(a)
        store.toggle(b)
        store.compare()
        store.showScore(a)
        store.back()
        #expect(store.page == .compare && store.current?.id == a.id)
        store.back()
        store.toggle(try option(3, media: "22"))
        #expect(store.selected.map(\.id) == [3])
        store.toggle(try option(4, media: "22", episode: "S02 E01", kind: "TV"))
        let ep = try option(5, media: "22", episode: "S02E02", kind: "TV")
        store.toggle(ep)
        #expect(store.selected.map(\.id) == [5])
        #expect(ep.target.lookup?.season == 2 && ep.target.lookup?.episode == 2)
        let shelf = try JSONDecoder().decode(
            FilmHoldings.self,
            from: Data(
                #"{"local":true,"complete":true,"versions":[],"episodes":{"1":[{"file":"other","folder":"/media"}],"2":[{"file":"target"}]}}"#
                    .utf8))
        #expect(ep.target.versions(in: shelf).first?.displayPath == "target")
        #expect(shelf.episodes["1"]?.first?.displayPath == "/media/other")
    }

    @Test func backendSpecsOverrideMisleadingNamesAndKeepBothAudioRoles() throws {
        let version = try JSONDecoder().decode(FilmHoldings.Version.self, from: Data("""
            {"file":"Film.720p.DV.AAC.mkv","specs":{"res":"2160p","hdr":"SDR","codec":"HEVC · 10 bit",
             "audio":"默认 · AAC\\n最佳 · DTS-HD MA"},"default_audio":"AAC","best_audio":"DTS-HD MA",
             "audio_tracks":[{"id":0,"label":"AAC","is_default":true},{"id":1,"label":"DTS-HD MA","is_best":true}]}
            """.utf8))
        let specs = VersionSpecs(version, server: "jellyfin")
        #expect(specs[.resolution] == "2160p")
        #expect(specs[.range] == "SDR")
        #expect(specs[.codec] == "HEVC · 10 bit")
        #expect(version.audioLines == ["默认 · AAC", "最佳 · DTS-HD MA"])
        #expect(specs[.audio] == "默认 · AAC\n最佳 · DTS-HD MA")
        let candidate = try JSONDecoder().decode(ReleaseOption.self, from: Data(
            #"{"id":1,"torrent_name":"Fake.4K.DV","specs":{"res":"720p","hdr":"SDR","basis":"release"}}"#.utf8))
        #expect(candidate.specs[.resolution] == "720p")
        #expect(candidate.specs[.range] == "SDR")
    }

    @Test func legacyPayloadDoesNotInventATrackOrParseTheFilename() throws {
        let file = try JSONDecoder().decode(FilmHoldings.Version.self, from: Data(
            #"{"file":"Film.4K.DV.mkv","audio":["English - AAC"]}"#.utf8))
        #expect(file.audioLines == ["English - AAC"])
        #expect(VersionSpecs(file, server: "emby")[.resolution] == "未知")
    }

    @Test func changingClientDiscardsDiskAndRename() throws {
        let bytes = Data(
            #"{"reference":"r","size":128,"profiles":[{"id":"p","label":"Test"}],"setting":"p","disks":[{"id":"d","free":120,"label":"Media"}],"disk":"d","method":"link","canOrganize":true,"rename":true,"ticket":"sample"}"#
                .utf8)
        let preview = try JSONDecoder().decode(DownloadPreview.self, from: bytes)
        #expect(preview.remaining == -8)
        #expect(!preview.permitted)
        let change = preview.options(changing: "setting", to: "second")
        #expect(change["disk"] == nil)
        #expect(change["rename"] as? Bool == false)
        #expect(change["ticket"] == nil)
    }
}
