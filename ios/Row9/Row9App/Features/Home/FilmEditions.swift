import SwiftUI

enum FilmFormat: String, Identifiable {
    case uhd, vision, hdr, plus, imax
    case atmos, thd, dd, ddp, dtsx, ma, thdatmos, ddpatmos

    var id: String { rawValue }
    var label: String {
        switch self {
        case .uhd: "4K UHD"
        case .vision: "Dolby Vision"
        case .hdr: "HDR10"
        case .plus: "HDR10+"
        case .imax: "IMAX Enhanced"
        case .atmos: "Dolby Atmos"
        case .thd: "Dolby TrueHD"
        case .dd: "Dolby Digital"
        case .ddp: "Dolby Digital Plus"
        case .dtsx: "DTS:X"
        case .ma: "DTS-HD MA"
        case .thdatmos: "Dolby TrueHD + Atmos"
        case .ddpatmos: "Dolby Digital Plus + Atmos"
        }
    }

    // Use the lettering width to align logos with different canvas padding.
    var ratio: CGFloat {
        switch self {
        case .uhd: 3.69
        case .vision: 6.74
        case .hdr: 3.2
        case .plus: 3.8
        case .imax: 4.4
        case .atmos: 7.08
        case .thd: 7.53
        case .dd: 6.9
        case .ddp: 8.94
        case .dtsx: 4.15
        case .ma: 5.06
        case .thdatmos: 11.54
        case .ddpatmos: 12.93
        }
    }
}

/// The formats of one file. Audio and carrier must describe the same track.
struct FilmFormats: Equatable {
    enum Picture: Equatable {
        case logo(FilmFormat)
        case text(String)

        var listLabel: String {
            switch self {
            case .logo(let mark): return mark.label
            case .text(let value):
                switch value.lowercased() {
                case "1080p": return "FHD"
                case "720p": return "HD"
                case "480p", "576p": return "SD"
                default: return value
                }
            }
        }
    }

    let resolution: Picture?
    let range: Picture?
    let enhanced: Bool
    let audio: FilmFormat?
    let episode: String?
    var hasPicture: Bool { resolution != nil || range != nil || enhanced }
    var isEmpty: Bool { !hasPicture && audio == nil }

    // The detail card keeps the precise resolution in its technical notes.
    var marks: [FilmFormat] {
        var result: [FilmFormat] = []
        if case .logo(let mark) = resolution { result.append(mark) }
        if case .logo(let mark) = range { result.append(mark) }
        if enhanced { result.append(.imax) }
        if let audio { result.append(audio) }
        return result
    }

    var text: String {
        guard !isEmpty else { return "" }
        var parts = [episode]
        if case .text(let value) = resolution { parts.append(value) }
        if case .text(let value) = range { parts.append(value) }
        return parts.compactMap { $0 }.joined(separator: " · ")
    }

    init(resolution: String?, effect: String?, enhanced: Bool?, sound: String?, carrier: String?,
         audioLabel: String? = nil, episode: Int? = nil) {
        let uhd = ["4k", "2160p"].contains(resolution?.lowercased() ?? "")
        self.resolution = uhd ? .logo(.uhd) : resolution?.filmText.map(Picture.text)
        switch effect?.lowercased() {
        case "vision", "dv", "dolby vision": range = .logo(.vision)
        case "hdr", "hdr10": range = .logo(.hdr)
        case "plus", "hdr10+": range = .logo(.plus)
        case "sdr": range = .text("SDR")
        default: range = effect?.filmText.map(Picture.text)
        }
        self.enhanced = enhanced == true
        audio = Self.audio(sound, carrier, audioLabel)
        self.episode = episode.map { String(format: "E%02d", $0) }
    }

    private static func audio(_ sound: String?, _ carrier: String?, _ label: String?) -> FilmFormat? {
        // Older search responses carry a normalized, dot-separated single-track label.
        // Never search the title, file path or a different track for a matching codec.
        guard let code = sound?.filmText ?? carrier?.filmText else {
            guard let label else { return nil }
            let fields = label.components(separatedBy: " · ")
            if fields.contains("DTS:X") { return .dtsx }
            let atmos = fields.contains("Dolby Atmos")
            if fields.contains("TrueHD") { return atmos ? .thdatmos : .thd }
            if fields.contains("DD+") { return atmos ? .ddpatmos : .ddp }
            if fields.contains("Dolby Digital") { return .dd }
            if fields.contains("DTS-HD MA") { return .ma }
            return atmos ? .atmos : nil
        }
        switch (code, carrier) {
        case ("atmos", "thd"): return .thdatmos
        case ("atmos", "ddp"): return .ddpatmos
        default:
            guard let kind = FilmFormat(rawValue: code),
                [.atmos, .thd, .dd, .ddp, .ma, .dtsx].contains(kind) else { return nil }
            return kind
        }
    }
}

extension CompanionFilm {
    var listFormats: FilmFormats? {
        guard local == true, !isTV || spec_episode != nil else { return nil }
        let formats = FilmFormats(
            resolution: resolution, effect: effect, enhanced: enhanced, sound: sound, carrier: carrier,
            audioLabel: default_audio?.filmText ?? best_audio, episode: isTV ? spec_episode : nil)
        return formats.isEmpty ? nil : formats
    }
}

extension FilmHoldings {
    func listFormats(tv: Bool) -> FilmFormats? {
        guard local else { return nil }
        if tv {
            guard complete else { return nil }
            for number in episodes.keys.compactMap(Int.init).sorted() {
                for version in episodes[String(number)] ?? [] {
                    let formats = version.formats(episode: number, forList: true)
                    if !formats.isEmpty { return formats }
                }
            }
            return nil
        }
        return versions.lazy.map { $0.formats(forList: true) }.first { !$0.isEmpty }
    }
}

extension FilmHoldings.Version {
    func formats(episode: Int? = nil, forList: Bool = false) -> FilmFormats {
        // The detail card can annotate inferred audio, but the list has no such note.
        let omitAudio = forList && inferred?.contains("audio") == true
        return FilmFormats(resolution: resolution, effect: effect?.filmText ?? range, enhanced: enhanced,
                           sound: omitAudio ? nil : sound, carrier: omitAudio ? nil : carrier,
                           audioLabel: omitAudio ? nil : (default_audio?.filmText ?? best_audio),
                           episode: episode)
    }

    var marks: [FilmFormat] { formats().marks }
}

/// Keep each file's picture and sound together. A wrapped row needs no divider.
struct FilmListFormats: View {
    let formats: FilmFormats
    @ScaledMetric(relativeTo: .caption) private var markSize: CGFloat = 10.8
    private var scale: CGFloat { min(markSize, 14) }
    private var cap: CGFloat { scale * 12.02 / 15.66 }
    private var height: CGFloat { scale * (formats.enhanced ? 2.5 : 1.76) }

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 9) {
                picture
                if let audio = formats.audio {
                    if formats.hasPicture {
                        Rectangle().fill(Cinema.quiet.opacity(0.45))
                            .frame(width: 0.6, height: scale * 0.93)
                            .alignmentGuide(.firstTextBaseline) { [cap] d in (d.height + cap) / 2 }
                            .accessibilityHidden(true)
                    }
                    mark(audio)
                }
            }
            HomeRatingFlowLayout(spacing: 9) {
                picture
                if let audio = formats.audio { mark(audio) }
            }
        }
        .foregroundStyle(Cinema.mark)
    }

    @ViewBuilder private var picture: some View {
        if let resolution = formats.resolution { badge(resolution) }
        if let range = formats.range { badge(range) }
        if formats.enhanced { mark(.imax) }
    }

    @ViewBuilder private func badge(_ value: FilmFormats.Picture) -> some View {
        switch value {
        case .logo(let logo): mark(logo)
        case .text(let original):
            Text(value.listLabel)
                .font(.system(size: scale * 11.8 / 10.8, weight: .semibold)).tracking(-0.15)
                .fixedSize().frame(height: height)
                .offset(x: original == "SDR" ? -0.85 : -1)
                .accessibilityLabel(original)
        }
    }

    private func mark(_ name: FilmFormat) -> some View {
        // Dolby and UHD reserve space for descenders. DTS:X uses a square 24-unit canvas.
        let dts = name == .dtsx
        let canvas = dts ? cap * 24 / (14.393 - 9.08) : scale
        let width = dts ? canvas : scale * name.ratio
        let center = dts ? 9.08 / 24 * canvas + cap / 2 : cap / 2
        let stacked = name == .imax || name == .ma
        return Image("format-" + name.rawValue)
            .renderingMode(.template).resizable().scaledToFit()
            .frame(width: width, height: stacked ? height : canvas)
            .offset(y: stacked ? 0 : canvas / 2 - center - 0.22)
            .frame(width: dts ? width * 20 / 24 : width, height: height)
            .alignmentGuide(.firstTextBaseline) { [cap] d in (d.height + cap) / 2 }
            .accessibilityLabel(name.label)
    }
}

struct FilmFormatLine: View {
    let marks: [FilmFormat]
    let scale: CGFloat
    let spacing: CGFloat

    var body: some View {
        let rowHeight = scale * (marks.contains(.imax) ? 2.5 : 1.8)
        HomeRatingFlowLayout(spacing: spacing) {
            ForEach(marks) { mark in
                Image("format-" + mark.rawValue)
                    .renderingMode(.template).resizable().scaledToFit()
                    .frame(width: scale * mark.ratio, height: scale * 5)
                    .scaleEffect(mark == .dtsx ? 1.19 : 1)
                    .frame(height: rowHeight).clipped()
                    .foregroundStyle(Cinema.mark)
                    .accessibilityLabel(mark.label)
            }
        }
    }
}

struct FilmEditions: View {
    let holdings: FilmHoldings
    @State private var expanded = false
    @ScaledMetric(relativeTo: .footnote) private var height: CGFloat = 14

    var body: some View {
        let versions = holdings.versions
        VStack(alignment: .leading, spacing: 0) {
            if !versions.isEmpty { edition(0) }
            if versions.count >= 2 { edition(1) }
            if versions.count > 2 {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(2..<versions.count, id: \.self) { number in
                        edition(number)
                    }
                }
                .cinemaReveal(expanded)
            }
            if !holdings.complete {
                Text("未能获取完整版本信息").font(.caption).foregroundStyle(Cinema.quiet).padding(.top, 13)
            }
            if versions.count > 2 {
                CinemaDisclosureButton(
                    expanded: $expanded,
                    title: expanded ? "收起 \(versions.count) 个版本" : "全部 \(versions.count) 个版本"
                )
                .accessibilityIdentifier("detail.moreEditions")
            }
        }
    }

    @ViewBuilder private func edition(_ index: Int) -> some View {
        if index > 0 { Divider().padding(.vertical, 13) }
        let version = holdings.versions[index]
        let formats = version.formats()
        let note = filmLine(formats.text, version.codec, version.size)
        VStack(alignment: .leading, spacing: 10) {
            ViewThatFits(in: .horizontal) {
                HStack {
                    provider(index)
                    Spacer(minLength: 12)
                    Text(note).fixedSize()
                }
                VStack(alignment: .leading, spacing: 5) {
                    provider(index)
                    Text(note)
                }
            }.font(.footnote).foregroundStyle(Cinema.quiet)
            if !formats.marks.isEmpty {
                FilmFormatLine(marks: formats.marks, scale: min(height, 17), spacing: 12)
            }
            if let note = version.inference_note?.nilIfEmpty {
                Text("推断项 · \(note)").font(.caption).foregroundStyle(Cinema.quiet)
            }
        }
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private func provider(_ index: Int) -> some View {
        let server = holdings.server?.lowercased()
        HStack(spacing: 6) {
            if server == "jellyfin" || server == "emby" {
                MediaServerBrandLabel(mediaServer: server)
            } else {
                Text(holdings.server?.nilIfEmpty ?? "媒体库")
            }
            if holdings.versions.count > 1 { Text("·  版本 \(index + 1)") }
        }.foregroundStyle(Cinema.mark).font(.subheadline.weight(.semibold))
    }
}
