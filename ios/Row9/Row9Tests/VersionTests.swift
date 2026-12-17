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

    @Test func audioGroupsKeepTitlesAndIsolateCommentary() throws {
        let file = try JSONDecoder().decode(FilmHoldings.Version.self, from: Data("""
            {"audio_tracks":[
              {"id":0,"label":"英语 · DTS:X","language":"eng","codec":"DTS-HD MA","spatial":"DTS:X",
               "title":"Original","channel_label":"7.1","is_best":true,"lossless":true},
              {"id":1,"label":"国语","language":"cmn","codec":"DD+","channels":6,"is_default":true},
              {"id":2,"label":"粤语","language":"yue","codec":"DD+","layout":"5.1(side)"},
              {"id":3,"label":"粤语评论","codec":"DD+","channel_label":"5.1","commentary":true},
              {"id":4,"label":"另一条","codec":"DD+","channels":2},
              {"id":5,"label":"Isolated Score","language":"zxx","codec":"Dolby Digital","channels":6}]}
            """.utf8))
        let audio = FilmAudioGroups(file)
        #expect(audio.primary?.id == 1)
        #expect(audio.groups.map { $0.map(\.id) } == [[0], [1, 2], [4], [5]])
        #expect(audio.groups.last?.first?.track.languageNameOrIndex == "音轨 6")
        #expect(audio.groups.first?.first?.track.mark == .dtsx)
        #expect(audio.groups.first?.first?.title == "Original")
        #expect(audio.comments.map(\.id) == [3])
        #expect(audio.primary?.languageNameOrIndex == "普通话")
        #expect(FilmAudioGroups.isCommentaryTitle("English Commentary #1"))
        #expect(!FilmAudioGroups.isCommentaryTitle("Restored Mono Mix"))
    }

    @Test func defaultFlacAndAlternateAtmosAreDifferentTracks() throws {
        let file = try JSONDecoder().decode(FilmHoldings.Version.self, from: Data("""
            {"resolution":"4K","effect":"hdr","sound":"atmos","carrier":"thd","audio_tracks":[
              {"id":0,"title":"Unrestored Mono Mix","label":"英语","codec":"FLAC","channels":1,"language":"eng",
               "is_default":true,"lossless":true,"bitrate":480000},
              {"id":1,"title":"Restored Mono Mix","label":"英语","codec":"FLAC","channels":1,"language":"eng",
               "lossless":true,"bitrate":480000},
              {"id":2,"label":"最佳","codec":"TrueHD","spatial":"Dolby Atmos","channels":8,"is_best":true},
              {"id":3,"title":"Isolated Score","label":"zxx","language":"zxx","codec":"Dolby Digital","channels":6},
              {"id":4,"label":"Unknown","language":"zxx","codec":"Dolby Digital","channels":6}]}
            """.utf8))
        let audio = FilmAudioGroups(file)
        #expect(file.formats().audio == nil)
        #expect(file.formats().codec == "FLAC")
        #expect(audio.groups[1].first?.track.mark == .thdatmos)
        let english = FilmAudioGroups.languages(audio.groups[0])
        #expect(english.map(\.label) == ["英语 ×2"])
        #expect(english[0].status == "默认")
        #expect(english[0].rows.map(\.title) == ["Unrestored Mono Mix", "Restored Mono Mix"])
        #expect(english[0].rows[0].track.description == "默认 · 英语 · 无损 · 480 kbps")
        #expect(FilmAudioGroups.languages(audio.groups[2]).map(\.label) == ["独立配乐", "音轨 5"])
    }

    @Test func releaseMarksRespectDeclaredFormats() {
        let marks = FilmFormats.release(resolution: "1080p", range: "DV / HDR10", audio: "DD+ Atmos 5.1")
        #expect(marks.resolutionMark == .fhd)
        #expect(marks.range == .logo(.vision))
        #expect(marks.secondaryRange == .logo(.hdr))
        #expect(marks.audio == .ddpatmos)
        #expect(marks.channels == "5.1")
        let mixed = FilmFormats.release(resolution: nil, range: "HDR", audio: "TrueHD / Dolby Atmos")
        #expect(mixed.audio == nil)
        #expect(mixed.range == .text("HDR"))
        #expect(FilmFormats.release(resolution: nil, range: "未知", audio: "未标注").isEmpty)
    }

    @Test func tracksKeepMissingFieldsAndSubtitleFlagsDistinct() throws {
        let file = try JSONDecoder().decode(FilmHoldings.Version.self, from: Data("""
            {"file":"Movie.Atmos.mkv","audio":["Audio 1","Audio 2","English Commentary"],
             "audio_tracks":[{"id":0,"label":"AAC","codec":"AAC"},{"id":1,"label":"AAC","codec":"AAC"},
                             {"id":2,"label":"English"}],
             "subtitles":[{"label":"Chinese Simplified","format":"SRT","external":true,"forced":true},
                          {"label":"English - PGS","language":"eng","external":false,"sdh":true},
                          {"label":"中文","external":false,"commentary":true}]}
            """.utf8))
        let audio = FilmAudioGroups(file)
        #expect(audio.groups.count == 2)
        #expect(audio.primary?.mark == nil)
        #expect(audio.primary?.is_default == nil)
        #expect(audio.comments.first?.title == "English Commentary")
        let subs = try #require(file.subtitles)
        #expect(subs.map(\.name) == ["简中", "英语", "中文"])
        let captions = FilmSubtitleGroups(subs)
        #expect(captions.preview == "简中 · 英语")
        #expect(captions.main.map(\.details) == [["强制 · SRT"], ["听障 · PGS"]])
        #expect(captions.comments.map(\.name) == ["中文"])
        #expect(subs.first?.summary == "SRT · 外挂 · 强制")
        #expect(subs[1].summary == "PGS · 内嵌 · 听障")
        #expect(subs.last?.isCommentary == true)
    }

    @Test func subtitleRowsKeepEachKindTogetherAndSeparateCommentary() throws {
        let tracks = try JSONDecoder().decode([FilmHoldings.Version.Subtitle].self, from: Data("""
            [{"label":"English SDH","format":"SRT","external":false},
             {"label":"English","format":"subrip","external":true},
             {"label":"English","format":"SRT","external":false},
             {"label":"English","format":"pgssub","external":false,"sdh":true},
             {"label":"French","language":"fra","format":"hdmv_pgs_subtitle","external":false},
             {"label":"English Commentary #2","format":"SRT","external":false}]
            """.utf8))
        let groups = FilmSubtitleGroups(tracks)
        #expect(groups.main.map(\.name) == ["英语"])
        #expect(groups.main.first?.details == ["SRT", "听障 · SRT / PGSSUB"])
        #expect(groups.main.first?.tracks.count == 4)
        #expect(groups.other.first?.details == ["PGS"])
        #expect(groups.comments.first?.details == ["SRT · 评论 2"])
        #expect(FilmSubtitleGroups([tracks[4]]).preview == "法语")
    }

    @Test func compactFileSummaryPreservesVideoDetailsAndSourceAttribution() throws {
        let file = try JSONDecoder().decode(FilmHoldings.Version.self, from: Data("""
            {"file":"Sample.mkv","inferred":["source"],"source":"蓝光","range":"DV / HDR10",
             "effect":"vision","codec":"HEVC","resolution":"4K",
             "video_detail":"3840 × 1600 · 10 bit · 23.976 fps · 20.14 Mbps"}
            """.utf8))
        #expect(file.videoLines.mark == .vision)
        #expect(file.videoLines.summary == "HEVC · 2160p")
        #expect(file.videoLines.detail == "DV / HDR10 · 3840 × 1600 · 10 bit · 23.976 fps · 20.14 Mbps")
        #expect(file.containerLabel == "MKV")
        #expect(file.onlySourceInferred)
    }

    @Test func videoRowsShowOnlyKnownFormats() throws {
        let files = try JSONDecoder().decode([FilmHoldings.Version].self, from: Data("""
            [{"effect":"hdr","codec":"HEVC","resolution":"4K"},
             {"effect":"sdr","resolution":"1080p"}, {"effect":"plus"},
             {"video_detail":"1920 × 800"}, {"file":"Fake.DV.Atmos.mkv"}]
            """.utf8))
        #expect(files.map { $0.videoLines.mark } == [.hdr, nil, .plus, nil, nil])
        #expect(files.map { $0.videoLines.summary } == ["HEVC · 2160p", "SDR · 1080p", nil, "1920 × 800", "暂无信息"])
        #expect(files.allSatisfy { $0.videoLines.detail == nil })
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
