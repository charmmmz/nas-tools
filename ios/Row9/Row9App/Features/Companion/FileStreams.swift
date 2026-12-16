import SwiftUI

struct FileStreams: View {
    let file: FilmHoldings.Version
    let showFolder: Bool
    @State private var videoOpen = false
    @State private var audioOpen = false
    @State private var subtitleOpen = false
    @State private var fileOpen = false
    @State private var commentsOpen = false
    @State private var selected: Int?

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Divider()
            let video = file.videoLines
            if !video.summary.isEmpty {
                StreamHeader(title: "视频", icon: "viewfinder", summary: video.summary,
                             expanded: video.detail == nil ? nil : $videoOpen)
                if let detail = video.detail {
                    Text(detail).font(.footnote).monospacedDigit().foregroundStyle(Cinema.quiet)
                        .frame(maxWidth: .infinity, alignment: .trailing).padding(.trailing, 22)
                        .padding(.bottom, 14).cinemaReveal(videoOpen)
                }
                Divider()
            }
            audio
            Divider()
            subtitles
            Divider()
            StreamHeader(title: "文件", icon: "doc", summary: file.containerLabel, expanded: $fileOpen)
            VStack(alignment: .leading, spacing: 6) {
                if file.onlySourceInferred {
                    Text(file.source?.filmText.map { "片源 · \($0)（推断）" } ?? "片源根据文件名推断")
                        .foregroundStyle(Cinema.quiet)
                }
                Text(file.file?.filmText ?? "未提供文件名")
                if showFolder, let folder = file.folder?.filmText {
                    Text(folder).foregroundStyle(Cinema.quiet)
                }
            }
            .font(.footnote).textSelection(.enabled).padding(.bottom, 12)
            .cinemaReveal(fileOpen)
        }
    }

    private func row(_ title: String, _ icon: String, _ summary: String) -> some View {
        StreamHeader(title: title, icon: icon, summary: summary, expanded: nil)
    }

    @ViewBuilder private var audio: some View {
        let audio = FilmAudioGroups(file)
        if let primary = audio.primary {
            let count = file.audio_tracks?.count ?? 0
            let compact = filmLine(primary.languageNameOrIndex, primary.channelText,
                                   count > 1 ? "\(count) 条" : nil)
            StreamHeader(title: "音轨", icon: "waveform",
                         summary: audioOpen ? (primary.is_default == true ? nil : "未确定默认音轨") : compact,
                         expanded: $audioOpen)
            VStack(alignment: .leading, spacing: 0) {
                ForEach(audio.groups, id: \.first?.id) { group in
                    AudioLanguages(rows: group, selected: $selected)
                }
                if !audio.comments.isEmpty {
                    StreamHeader(title: "评论音轨", icon: "mic", summary: "\(audio.comments.count) 条",
                                 expanded: $commentsOpen)
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(audio.comments) { track in
                            AudioLanguages(rows: [track], selected: $selected)
                        }
                    }
                    .cinemaReveal(commentsOpen)
                }
            }
            .padding(.leading, 4).padding(.bottom, 6).cinemaReveal(audioOpen)
        } else if let tracks = file.audio, !tracks.isEmpty {
            StreamHeader(title: "音轨", icon: "waveform", summary: "\(tracks.count) 条", expanded: $audioOpen)
            Text(tracks.joined(separator: "\n")).font(.footnote).lineSpacing(6)
                .textSelection(.enabled).padding(.bottom, 12).cinemaReveal(audioOpen)
        } else {
            row("音轨", "waveform", "暂无信息")
        }
    }

    @ViewBuilder private var subtitles: some View {
        if let tracks = file.subtitles, !tracks.isEmpty {
            let preview = FilmHoldings.Version.Subtitle.preview(tracks)
            StreamHeader(title: "字幕", icon: "captions.bubble",
                         summary: subtitleOpen ? "\(tracks.count) 条" : preview, expanded: $subtitleOpen)
            SubtitleList(tracks: tracks).padding(.leading, 4).padding(.bottom, 8).cinemaReveal(subtitleOpen)
        } else {
            row("字幕", "captions.bubble", file.subtitles == nil ? "暂无信息" : "未发现字幕")
        }
    }
}

private struct StreamHeader: View {
    let title: String
    let icon: String
    let summary: String?
    let expanded: Binding<Bool>?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        if let expanded {
            Button {
                withAnimation(CinemaDisclosure.motion(reduceMotion: reduceMotion)) { expanded.wrappedValue.toggle() }
            } label: {
                label.contentShape(Rectangle())
            }
            .buttonStyle(CinemaDisclosure.PressStyle(color: Cinema.ink))
            .accessibilityValue(expanded.wrappedValue ? "已展开" : "已收起")
        } else {
            label.accessibilityElement(children: .combine)
        }
    }

    private var label: some View {
        HStack(spacing: 9) {
            Image(systemName: icon).frame(width: 20).foregroundStyle(Cinema.quiet).accessibilityHidden(true)
            Text(title).font(.subheadline.weight(.semibold)).fixedSize(horizontal: true, vertical: false)
            Spacer(minLength: 0)
            if let summary {
                Text(summary).font(.footnote).monospacedDigit().foregroundStyle(Cinema.quiet)
                    .multilineTextAlignment(.trailing).padding(.vertical, 10)
            }
            if let expanded {
                Image(systemName: "chevron.down").font(.caption2.bold()).foregroundStyle(Cinema.quiet)
                    .rotationEffect(.degrees(expanded.wrappedValue ? 180 : 0)).accessibilityHidden(true)
            }
        }
        .frame(minHeight: 54)
    }
}

private struct AudioLanguages: View {
    let rows: [FilmAudioGroups.Row]
    @Binding var selected: Int?
    @ScaledMetric(relativeTo: .footnote) private var scale: CGFloat = 12
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        if let first = rows.first {
            VStack(alignment: .leading, spacing: 0) {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 8) {
                        HStack(spacing: 12) { languages }.fixedSize()
                        Spacer(minLength: 0)
                        format(first.track).fixedSize()
                    }
                    VStack(alignment: .leading, spacing: 0) {
                        HomeRatingFlowLayout(spacing: 8) { languages }
                        format(first.track).padding(.bottom, 8)
                    }
                }
                if first.isCommentary { Text(first.title).font(.footnote).foregroundStyle(Cinema.quiet) }
                ForEach(rows) { row in
                    VStack(alignment: .leading, spacing: 4) {
                        if !row.isCommentary, row.title != row.track.label { Text(row.title) }
                        Text(row.track.description).foregroundStyle(Cinema.quiet)
                    }
                    .font(.footnote).textSelection(.enabled).padding(.bottom, 10)
                    .cinemaReveal(selected == row.id)
                }
            }
            .padding(.horizontal, 8)
            .background(Cinema.wash.opacity(0.55), in: RoundedRectangle(cornerRadius: 9))
            .padding(.bottom, 7)
        }
    }

    @ViewBuilder private var languages: some View {
        ForEach(rows) { row in
            let track = row.track
            Button {
                withAnimation(CinemaDisclosure.motion(reduceMotion: reduceMotion)) {
                    selected = selected == row.id ? nil : row.id
                }
            } label: {
                HStack(spacing: 6) {
                    Text(track.languageNameOrIndex).font(.subheadline)
                    if track.is_default == true || track.is_best == true {
                        Text(track.is_default == true ? "默认" : "最佳").font(.caption).foregroundStyle(Cinema.accent)
                    }
                }
                .frame(minWidth: 44, minHeight: 48, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(CinemaDisclosure.PressStyle(color: selected == row.id ? Cinema.accent : Cinema.ink))
            .accessibilityHint("查看音轨名称与规格")
            .accessibilityValue(selected == row.id ? "已展开" : "已收起")
        }
    }

    private func format(_ track: FilmAudioGroups.Track) -> some View {
        HStack(spacing: 10) {
            if let mark = track.mark {
                FilmFormatLine(marks: [mark], scale: min(scale, 14), spacing: 0)
            } else if let codec = track.codec?.lowercased(),
                      let metrics = FilmMarkMetrics.shared?.tracks[codec] {
                FilmMarkArtwork(asset: "track-" + codec, label: track.formatLabel, metrics: metrics, scale: min(scale, 14))
            } else if !track.formatLabel.isEmpty {
                Text(track.formatLabel).font(.footnote).foregroundStyle(Cinema.mark)
            }
            Text(track.lossless == true ? "无损" : "").font(.caption).foregroundStyle(Cinema.quiet)
                .frame(minWidth: scale * 2)
            Text(track.channelText).font(.footnote).monospacedDigit()
                .frame(minWidth: scale * 2, alignment: .trailing)
        }
    }
}

private struct SubtitleList: View {
    typealias Subtitle = FilmHoldings.Version.Subtitle
    let tracks: [Subtitle]
    @State private var others = false
    @State private var comments = false

    var body: some View {
        let preferred = Subtitle.preferredLanguages
        let normal = tracks.filter { !$0.isCommentary }
        let groups = Dictionary(grouping: normal, by: \.name)
        let main = preferred.filter { groups[$0] != nil }
        let other = groups.keys.filter { !preferred.contains($0) }.sorted()
        let commentary = tracks.filter(\.isCommentary)
        VStack(alignment: .leading, spacing: 0) {
            ForEach(main, id: \.self) { name in caption(name, tracks: groups[name] ?? []) }
            if !other.isEmpty {
                if !main.isEmpty {
                    StreamHeader(title: "其他语言", icon: "globe", summary: "\(other.count) 种", expanded: $others)
                }
                VStack(spacing: 0) {
                    ForEach(other, id: \.self) { name in caption(name, tracks: groups[name] ?? []) }
                }.cinemaReveal(others || main.isEmpty)
            }
            if !commentary.isEmpty {
                StreamHeader(title: "评论字幕", icon: "mic", summary: "\(commentary.count) 条", expanded: $comments)
                VStack(spacing: 0) {
                    ForEach(commentary.indices, id: \.self) { i in caption(commentary[i].label, tracks: [commentary[i]]) }
                }.cinemaReveal(comments)
            }
        }
    }

    private func caption(_ name: String, tracks: [Subtitle]) -> some View {
        var seen = Set<String>()
        let summaries = tracks.map(\.summary).filter { seen.insert($0).inserted }
        return HStack(spacing: 14) {
            Text(name).font(.subheadline)
            Spacer(minLength: 0)
            Text(summaries.joined(separator: "  /  ")).font(.footnote)
                .foregroundStyle(Cinema.quiet).multilineTextAlignment(.trailing)
        }
        .padding(.horizontal, 8).frame(minHeight: 34).accessibilityElement(children: .combine)
    }
}
