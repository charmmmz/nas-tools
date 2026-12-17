import SwiftUI

struct FileStreams: View {
    let file: FilmHoldings.Version
    let showFolder: Bool
    @State private var videoOpen = false
    @State private var audioOpen = true
    @State private var subtitleOpen = true
    @State private var fileOpen = false
    @State private var commentsOpen = false
    @State private var selected: Int?

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Divider()
            let video = file.videoLines
            StreamHeader(title: "视频", icon: "viewfinder", summary: video.summary,
                         expanded: video.detail == nil ? nil : $videoOpen, mark: video.mark)
            if let detail = video.detail {
                Text(detail).font(.footnote).monospacedDigit().foregroundStyle(Cinema.quiet)
                    .frame(maxWidth: .infinity, alignment: .trailing).padding(.trailing, 22)
                    .padding(.bottom, 14).cinemaReveal(videoOpen)
            }
            audio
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

    @ViewBuilder private var audio: some View {
        let audio = FilmAudioGroups(file)
        if let primary = audio.primary {
            let compact = filmLine(primary.mark == nil ? primary.formatLabel : nil,
                                   primary.languageNameOrIndex, primary.channelText)
            StreamHeader(title: "音轨", icon: "waveform",
                         summary: audioOpen ? (primary.is_default == true ? nil : "未确定默认音轨") : compact,
                         expanded: $audioOpen, mark: audioOpen ? nil : primary.mark)
            StreamList {
                ForEach(audio.groups, id: \.first?.id) { group in
                    if group.first?.id != audio.groups.first?.first?.id { Divider() }
                    AudioLanguages(rows: group, selected: $selected)
                }
                if !audio.comments.isEmpty {
                    if !audio.groups.isEmpty { Divider() }
                    StreamHeader(title: "评论音轨", icon: "mic", summary: "\(audio.comments.count) 条",
                                 expanded: $commentsOpen)
                        .padding(.horizontal, 12)
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(audio.comments) { track in
                            Divider()
                            AudioLanguages(rows: [track], selected: $selected)
                        }
                    }
                    .cinemaReveal(commentsOpen)
                }
            }
            .cinemaReveal(audioOpen)
        } else if let tracks = file.audio, !tracks.isEmpty {
            // Older servers supply titles only. A file-level badge cannot describe multiple tracks.
            let byCommentary = Dictionary(grouping: tracks, by: FilmAudioGroups.isCommentaryTitle)
            StreamHeader(title: "音轨", icon: "waveform", summary: "\(tracks.count) 条", expanded: $audioOpen,
                         mark: tracks.count == 1 ? file.formats(forList: true).audio : nil)
            StreamList {
                if let main = byCommentary[false] { legacyTracks(main) }
                if let comments = byCommentary[true] {
                    if byCommentary[false] != nil { Divider() }
                    StreamHeader(title: "评论音轨", icon: "mic", summary: "\(comments.count) 条",
                                 expanded: $commentsOpen)
                        .padding(.horizontal, 12)
                    legacyTracks(comments).cinemaReveal(commentsOpen)
                }
            }
            .cinemaReveal(audioOpen)
        } else {
            let mark = file.formats(forList: true).audio
            StreamHeader(title: "音轨", icon: "waveform", summary: mark == nil ? "暂无信息" : nil,
                         expanded: nil, mark: mark)
        }
    }

    private func legacyTracks(_ tracks: [String]) -> some View {
        Text(tracks.joined(separator: "\n")).font(.footnote).lineSpacing(6)
            .textSelection(.enabled).padding(12)
    }

    @ViewBuilder private var subtitles: some View {
        if let tracks = file.subtitles, !tracks.isEmpty {
            let groups = FilmSubtitleGroups(tracks)
            StreamHeader(title: "字幕", icon: "captions.bubble",
                         summary: subtitleOpen ? nil : groups.preview, expanded: $subtitleOpen)
            SubtitleList(groups: groups).cinemaReveal(subtitleOpen)
        } else {
            StreamHeader(title: "字幕", icon: "captions.bubble",
                         summary: file.subtitles == nil ? "暂无信息" : "未发现字幕", expanded: nil)
        }
    }
}

private struct StreamList<Content: View>: View {
    @ViewBuilder let content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: 0, content: content)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Cinema.wash, in: RoundedRectangle(cornerRadius: 11))
            .padding(.bottom, 8)
    }
}

private struct StreamHeader: View {
    let title: String
    let icon: String
    let summary: String?
    let expanded: Binding<Bool>?
    var mark: FilmFormat?
    @ScaledMetric(relativeTo: .footnote) private var scale: CGFloat = 13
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
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 9) {
                heading
                Spacer(minLength: 0)
                value.fixedSize()
                chevron
            }
            VStack(alignment: .trailing, spacing: 3) {
                HStack {
                    heading
                    Spacer()
                    chevron
                }
                value
            }
            .padding(.vertical, 9)
        }
        .frame(minHeight: 48)
    }

    private var heading: some View {
        HStack(spacing: 9) {
            Image(systemName: icon).frame(width: 20).foregroundStyle(Cinema.quiet).accessibilityHidden(true)
            Text(title).font(.subheadline.weight(.semibold))
        }
    }

    @ViewBuilder private var chevron: some View {
        if let expanded {
            Image(systemName: "chevron.down").font(.caption2.bold()).foregroundStyle(Cinema.quiet)
                .rotationEffect(.degrees(expanded.wrappedValue ? 180 : 0)).accessibilityHidden(true)
        }
    }

    private var value: some View {
        HStack(spacing: 8) {
            if let mark { FilmFormatMark(mark: mark, scale: min(scale, 15)) }
            if let summary {
                Text(summary).font(.footnote).monospacedDigit().foregroundStyle(Cinema.quiet)
                    .multilineTextAlignment(.trailing)
            }
        }
    }
}

private struct AudioLanguages: View {
    let rows: [FilmAudioGroups.Row]
    @Binding var selected: Int?
    private var entries: [FilmAudioGroups.Language] { FilmAudioGroups.languages(rows) }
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
                    HStack(spacing: 6) {
                        VStack(alignment: .leading, spacing: 0) { languages }.fixedSize()
                        Spacer(minLength: 0)
                        format(first.track).fixedSize()
                    }
                    VStack(alignment: .trailing, spacing: 0) {
                        HomeRatingFlowLayout(spacing: 8) { languages }
                            .frame(maxWidth: .infinity, alignment: .leading)
                        format(first.track).padding(.bottom, 8)
                    }
                }
                if first.isCommentary {
                    Text(first.title).font(.footnote).foregroundStyle(Cinema.quiet).padding(.bottom, 8)
                }
                ForEach(entries) { group in
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(group.rows) { row in
                            VStack(alignment: .leading, spacing: 3) {
                                if !row.isCommentary, row.title != row.track.label { Text(row.title) }
                                Text(row.track.description).foregroundStyle(Cinema.quiet)
                            }
                        }
                    }
                    .font(.footnote).textSelection(.enabled).padding(.bottom, 10)
                    .cinemaReveal(selected == group.id)
                }
            }
            .padding(.horizontal, 12)
        }
    }

    @ViewBuilder private var languages: some View {
        ForEach(entries) { group in
            Button {
                withAnimation(CinemaDisclosure.motion(reduceMotion: reduceMotion)) {
                    selected = selected == group.id ? nil : group.id
                }
            } label: {
                HStack(spacing: 4) {
                    Text(group.label).font(.footnote.weight(.medium))
                    if let status = group.status {
                        Text(status).font(.caption2).foregroundStyle(Cinema.accent)
                    }
                    if group.rows.count > 1 {
                        Image(systemName: "chevron.down").font(.caption2)
                            .rotationEffect(.degrees(selected == group.id ? 180 : 0))
                            .accessibilityHidden(true)
                    }
                }
                .frame(minWidth: 44, minHeight: 46, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(CinemaDisclosure.PressStyle(color: selected == group.id ? Cinema.accent : Cinema.ink))
            .accessibilityHint("查看音轨名称与规格")
            .accessibilityValue(selected == group.id ? "已展开" : "已收起")
        }
    }

    private func format(_ track: FilmAudioGroups.Track) -> some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 10) {
                artwork(track)
                channels(track)
            }.fixedSize()
            VStack(alignment: .trailing, spacing: 4) {
                artwork(track)
                channels(track)
            }
        }
    }

    @ViewBuilder private func artwork(_ track: FilmAudioGroups.Track) -> some View {
        if let mark = track.mark {
            FilmFormatMark(mark: mark, scale: min(scale, 14))
        } else if !track.formatLabel.isEmpty {
            FilmCodecMark(codec: track.formatLabel, scale: min(scale, 14))
        }
    }

    private func channels(_ track: FilmAudioGroups.Track) -> some View {
        HStack(spacing: 10) {
            Color.clear.frame(width: 16, height: 16).overlay {
                if track.lossless == true {
                    Image(systemName: "waveform").font(.caption).foregroundStyle(Cinema.quiet)
                        .accessibilityLabel("无损音频").help("无损音频")
                }
            }
            Text(track.channelText).font(.footnote).monospacedDigit()
                .frame(minWidth: min(scale, 18) * 2, alignment: .trailing)
        }
    }
}

private struct SubtitleList: View {
    let groups: FilmSubtitleGroups
    @State private var others = false
    @State private var comments = false

    var body: some View {
        StreamList {
            rows(groups.main)
            if !groups.other.isEmpty {
                if !groups.main.isEmpty {
                    Divider()
                    StreamHeader(title: "其他语言", icon: "globe", summary: nil, expanded: $others)
                        .padding(.horizontal, 12)
                }
                VStack(spacing: 0) {
                    if !groups.main.isEmpty { Divider() }
                    rows(groups.other)
                }.cinemaReveal(others || groups.main.isEmpty)
            }
            if !groups.comments.isEmpty {
                if !groups.main.isEmpty || !groups.other.isEmpty { Divider() }
                StreamHeader(title: "评论字幕", icon: "mic", summary: nil, expanded: $comments)
                    .padding(.horizontal, 12)
                VStack(spacing: 0) {
                    Divider()
                    rows(groups.comments)
                }.cinemaReveal(comments)
            }
        }
    }

    private func rows(_ entries: [FilmSubtitleGroups.Row]) -> some View {
        ForEach(entries) { row in
            if row.id != entries.first?.id { Divider() }
            SubtitleRow(row: row)
        }
    }
}

private struct SubtitleRow: View {
    let row: FilmSubtitleGroups.Row
    @State private var expanded = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let details = row.details
        VStack(alignment: .leading, spacing: 0) {
            Button {
                withAnimation(CinemaDisclosure.motion(reduceMotion: reduceMotion)) { expanded.toggle() }
            } label: {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 10) {
                        Text(row.name)
                        Spacer(minLength: 0)
                        HStack(spacing: 9) {
                            ForEach(details, id: \.self) { detail in
                                if detail != details.first { Divider().frame(height: 14) }
                                Text(detail)
                            }
                        }
                        .font(.footnote).foregroundStyle(Cinema.quiet)
                    }
                    VStack(alignment: .leading, spacing: 5) {
                        Text(row.name)
                        Text(details.joined(separator: "\n")).font(.footnote).foregroundStyle(Cinema.quiet)
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }
                .font(.subheadline).padding(.vertical, 7)
                .frame(minHeight: 45).contentShape(Rectangle())
            }
            .buttonStyle(CinemaDisclosure.PressStyle(color: Cinema.ink))
            .accessibilityHint("查看字幕来源")
            .accessibilityValue(expanded ? "已展开" : "已收起")
            Text(row.tracks.map(\.summary).joined(separator: "\n"))
                .font(.footnote).foregroundStyle(Cinema.quiet)
                .padding(.bottom, 10).cinemaReveal(expanded)
        }
        .padding(.horizontal, 12)
    }
}
