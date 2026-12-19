import SwiftUI

enum FilmFormat: String, Identifiable, CaseIterable {
    case uhd, fhd, hd, sd, vision, hdr, plus, imax
    case atmos, thd, dd, ddp, dtsx, ma, thdatmos, ddpatmos

    var id: String { rawValue }
    var label: String {
        switch self {
        case .uhd: "4K UHD"
        case .fhd: "FHD"
        case .hd: "HD"
        case .sd: "SD"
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
}

// Xcode bundles the same file as Vue. Dimensions are in em unless explicitly named Points.
struct FilmMarkMetrics: Decodable {
    struct Frame: Decodable {
        let width: CGFloat
        let height, zoom, canvasHeight, offsetY: CGFloat?
    }

    struct Compact: Decodable {
        struct Override: Decodable {
            let width, zoom, canvasHeight, top, margin: CGFloat?
        }
        let capHeight: CGFloat
        let swiftUIBaselineOffsetPoints: CGFloat
        let overrides: [String: Override]
    }

    let formats, tracks: [String: Frame]
    let lossless: Frame
    let list: Compact

    static let shared: FilmMarkMetrics? = {
        guard let url = Bundle.main.url(forResource: "format-metrics", withExtension: "json"),
              let data = try? Data(contentsOf: url) else { return nil }
        return try? JSONDecoder().decode(FilmMarkMetrics.self, from: data)
    }()
}

struct FilmMarkArtwork: View {
    let asset: String
    let label: String
    let metrics: FilmMarkMetrics.Frame
    let scale: CGFloat
    var ink: Color = Cinema.mark

    var body: some View {
        let height = metrics.height ?? 1
        let width = scale * metrics.width
        Image(asset)
            .renderingMode(.template).resizable().scaledToFit()
            .frame(width: width * (metrics.zoom ?? 1), height: scale * (metrics.canvasHeight ?? height))
            .frame(width: width, height: scale * height)
            .clipped()
            .offset(y: scale * (metrics.offsetY ?? 0))
            .foregroundStyle(ink)
            .accessibilityLabel(label)
    }
}

/// The formats of one file. Audio and carrier must describe the same track.
struct FilmFormats: Equatable {
    enum Picture: Equatable {
        case logo(FilmFormat)
        case text(String)

        var label: String {
            switch self {
            case .logo(let mark): mark.label
            case .text(let value): value
            }
        }
    }

    let resolution: Picture?
    // Posters and lists share wordmarks. Edition details retain the original resolution.
    let resolutionMark: FilmFormat?
    private(set) var range: Picture?
    private(set) var secondaryRange: Picture?
    let enhanced: Bool
    private(set) var audio: FilmFormat?
    var codec: String?
    var channels: String?
    let episode: String?
    var hasPicture: Bool { resolution != nil || range != nil || enhanced }
    var hasSound: Bool { audio != nil || codec != nil }
    var isEmpty: Bool { !hasPicture && !hasSound }

    mutating func setAudio(_ mark: FilmFormat?, fallback: String?, channels: String? = nil) {
        audio = mark
        codec = mark == nil ? fallback?.filmText : nil
        self.channels = channels
    }

    // Reserve one spot beside the resolution. HDR takes precedence over IMAX.
    var posterEffect: FilmFormat? {
        if case .logo(let mark) = range { return mark }
        return enhanced ? .imax : nil
    }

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
         bestAudio: String? = nil, defaultAudio: String? = nil, episode: Int? = nil) {
        let raw = resolution?.trimmingCharacters(in: .whitespacesAndNewlines).filmText
        switch raw?.lowercased() {
        case "4k", "2160p": resolutionMark = .uhd
        case "1080p", "fhd": resolutionMark = .fhd
        case "720p", "hd": resolutionMark = .hd
        case "480p", "576p", "sd": resolutionMark = .sd
        default: resolutionMark = nil
        }
        self.resolution = resolutionMark == .uhd ? .logo(.uhd) : raw.map(Picture.text)
        switch effect?.lowercased() {
        case "vision", "dv", "dolby vision": range = .logo(.vision)
        case "hdr", "hdr10": range = .logo(.hdr)
        case "plus", "hdr10+": range = .logo(.plus)
        case "sdr": range = .text("SDR")
        default: range = effect?.filmText.map(Picture.text)
        }
        self.enhanced = enhanced == true
        audio = Self.audio(sound, carrier, best: bestAudio?.filmText, playback: defaultAudio?.filmText)
        self.episode = episode.map { String(format: "E%02d", $0) }
    }

    // Use supplied release fields only. Generic HDR and multi-track labels must stay literal.
    static func release(resolution: String?, range: String?, audio: String?) -> FilmFormats {
        func known(_ value: String?) -> String? {
            guard let text = value?.filmText, text != "未知", text != "未标注" else { return nil }
            return text
        }
        func badge(_ token: String) -> Picture {
            if token.uppercased() == "HDR" { return .text(token) }
            return FilmFormats(resolution: nil, effect: token, enhanced: nil, sound: nil, carrier: nil).range
                ?? .text(token)
        }
        var result = FilmFormats(resolution: known(resolution), effect: nil, enhanced: nil, sound: nil, carrier: nil)
        if let text = known(range) {
            let ranges = text.components(separatedBy: " / ")
            result.range = ranges.count == 2 ? badge(ranges[0]) : badge(text)
            if ranges.count == 2 { result.secondaryRange = badge(ranges[1]) }
        }
        if let text = known(audio) {
            let parts = text.wholeMatch(of: /([^\/]+?) (\d+\.\d(?:\.\d)?)/)
            let name = parts.map { String($0.1) } ?? text
            let mark: FilmFormat? = switch name {
            case "DD+ Atmos": .ddpatmos
            case "TrueHD Atmos": .thdatmos
            default: audioMark(fields: [name])
            }
            result.setAudio(mark, fallback: name, channels: parts.map { String($0.2) })
        }
        return result
    }

    static func audioMark(fields: [String]) -> FilmFormat? {
        if fields.contains("DTS:X") { return .dtsx }
        let atmos = fields.contains("Dolby Atmos")
        if fields.contains("TrueHD") { return atmos ? .thdatmos : .thd }
        if fields.contains("DD+") { return atmos ? .ddpatmos : .ddp }
        if fields.contains("Dolby Digital") { return .dd }
        if fields.contains("DTS-HD MA") { return .ma }
        return atmos ? .atmos : nil
    }

    private static func audio(_ sound: String?, _ carrier: String?, best: String?, playback: String?) -> FilmFormat? {
        let code = sound?.filmText ?? carrier?.filmText
        // Older servers sent the playback track's codes. If the tracks differ,
        // take both fields from the best label, even when it has no logo.
        if let label = best ?? playback, code == nil || (playback != nil && best != playback) {
            guard !label.contains("评论音轨"), !label.contains("独立配乐") else { return nil }
            return audioMark(fields: label.components(separatedBy: " · "))
        }
        guard let code else { return nil }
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
            bestAudio: best_audio, defaultAudio: default_audio, episode: isTV ? spec_episode : nil)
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
        let inferredAudio = inferred?.contains("audio") == true
        let omitAudio = inferredAudio && forList
        var result = FilmFormats(resolution: resolution, effect: effect?.filmText ?? range, enhanced: enhanced,
                                 sound: omitAudio ? nil : sound, carrier: omitAudio ? nil : carrier,
                                 bestAudio: omitAudio ? nil : best_audio, defaultAudio: omitAudio ? nil : default_audio,
                                 episode: episode)
        if let tracks = audio_tracks, !tracks.isEmpty {
            let track = inferredAudio ? nil : FilmAudioGroups(self).primary
            result.setAudio(track?.mark, fallback: forList ? nil : track?.formatLabel,
                            channels: forList ? nil : track?.channelText.filmText)
        }
        return result
    }

    var marks: [FilmFormat] { formats().marks }
}

/// Keep each file's picture and sound together. A wrapped row needs no divider.
private struct FormatDivider: View {
    let scale: CGFloat

    var body: some View {
        Rectangle().fill(Cinema.quiet.opacity(0.45))
            .frame(width: 0.6, height: scale * 0.93)
            .accessibilityHidden(true)
    }
}

struct FilmPosterLayout {
    let compact: Bool
    let pictureScale, audioScale, inset, spacing: CGFloat

    init(width: CGFloat, formats: FilmFormats, metrics: FilmMarkMetrics) {
        compact = width <= 160
        inset = compact ? 8 : 12
        let available = max(0, width - inset * 2)
        let preferred: CGFloat = compact ? 11.5 : 13
        func units(_ mark: FilmFormat?) -> CGFloat {
            mark.flatMap { metrics.formats[$0.rawValue]?.width } ?? 0
        }
        let resolution: CGFloat
        if let mark = formats.resolutionMark {
            resolution = units(mark)
        } else if case .text(let value) = formats.resolution {
            let font = UIFont.systemFont(ofSize: preferred * 1.08, weight: .semibold)
            resolution = (value as NSString).size(withAttributes: [.font: font]).width / preferred
        } else {
            resolution = 0
        }
        let effect = units(formats.posterEffect)
        spacing = resolution > 0 && effect > 0 ? preferred * 0.65 : 0
        pictureScale = min(preferred, max(0, available - spacing) / max(1, resolution + effect))
        audioScale = min(preferred, available / max(1, units(formats.audio)))
    }
}

struct FilmPosterFormats: View {
    let formats: FilmFormats

    var body: some View {
        let hasPicture = formats.resolution != nil || formats.posterEffect != nil
        if hasPicture || formats.audio != nil, let metrics = FilmMarkMetrics.shared {
            GeometryReader { proxy in
                let style = FilmPosterLayout(width: proxy.size.width, formats: formats, metrics: metrics)
                VStack(alignment: .leading, spacing: 5) {
                    if hasPicture { picture(style, metrics: metrics) }
                    if let audio = formats.audio { mark(audio, scale: style.audioScale, metrics: metrics) }
                }
                .environment(\.colorScheme, .dark)
                .shadow(color: .black.opacity(0.35), radius: 2, y: 1)
                .padding(.horizontal, style.inset)
                .padding(.bottom, style.compact ? 9 : 12)
                .padding(.top, style.compact ? 29 : 40)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(LinearGradient(colors: [.black.opacity(0.86), .black.opacity(0.64), .clear],
                                           startPoint: .bottom, endPoint: .top))
                .frame(maxHeight: .infinity, alignment: .bottom)
            }
            .allowsHitTesting(false)
        }
    }

    private func picture(_ style: FilmPosterLayout, metrics: FilmMarkMetrics) -> some View {
        let scale = style.pictureScale
        return HStack(spacing: style.spacing) {
            if let resolution = formats.resolution {
                if let logo = formats.resolutionMark {
                    mark(logo, scale: scale, metrics: metrics)
                        .accessibilityLabel(resolution.label)
                } else {
                    Text(resolution.label)
                        .font(.system(size: scale * 1.08, weight: .semibold))
                        .foregroundStyle(Cinema.ink)
                        .lineLimit(1).minimumScaleFactor(0.6)
                        .fixedSize(horizontal: false, vertical: true)
                        .frame(height: scale)
                        .offset(y: -scale * 0.1)
                }
            }
            if let effect = formats.posterEffect { mark(effect, scale: scale, metrics: metrics) }
        }
    }

    @ViewBuilder private func mark(_ mark: FilmFormat, scale: CGFloat, metrics: FilmMarkMetrics) -> some View {
        if let frame = metrics.formats[mark.rawValue] {
            FilmMarkArtwork(asset: "format-" + mark.rawValue, label: mark.label,
                            metrics: frame, scale: scale, ink: Cinema.ink)
        }
    }
}

struct FilmCodecMark: View {
    let codec: String
    let scale: CGFloat

    var body: some View {
        if let metrics = FilmMarkMetrics.shared?.tracks[codec.lowercased()] {
            FilmMarkArtwork(asset: "track-" + codec.lowercased(), label: codec, metrics: metrics, scale: scale)
        } else {
            Text(codec).font(.footnote).foregroundStyle(Cinema.mark)
        }
    }
}

struct FilmListFormats: View {
    let formats: FilmFormats
    @ScaledMetric(relativeTo: .caption) private var markSize: CGFloat = 10.8
    var detail = false
    private var scale: CGFloat { min(detail ? markSize * 1.25 : markSize, detail ? 17 : 14) }
    private var cap: CGFloat { scale * (FilmMarkMetrics.shared?.list.capHeight ?? 1) }
    private var height: CGFloat {
        let margin = formats.marks.compactMap { FilmMarkMetrics.shared?.list.overrides[$0.rawValue]?.margin }.max() ?? 0
        return cap + scale * max(1, margin * 2)
    }

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 9) {
                picture
                if formats.hasSound {
                    if formats.hasPicture {
                        FormatDivider(scale: scale)
                            .alignmentGuide(.firstTextBaseline) { [cap] d in (d.height + cap) / 2 }
                    }
                    sound
                }
            }.fixedSize()
            VStack(alignment: .leading, spacing: 4) {
                if formats.hasPicture { HomeRatingFlowLayout(spacing: 9) { picture } }
                if formats.hasSound { sound }
            }
        }
        .foregroundStyle(Cinema.mark)
    }

    private var sound: some View {
        HStack(alignment: .firstTextBaseline, spacing: 5) {
            if let audio = formats.audio {
                mark(audio)
            } else if let codec = formats.codec {
                FilmCodecMark(codec: codec, scale: scale)
                    .frame(height: height)
                    .alignmentGuide(.firstTextBaseline) { [cap] d in (d.height + cap) / 2 }
            }
            if let channels = formats.channels { Text(channels).font(.caption).monospacedDigit() }
        }
    }

    @ViewBuilder private var picture: some View {
        if let resolution = formats.resolution {
            if let logo = formats.resolutionMark {
                mark(logo).accessibilityLabel(resolution.label)
            } else {
                badge(resolution)
            }
        }
        if let range = formats.range { badge(range) }
        if let secondary = formats.secondaryRange { badge(secondary) }
        if formats.enhanced { mark(.imax) }
    }

    @ViewBuilder private func badge(_ value: FilmFormats.Picture) -> some View {
        switch value {
        case .logo(let logo): mark(logo)
        case .text(let original):
            Text(original)
                .font(.system(size: scale * 11.8 / 10.8, weight: .semibold)).tracking(-0.15)
                .fixedSize().frame(height: height)
                .offset(x: original == "SDR" ? -0.85 : -1)
                .accessibilityLabel(original)
        }
    }

    @ViewBuilder private func mark(_ name: FilmFormat) -> some View {
        if let metrics = FilmMarkMetrics.shared, let base = metrics.formats[name.rawValue] {
            // The list canvas starts at the cap line; detail offsets do not apply here.
            let rule = metrics.list.overrides[name.rawValue]
            let width = scale * (rule?.width ?? base.width)
            let canvas = scale * (rule?.canvasHeight ?? 1)
            // Single-line marks sit on the native text baseline. Stacked marks stay centered.
            let baseline = rule?.margin == nil ? metrics.list.swiftUIBaselineOffsetPoints : 0
            Image("format-" + name.rawValue)
                .renderingMode(.template).resizable().scaledToFit()
                .frame(width: width * (rule?.zoom ?? 1), height: canvas)
                .offset(y: (canvas - cap) / 2 + scale * (rule?.top ?? 0) + baseline)
                .frame(width: width, height: height)
                .alignmentGuide(.firstTextBaseline) { [cap] d in (d.height + cap) / 2 }
                .accessibilityLabel(name.label)
        } else {
            Text(name.label).font(.caption)
        }
    }
}

// A single logo within the technical video or audio rows.
struct FilmFormatMark: View {
    let mark: FilmFormat
    let scale: CGFloat

    var body: some View {
        if let frame = FilmMarkMetrics.shared?.formats[mark.rawValue] {
            FilmMarkArtwork(asset: "format-" + mark.rawValue, label: mark.label, metrics: frame, scale: scale)
                .frame(height: scale * max(1.8, frame.height ?? 1))
        } else {
            Text(mark.label).font(.footnote)
        }
    }
}

struct FilmEditions: View {
    let holdings: FilmHoldings
    var episode: Int?
    var selection: Binding<Int>?
    var open: ((Int) -> Void)?
    private var versions: [FilmHoldings.Version] {
        guard let episode else { return holdings.versions }
        return holdings.episodes[String(episode)] ?? []
    }
    @State private var expanded = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if let selection, versions.indices.contains(selection.wrappedValue) {
                edition(selection.wrappedValue)
            } else {
                if !versions.isEmpty { edition(0) }
                if versions.count >= 2 { edition(1) }
            }
            if selection == nil, versions.count > 2 {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(2..<versions.count, id: \.self) { number in
                        edition(number)
                    }
                }
                .cinemaReveal(expanded)
            }
            if !holdings.complete && episode == nil {
                Text("未能获取完整版本信息").font(.caption).foregroundStyle(Cinema.quiet).padding(.top, 13)
            }
            if selection == nil, versions.count > 2 {
                CinemaDisclosureButton(
                    expanded: $expanded,
                    title: expanded ? "收起 \(versions.count) 个版本" : "全部 \(versions.count) 个版本"
                )
                .accessibilityIdentifier("detail.moreEditions")
            }
        }
    }

    @ViewBuilder private func edition(_ index: Int) -> some View {
        if selection == nil, index > 0 { Divider().padding(.vertical, 13) }
        if let open {
            Button { open(index) } label: {
                HStack {
                    editionBody(index)
                    Image(systemName: "chevron.right").font(.caption.bold())
                        .foregroundStyle(Cinema.quiet).accessibilityHidden(true)
                }.frame(minHeight: 44).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint("查看这个版本的文件和音轨")
        } else {
            editionBody(index)
        }
    }

    private func editionBody(_ index: Int) -> some View {
        let version = versions[index]
        let formats = version.formats()
        // Selected editions show the full video summary immediately below in FileStreams.
        let note = selection == nil ? filmLine(version.codec, version.size) : (version.size ?? "")
        return VStack(alignment: .leading, spacing: 8) {
            ViewThatFits(in: .horizontal) {
                HStack {
                    provider(index).fixedSize()
                    Spacer(minLength: 12)
                    if !note.isEmpty { Text(note).fixedSize() }
                }
                VStack(alignment: .leading, spacing: 5) {
                    provider(index)
                    if !note.isEmpty { Text(note) }
                }
            }.font(.footnote).foregroundStyle(Cinema.quiet)
            if !formats.isEmpty {
                FilmListFormats(formats: formats, detail: true)
            }
            if let note = version.inference_note?.nilIfEmpty, selection == nil || !version.onlySourceInferred {
                Text("推断项 · \(note)").font(.caption).foregroundStyle(Cinema.quiet)
            }
        }
        .accessibilityElement(children: selection != nil && versions.count > 1 ? .contain : .combine)
    }

    @ViewBuilder private func provider(_ index: Int) -> some View {
        if let selection, versions.count > 1 {
            Menu {
                Picker("选择版本", selection: selection) {
                    ForEach(versions.indices, id: \.self) { i in
                        let v = versions[i]
                        Text(filmLine("版本 \(i + 1)", v.spec, v.codec, v.size)).tag(i)
                    }
                }
            } label: {
                HStack(spacing: 5) {
                    providerLabel(index)
                    Image(systemName: "chevron.up.chevron.down").font(.caption2.bold()).foregroundStyle(Cinema.accent)
                }
                .frame(minHeight: 44)
            }
            .accessibilityHint("切换馆藏版本")
        } else {
            providerLabel(index)
        }
    }

    private func providerLabel(_ index: Int) -> some View {
        let server = holdings.server?.lowercased()
        return HStack(spacing: 6) {
            if server == "jellyfin" || server == "emby" {
                MediaServerBrandLabel(mediaServer: server)
            } else {
                Text(holdings.server?.nilIfEmpty ?? "媒体库")
            }
            if versions.count > 1 { Text("·  版本 \(index + 1)") }
        }.foregroundStyle(Cinema.mark).font(.subheadline.weight(.semibold))
    }
}
