import SwiftUI

struct CompanionColumns<Item: Identifiable, Master: View, Detail: View>: View {
    let items: [Item]
    @Binding var selected: Item.ID?
    var compactSheet = false
    @ViewBuilder let master: (Item.ID?) -> Master
    @ViewBuilder let detail: (Item, Bool) -> Detail
    @Environment(\.horizontalSizeClass) private var size
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        GeometryReader { geometry in
            let wide = size == .regular && geometry.size.width >= 680 && !typeSize.isAccessibilitySize
            let active = items.first { $0.id == selected } ?? (wide ? items.first : nil)
            let useSheet = compactSheet && !wide
            let inline = useSheet ? nil : active
            HStack(alignment: .top, spacing: 0) {
                master(inline?.id)
                    .frame(width: wide ? geometry.size.width * 0.44 : geometry.size.width)
                    .frame(width: !wide && inline != nil ? 0 : nil)
                    .clipped().accessibilityHidden(!wide && inline != nil)
                if wide { Divider() }
                if let active = inline {
                    detail(active, wide)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                        .id(active.id)
                } else if wide {
                    // Wide layouts select the first result automatically. Only the master has a status.
                    Color.clear.accessibilityHidden(true)
                }
            }
            .sheet(item: Binding(
                get: { useSheet ? active : nil },
                set: { if useSheet { selected = $0?.id } }
            )) { item in
                detail(item, false)
            }
        }
        .foregroundStyle(Cinema.ink)
        .background(Cinema.paper)
    }
}

struct CompanionHeader<Actions: View>: View {
    let title: String
    @ViewBuilder let actions: () -> Actions
    var body: some View {
        HStack(spacing: 0) {
            Text(title).font(Cinema.heading(30)).accessibilityAddTraits(.isHeader)
            Spacer()
            actions().font(.body).foregroundStyle(Cinema.quiet)
        }.buttonStyle(.plain).padding(.leading, 20).padding(.trailing, 10)
            .padding(.top, 14).padding(.bottom, 6)
    }
}

struct FilmFilters: View {
    let entries: [(String, String)]
    @Binding var selection: String
    var body: some View {
        ScrollView(.horizontal) {
            HStack(spacing: 23) {
                ForEach(entries, id: \.0) { value, label in
                    Button {
                        selection = value
                    } label: {
                        Text(label).font(.subheadline.weight(.medium))
                            .foregroundStyle(value == selection ? Cinema.ink : Cinema.quiet)
                            .frame(minWidth: 40, minHeight: 44)
                            .overlay(alignment: .bottom) {
                                if selection == value { Capsule().fill(Cinema.vermilion).frame(height: 2) }
                            }
                    }.buttonStyle(.plain)
                        .accessibilityAddTraits(value == selection ? .isSelected : [])
                }
            }
        }.scrollIndicators(.hidden).background(alignment: .bottom) { Divider() }.padding(.horizontal, 20)
    }
}

struct CompanionField: View {
    @Binding var text: String
    let placeholder: String
    var autofocus = false
    var onClear: () -> Void = {}
    var submit: () -> Void = {}
    @FocusState private var focused: Bool
    var body: some View {
        HStack(spacing: 9) {
            Image(systemName: "magnifyingglass").foregroundStyle(Cinema.quiet)
            TextField(placeholder, text: $text).focused($focused).autocorrectionDisabled()
                .submitLabel(.search).onSubmit(submit).accessibilityIdentifier("companion.field")
            if !text.isEmpty {
                Button {
                    text = ""
                    onClear()
                } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(Cinema.quiet).frame(
                        width: 44, height: 44)
                }.accessibilityLabel("清空")
            }
        }.padding(.leading, 12).frame(minHeight: 44)
            .background(Cinema.surface, in: RoundedRectangle(cornerRadius: 10))
            .overlay { RoundedRectangle(cornerRadius: 10).stroke(focused ? Cinema.accent : Cinema.line) }
            .padding(.horizontal, 20).padding(.vertical, 5)
            .onChange(of: autofocus, initial: true) { _, active in focused = active }
    }
}

struct StageMark: View {
    let state: String
    var progress: Double?
    var color: Color {
        switch state {
        case "ready": .green
        case "running", "complete", "submitted": .blue
        case "conflict", "transfer_error", "download_error", "missing": .red
        case "match", "awaiting": Cinema.accent
        default: Cinema.quiet
        }
    }
    private var symbol: String {
        switch state {
        case "ready": "checkmark.circle"
        case "match": "bookmark"
        case "queued", "awaiting": "clock"
        case "paused": "pause.circle"
        case "sorted": "folder"
        case "submitted": "paperplane"
        case "running", "complete": "arrow.down.circle"
        case "manual": "plus"
        default: "exclamationmark.circle"
        }
    }
    var body: some View {
        Group {
            if state == "running", let progress {
                ZStack {
                    Circle().stroke(color.opacity(0.22), lineWidth: 2.4)
                    Circle().trim(from: 0, to: min(1, max(0, progress / 100)))
                        .stroke(color, style: StrokeStyle(lineWidth: 2.4, lineCap: .round))
                        .rotationEffect(.degrees(-90))
                }.frame(width: 14, height: 14)
            } else {
                Image(systemName: symbol).font(.system(size: 15)).foregroundStyle(color)
            }
        }
        .frame(width: 17, height: 17)
        .accessibilityLabel(InboxItem.label(state))
        .accessibilityValue(progress.map { "\(Int($0))%" } ?? "")
    }
}

enum FilmActionMetrics {
    static let height: CGFloat = 36
    static let target: CGFloat = 46
    static let spacing: CGFloat = 16
}

struct FilmActionBar<Controls: View>: View {
    @ViewBuilder let controls: Controls

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: FilmActionMetrics.spacing) { controls }
            VStack(alignment: .leading, spacing: 4) { controls }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .buttonStyle(.plain)
    }
}

struct FilmActionLabel: View {
    let title: String
    let systemImage: String
    var search = false
    var selected = false
    @ScaledMetric(relativeTo: .subheadline) private var fontSize: CGFloat = 14
    @ScaledMetric(relativeTo: .subheadline) private var iconSize: CGFloat = 17

    var body: some View {
        HStack(spacing: 7) {
            Image(systemName: systemImage).font(.system(size: iconSize)).accessibilityHidden(true)
            Text(title).font(.system(size: fontSize, weight: .medium))
        }
        .foregroundStyle(search || selected ? Cinema.ink : Cinema.quiet)
        .padding(.horizontal, search ? 15 : 0)
        .frame(minHeight: FilmActionMetrics.height)
        .background(search ? Cinema.wash : Color.clear, in: Capsule())
        .frame(minWidth: 44, minHeight: FilmActionMetrics.target)
        .contentShape(Rectangle())
    }
}

struct FilmBanner: View {
    let api: NastoolAPIClient
    let image: String?
    let backdrop: String?
    let original: String?
    let title: String
    let subtitle: String
    var kind: String? = nil
    var showsDetailLink = false
    var immersive = false
    var onBackdropFailure: (() -> Void)? = nil

    var body: some View {
        HStack(alignment: .bottom) {
            VStack(alignment: .leading, spacing: 5) {
                Spacer(minLength: 42)
                if let original = original?.filmText, original != title {
                    Text(original).font(.system(.callout, design: .serif).italic()).lineLimit(2)
                }
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text(title).font(Cinema.heading(kind == nil ? 31 : 36))
                        .lineLimit(immersive ? 2 : nil).minimumScaleFactor(0.8)
                        .accessibilityAddTraits(.isHeader)
                    if showsDetailLink {
                        Image(systemName: "arrow.up.right").font(.headline.bold()).accessibilityHidden(true)
                    }
                }
                if let kind {
                    FilmByline(kind: kind, metadata: subtitle)
                } else if !subtitle.isEmpty {
                    Text(subtitle).font(.caption).padding(.top, 3)
                }
            }.foregroundStyle(.white).shadow(color: .black.opacity(0.4), radius: 6)
            Spacer(minLength: 0)
            if backdrop?.filmText == nil, let image = image?.filmText {
                HomeAuthenticatedRemoteImage(path: image, baseURL: api.baseURL, api: api)
                    .frame(width: 82, height: 123).clipShape(RoundedRectangle(cornerRadius: 7))
            }
        }
        .padding(18).frame(maxWidth: .infinity, minHeight: kind == nil ? 188 : 220, alignment: .leading)
        .background {
            HomeAuthenticatedRemoteImage(
                path: backdrop?.filmText ?? image, baseURL: api.baseURL, api: api, fallbackPath: image,
                onPrimaryFailure: backdrop?.filmText == nil ? nil : onBackdropFailure
            )
            .blur(radius: backdrop?.filmText == nil ? 18 : 0)
            .overlay(LinearGradient(colors: [.clear, .black.opacity(0.78)], startPoint: .top, endPoint: .bottom))
        }.background(.black).clipShape(RoundedRectangle(cornerRadius: immersive ? 0 : 14))
    }
}

struct FilmBack: View {
    let title: String
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Label(title, systemImage: "chevron.left").font(.subheadline)
                .foregroundStyle(Cinema.quiet).frame(minHeight: 44)
        }.buttonStyle(.plain)
    }
}

struct FilmListRow: View {
    let film: CompanionFilm
    let api: NastoolAPIClient
    let library: Bool
    let grid: Bool
    let selected: Bool
    let reload: Int
    @State private var verifiedSeason = ""
    @State private var verifiedFormats: FilmFormats?
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        let formats = verifiedFormats ?? film.listFormats
        Group {
            if grid {
                VStack(alignment: .leading, spacing: 6) {
                    poster.aspectRatio(2 / 3, contentMode: .fit)
                        .overlay { FilmPosterFormats(marks: formats?.posterMarks ?? []) }
                        .clipShape(RoundedRectangle(cornerRadius: 7))
                        .overlay {
                            RoundedRectangle(cornerRadius: 7).stroke(
                                selected ? Cinema.accent : .clear, lineWidth: 2)
                        }
                    Text(film.title).font(.subheadline.weight(.semibold)).lineLimit(2)
                    let caption = filmLine(film.released, film.isTV ? seasonLabel : formats?.posterResolution,
                                           formats?.episode)
                    if !caption.isEmpty {
                        Text(caption).font(.caption).foregroundStyle(Cinema.quiet)
                    }
                }
            } else {
                HStack(spacing: 13) {
                    poster.frame(width: library ? 50 : 40, height: library ? 75 : 60)
                        .clipShape(RoundedRectangle(cornerRadius: 6))
                    VStack(alignment: .leading, spacing: 5) {
                        Text(film.title).font(.body.weight(.semibold)).lineLimit(
                            size.isAccessibilitySize ? nil : 2)
                        HStack(spacing: 6) {
                            Image(systemName: film.isTV ? "tv" : "movieclapper").accessibilityLabel(film.kind)
                            let subtitle = filmLine(film.released, seasonLabel, formats?.episode)
                            if !subtitle.isEmpty { Text(subtitle).monospacedDigit() }
                            if !library, film.subscriptions?.isEmpty == false {
                                Image(systemName: "bookmark.fill").foregroundStyle(Cinema.accent)
                                    .accessibilityLabel("已订阅")
                            }
                            if !library, film.local == true { StageMark(state: "ready") }
                        }.font(.caption).foregroundStyle(Cinema.quiet)
                        if let formats { FilmListFormats(formats: formats) }
                        if !library, let task = film.task {
                            HStack(spacing: 5) {
                                StageMark(state: task.state == "match" ? "awaiting" : task.state,
                                          progress: task.progress)
                                    .accessibilityHidden(true)
                                Text(task.summary)
                            }.font(.caption).foregroundStyle(Cinema.quiet)
                                .accessibilityValue(task.progress.map { "\(Int($0))%" } ?? "")
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }.padding(.vertical, library ? 13 : 9).padding(.horizontal, 10)
                    .background(
                        selected ? Cinema.accent.opacity(0.09) : .clear, in: RoundedRectangle(cornerRadius: 12)
                    )
                    .overlay(alignment: .bottom) {
                        if library && !selected { Divider().padding(.leading, 73).padding(.trailing, 10) }
                    }
            }
        }.accessibilityElement(children: .combine)
            .task(id: reload) { await verify() }
    }

    private var poster: some View {
        HomeAuthenticatedRemoteImage(path: film.image, baseURL: api.baseURL, api: api)
            .accessibilityHidden(true)
    }

    private var seasonLabel: String? {
        guard film.isTV else { return nil }
        if !verifiedSeason.isEmpty { return verifiedSeason }
        return film.spec_episode == nil ? nil : String(format: "S%02d", film.seasonNumber)
    }

    private func verify() async {
        verifiedSeason = ""
        verifiedFormats = nil
        // Older online results only supplied a resolution. A shelf result can
        // instead represent a particular filter match, so never replace it.
        let needsFormats = film.listFormats == nil || (!library && !film.isTV && film.effect == nil && film.sound == nil)
        guard film.local == true, film.item_id?.filmText != nil,
            film.isTV || needsFormats
        else { return }
        // Only visible rows resolve missing metadata. Don't issue requests while flinging the list.
        do {
            try await Task.sleep(for: .milliseconds(280))
            let season = film.seasonNumber
            let holdings = try await api.holdings(film, season: season)
            var total = film.subscriptions?.first(where: { $0.number == season })?.total
            if film.isTV && total == nil && !holdings.episodes.isEmpty {
                total = try? await api.catalog(film)?.seasons?.first(where: { $0.number == season })?.total
            }
            try Task.checkCancellation()
            if film.isTV {
                verifiedSeason = holdings.label(tv: true, season: season, total: total)
            }
            if needsFormats {
                verifiedFormats = holdings.listFormats(tv: film.isTV)
            }
        } catch { /* Keep only confirmed, locally available metadata. */  }
    }
}
