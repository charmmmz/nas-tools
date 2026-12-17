import Foundation

private func languageName(_ code: String?) -> String? {
    guard let code = code?.lowercased().filmText else { return nil }
    switch code {
    case "und", "mis", "mul", "zxx": return nil
    case "eng", "en": return "英语"
    case "chi", "zho", "zh": return "中文"
    case "cmn": return "普通话"
    case "yue": return "粤语"
    case "fra", "fre": return "法语"
    case "deu", "ger": return "德语"
    case "jpn": return "日语"
    case "kor": return "韩语"
    default: return Locale(identifier: "zh_CN").localizedString(forLanguageCode: code)
    }
}

extension FilmHoldings.Version {
    var onlySourceInferred: Bool {
        inferred == ["source"] || (inferred == nil && inference_note == "片源")
    }

    var containerLabel: String? {
        guard let file else { return nil }
        let suffix = (file as NSString).pathExtension
        guard suffix.wholeMatch(of: /[a-zA-Z0-9]{2,6}/) != nil else { return nil }
        return suffix.uppercased()
    }

    var videoLines: (mark: FilmFormat?, summary: String?, detail: String?) {
        let mark: FilmFormat?
        if case .logo(let logo) = formats().range { mark = logo } else { mark = nil }
        let rangeLabel = mark == nil ? (range?.filmText ?? effect?.uppercased()) : nil
        let pixels = resolution?.lowercased() == "4k" ? "2160p" : resolution
        let summary = filmLine(rangeLabel, codec, pixels).filmText
        let rangeNote = mark != nil && range?.contains("/") == true ? range : nil
        let detail = filmLine(rangeNote, video_detail).filmText
        if mark == nil && summary == nil { return (nil, detail ?? "暂无信息", nil) }
        return (mark, summary, detail)
    }
}

extension FilmHoldings.Version.AudioTrack {
    var languageNameOrIndex: String { languageName(language) ?? "音轨 \(id + 1)" }

    var channelText: String {
        if let channel_label { return channel_label }
        let value = layout?.split(separator: "(").first.map(String.init) ?? ""
        if value.first?.isNumber == true { return value }
        guard let channels, channels > 0 else { return value }
        return [1: "1.0", 2: "2.0", 6: "5.1", 8: "7.1"][channels] ?? "\(channels) 声道"
    }

    var mark: FilmFormat? {
        // Only combine the carrier and spatial format of this particular track.
        FilmFormats.audioMark(fields: [codec, spatial].compactMap { $0 })
    }

    var formatLabel: String { mark?.label ?? codec?.filmText ?? spatial ?? "" }
}

struct FilmAudioGroups {
    typealias Track = FilmHoldings.Version.AudioTrack
    static func isCommentaryTitle(_ title: String) -> Bool {
        title.contains(/(?i)commentary|评论音轨|解说音轨|講評/)
    }

    private struct GroupKey: Hashable {
        let codec, spatial, channels: String
        let lossless: Bool?
    }

    struct Row: Identifiable {
        let track: Track
        let title: String
        var id: Int { track.id }
        var isCommentary: Bool {
            track.commentary ?? FilmAudioGroups.isCommentaryTitle(title)
        }
    }

    struct Language: Identifiable {
        let id: Int
        let name: String
        var rows: [Row]
        var label: String { rows.count == 1 ? name : "\(name) ×\(rows.count)" }
        var status: String? {
            if rows.contains(where: { $0.track.is_default == true }) { return "默认" }
            if rows.contains(where: { $0.track.is_best == true }) { return "最佳" }
            return nil
        }
    }

    static func languages(_ rows: [Row]) -> [Language] {
        var languages: [Language] = []
        for row in rows {
            let score = row.title.contains(/(?i)\bisolated (?:score|music)\b|独立配乐/)
            let name = score ? "独立配乐" : row.track.languageNameOrIndex
            if let i = languages.firstIndex(where: { $0.name == name }) {
                languages[i].rows.append(row)
            } else {
                languages.append(Language(id: row.id, name: name, rows: [row]))
            }
        }
        return languages
    }

    let groups: [[Row]]
    let comments: [Row]
    let primary: Track?

    init(_ file: FilmHoldings.Version) {
        let rows = (file.audio_tracks ?? []).enumerated().map { index, track in
            let raw = file.audio.flatMap { $0.indices.contains(index) ? $0[index] : nil }
            return Row(track: track, title: track.title?.filmText ?? raw?.filmText ?? track.label)
        }
        let main = rows.filter { !$0.isCommentary }
        comments = rows.filter(\.isCommentary)
        primary = rows.first { $0.track.is_default == true }?.track
            ?? main.first { $0.track.is_best == true }?.track ?? main.first?.track ?? comments.first?.track

        // Preserve source order and individual labels. Unknown formats or layouts stay separate.
        var result: [[Row]] = []
        var offsets: [GroupKey: Int] = [:]
        for row in main {
            let t = row.track
            let key = GroupKey(codec: t.codec ?? "", spatial: t.spatial ?? "",
                               channels: t.channelText, lossless: t.lossless)
            if let i = offsets[key] {
                result[i].append(row)
            } else {
                if !key.codec.isEmpty, !key.channels.isEmpty { offsets[key] = result.count }
                result.append([row])
            }
        }
        groups = result
    }
}

extension FilmHoldings.Version.Subtitle {
    static let preferredLanguages = ["简中", "繁中", "英语", "中文", "粤语", "简英双语", "繁英双语", "双语字幕"]

    var name: String {
        let description = (label + " " + (language ?? "")).lowercased()
        switch description {
        case _ where description.contains(/简英|簡英/): return "简英双语"
        case _ where description.contains("繁英"): return "繁英双语"
        case _ where description.contains(/中英|雙語|双语/): return "双语字幕"
        case _ where description.contains(/zh[-_]cn|\bhans\b|\bchs\b|[简簡]中|简体|簡體|simplified/): return "简中"
        case _ where description.contains(/zh[-_](tw|hk)|\bhant\b|\bcht\b|繁中|繁体|繁體|traditional/): return "繁中"
        case _ where description.contains(/粤语|粵語|cantonese/): return "粤语"
        case _ where description.contains(/英语|英文|\benglish\b/): return "英语"
        case _ where description.contains(/中文|\bchinese\b/): return "中文"
        default: return languageName(language) ?? label.filmText ?? "语言未知"
        }
    }

    var isCommentary: Bool { commentary == true || label.contains(/(?i)commentary|评论字幕|讲评/) }

    var codec: String? {
        let value = format?.filmText ?? label.firstMatch(of: /(?i)\b(PGS|SRT|ASS|SSA|VTT|SUBRIP)\b/).map { String($0.0) }
        switch value?.uppercased() {
        case "SUBRIP": return "SRT"
        case "HDMV_PGS_SUBTITLE": return "PGS"
        default: return value?.uppercased()
        }
    }

    var kind: String {
        filmLine(sdh == true || label.contains(/(?i)\bsdh\b|hearing impaired|听障/) ? "听障" : nil,
                 forced == true || label.contains(/(?i)\bforced\b|强制/) ? "强制" : nil)
    }

    var summary: String {
        filmLine(codec, external ? "外挂" : "内嵌", kind)
    }
}

/// As on the web, keep the ordinary, SDH and forced formats distinct within each language.
struct FilmSubtitleGroups {
    typealias Track = FilmHoldings.Version.Subtitle

    struct Row: Identifiable {
        let name: String
        let tracks: [Track]
        var id: String { name }
        var details: [String] {
            if tracks.first?.isCommentary == true {
                return tracks.map { track in
                    let number = track.label.firstMatch(of: /(?i)commentary\s*#?(\d+)/)?.1
                    return filmLine(track.codec, number.map { "评论 \($0)" })
                }.filter { !$0.isEmpty }.uniquedInOrder()
            }
            var kinds: [String: [String]] = [:]
            var order: [String] = []
            for track in tracks {
                let kind = track.kind
                if kinds[kind] == nil { order.append(kind) }
                kinds[kind, default: []].append(track.codec ?? "")
            }
            return order.sorted { $0.count < $1.count }.compactMap { kind in
                let formats = (kinds[kind] ?? []).filter { !$0.isEmpty }.uniquedInOrder()
                return filmLine(kind, formats.joined(separator: " / ")).filmText
            }
        }
    }

    let main, other, comments: [Row]
    var preview: String {
        let visible = main.isEmpty ? other : main
        return visible.isEmpty ? "评论字幕" : visible.prefix(3).map(\.name).joined(separator: " · ")
    }

    init(_ tracks: [Track]) {
        let normal = tracks.filter { !$0.isCommentary }
        let commentary = tracks.filter(\.isCommentary)
        let languages = normal.map(\.name).uniquedInOrder()
        let preferred = Track.preferredLanguages
        let groups = Dictionary(grouping: normal, by: \.name)
        main = preferred.compactMap { name in groups[name].map { Row(name: name, tracks: $0) } }
        other = languages.filter { !preferred.contains($0) }.map { Row(name: $0, tracks: groups[$0] ?? []) }
        let byLanguage = Dictionary(grouping: commentary, by: \.name)
        comments = commentary.map(\.name).uniquedInOrder().map { Row(name: $0, tracks: byLanguage[$0] ?? []) }
    }
}

private extension Array where Element == String {
    func uniquedInOrder() -> [String] {
        var seen = Set<String>()
        return filter { seen.insert($0).inserted }
    }
}
