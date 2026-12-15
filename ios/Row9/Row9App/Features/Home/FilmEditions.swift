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

extension FilmHoldings.Version {
    var marks: [FilmFormat] {
        var list: [FilmFormat] = []
        if resolution == "4K" { list.append(.uhd) }
        if let kind = FilmFormat(rawValue: effect ?? ""), [.vision, .hdr, .plus].contains(kind) {
            list.append(kind)
        }
        if enhanced == true { list.append(.imax) }
        // Both values describe the same server-selected audio stream.
        switch (sound, carrier) {
        case ("atmos", "thd"): list.append(.thdatmos)
        case ("atmos", "ddp"): list.append(.ddpatmos)
        default:
            if let kind = FilmFormat(rawValue: sound?.nilIfEmpty ?? carrier ?? ""),
                [.atmos, .thd, .dd, .ddp, .ma, .dtsx].contains(kind) {
                list.append(kind)
            }
        }
        return list
    }

    var editionNote: String {
        filmLine(resolution == "4K" ? nil : resolution, (effect?.nilIfEmpty == nil || effect == "sdr") ? range : nil, codec, size)
    }
}

struct FilmEditions: View {
    let holdings: FilmHoldings
    @State private var expanded = false
    @ScaledMetric(relativeTo: .footnote) private var height: CGFloat = 14

    var body: some View {
        VStack(alignment: .leading, spacing: 13) {
            let versions = holdings.versions
            ForEach(versions.indices.prefix(expanded ? versions.count : 2), id: \.self) { index in
                let version = versions[index]
                if index > 0 { Divider() }
                let marks = version.marks
                VStack(alignment: .leading, spacing: 10) {
                    ViewThatFits(in: .horizontal) {
                        HStack {
                            provider(index)
                            Spacer(minLength: 12)
                            Text(version.editionNote).fixedSize()
                        }
                        VStack(alignment: .leading, spacing: 5) {
                            provider(index)
                            Text(version.editionNote)
                        }
                    }.font(.footnote).foregroundStyle(Cinema.quiet)
                    if !marks.isEmpty {
                        HomeRatingFlowLayout(spacing: 12) {
                            ForEach(marks) { mark in
                                let scale = min(height, 17)
                                Image("format-" + mark.rawValue)
                                    .renderingMode(.template).resizable().scaledToFit()
                                    .frame(width: scale * mark.ratio, height: scale * 5)
                                    .scaleEffect(mark == .dtsx ? 1.19 : 1)
                                    .frame(height: scale * (mark == .imax ? 2.5 : 1.8)).clipped()
                                    .foregroundStyle(Cinema.mark)
                                    .accessibilityLabel(mark.label)
                            }
                        }
                    }
                    if let note = version.inference_note?.nilIfEmpty {
                        Text("推断项 · \(note)").font(.caption).foregroundStyle(Cinema.quiet)
                    }
                }
                .accessibilityElement(children: .combine)
            }
            if !holdings.complete {
                Text("未能获取完整版本信息").font(.caption).foregroundStyle(Cinema.quiet)
            }
            if versions.count > 2 {
                Button(expanded ? "收起版本" : "全部 \(versions.count) 个版本") {
                    expanded.toggle()
                }.font(.footnote).foregroundStyle(Cinema.accent).frame(minHeight: 44)
            }
        }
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
