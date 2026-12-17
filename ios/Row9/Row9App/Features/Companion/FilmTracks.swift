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

    struct Row: Identifiable {
        let track: Track
        let title: String
        let language: String?
        let isCommentary: Bool
        let isScore: Bool

        var id: Int { track.id }
        var name: String { language ?? "音轨 \(id + 1)" }
        var best: Bool { !isScore && !isCommentary && track.is_best == true }
        var preferred: Bool { track.is_default == true }
        var rank: Int { best ? 0 : preferred ? 1 : 2 }

        init(track: Track, raw: String?) {
            self.track = track
            language = languageName(track.language)
            let original = [track.title, raw].compactMap { $0?.trimmingCharacters(in: .whitespacesAndNewlines) }
                .first { !$0.isEmpty && $0 != "未标注" }
            let description = original ?? track.label
            isCommentary = track.commentary ?? FilmAudioGroups.isCommentaryTitle(description)
            isScore = !isCommentary && description.contains(/(?i)\bisolated (?:score|music)\b|独立配乐/)
            let format = filmLine(track.codec, track.spatial)
            title = original ?? format.filmText ?? track.label
        }

        var mix: String? {
            if isScore { return "独立配乐" }
            if isCommentary { return name + "评论" }
            if title.contains(/(?i)\b(?:unrestored|original) (?:mono |stereo )?mix\b|原始混音/) { return "原始混音" }
            if title.contains(/(?i)\brestored (?:mono |stereo )?mix\b|修复混音/) { return "修复混音" }
            if title.contains(/公映配音|公映版/) { return "公映版" }
            if title.contains(/电视配音|电视版/) { return "电视版" }
            return nil
        }

        var quality: String {
            let rate: String?
            if let bitrate = track.bitrate, bitrate > 0 {
                rate = bitrate >= 1_000_000 ? String(format: "%.2f Mbps", Double(bitrate) / 1_000_000)
                    : "\(bitrate / 1000) kbps"
            } else {
                rate = track.label.firstMatch(of: /(?i)[\d.]+\s*[mk]bps/).map { String($0.0) }
            }
            return filmLine(track.lossless == true ? "无损" : nil, rate)
        }
    }

    struct Section: Identifiable {
        let title: String?
        let rows: [Row]
        var id: Int { rows[0].id }
    }

    let sections: [Section]
    let primary: Track?
    let summary: String
    let unknownDefault: Bool

    init(_ file: FilmHoldings.Version) {
        let rows = (file.audio_tracks ?? []).enumerated().map { index, track in
            let raw = file.audio.flatMap { $0.indices.contains(index) ? $0[index] : nil }
            return Row(track: track, raw: raw)
        }
        let main = rows.filter { !$0.isCommentary && !$0.isScore }.sorted { $0.rank < $1.rank }
        primary = main.first?.track
        unknownDefault = !rows.isEmpty && !rows.contains(where: \.preferred)
        let count = Set(main.compactMap(\.language)).count
        summary = filmLine(count > 1 ? "\(count) 种语言" : nil, "\(rows.count) 条")

        // Language headings are only useful for multiple mixes. Preserve every stream ID.
        let languages = Dictionary(grouping: main, by: \.name)
        var result: [Section] = []
        var singles: [Row] = []
        for row in main {
            guard let tracks = languages[row.name], tracks.first?.id == row.id else { continue }
            if tracks.count == 1 {
                singles.append(row)
            } else {
                result.append(Section(title: row.name, rows: tracks))
            }
        }
        if !singles.isEmpty {
            let first = singles.first?.id == main.first?.id
            result.insert(Section(title: nil, rows: singles), at: first ? 0 : result.count)
        }
        let scores = rows.filter(\.isScore)
        let comments = rows.filter(\.isCommentary)
        if !scores.isEmpty || !comments.isEmpty {
            let title = scores.isEmpty ? "评论音轨" : comments.isEmpty ? "独立配乐" : "配乐与评论"
            result.append(Section(title: title, rows: scores + comments))
        }
        sections = result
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
