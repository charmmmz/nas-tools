import Foundation

private func languageName(_ code: String?) -> String? {
    guard let code = code?.lowercased().filmText else { return nil }
    switch code {
    case "und", "mis", "mul": return nil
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

    var videoLines: (summary: String, detail: String?) {
        let parts = video_detail?.components(separatedBy: " · ") ?? []
        let visible = parts.filter { $0.contains("×") || $0.hasSuffix(" fps") }
        let extra = parts.filter { !visible.contains($0) }
        let rangeNote = range?.contains("/") == true ? range : nil
        let detail = filmLine(rangeNote, extra.joined(separator: " · "))
        if visible.isEmpty { return (detail, nil) }
        return (visible.joined(separator: " · "), detail.filmText)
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
    private struct GroupKey: Hashable {
        let format, channels: String
        let lossless: Bool?
    }

    struct Row: Identifiable {
        let track: Track
        let title: String
        var id: Int { track.id }
        var isCommentary: Bool {
            track.commentary ?? (title.firstMatch(of: /(?i)commentary|评论音轨|解说音轨|講評/) != nil)
        }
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
            let key = GroupKey(format: t.formatLabel, channels: t.channelText, lossless: t.lossless)
            if let i = offsets[key] {
                result[i].append(row)
            } else {
                if !key.format.isEmpty, !key.channels.isEmpty { offsets[key] = result.count }
                result.append([row])
            }
        }
        groups = result
    }
}

extension FilmHoldings.Version.Subtitle {
    static let preferredLanguages = ["简中", "繁中", "英语", "中文", "粤语", "简英双语", "繁英双语", "双语字幕"]

    static func preview(_ tracks: [Self]) -> String {
        let available = Set(tracks.filter { !$0.isCommentary }.map(\.name))
        let names = preferredLanguages.filter { available.contains($0) }
        let preview = (names.isEmpty ? available.sorted() : names).prefix(2)
        return filmLine(preview.joined(separator: " · "), "\(tracks.count) 条")
    }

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
        default: return languageName(language) ?? label.filmText ?? "语言未知"
        }
    }

    var isCommentary: Bool { commentary == true || label.contains(/(?i)commentary|评论字幕|讲评/) }

    var summary: String {
        let codec = format?.filmText ?? label.firstMatch(of: /(?i)\b(PGS|SRT|ASS|SSA|VTT|SUBRIP)\b/).map { String($0.0) }
        return filmLine(codec?.uppercased().replacingOccurrences(of: "SUBRIP", with: "SRT"),
                        external ? "外挂" : "内嵌",
                        sdh == true || label.contains(/(?i)\bsdh\b|hearing impaired|听障/) ? "听障" : nil,
                        forced == true || label.contains(/(?i)\bforced\b|强制/) ? "强制" : nil)
    }
}
