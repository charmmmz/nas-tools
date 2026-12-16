import SwiftUI
import UIKit

struct HomeMediaDetailView: View {
    let item: MediaDetailItem
    let api: any HomeDetailAPI
    @Binding var detailCache: HomeMediaDetailCache
    let imageBaseURL: URL?
    @Binding var selectedDetent: PresentationDetent

    @Environment(\.colorScheme) private var scheme
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(CompanionSession.self) private var companion: CompanionSession?
    @State private var holdings: FilmHoldings?
    @State private var detail: HomeMediaDetail?
    @State private var loadFailed = false
    @State private var searchState: HomeDetailSearchSubmissionState = .idle
    @State private var submittedSearch: VersionEntry?
    @State private var review: VersionEntry?
    @State private var subscribing = false
    @State private var subscribed = false
    @State private var errorMessage: String?
    @State private var artColors: [Color]?

    private var displayItem: MediaDetailItem {
        detail.map(item.merged) ?? item
    }

    var body: some View {
        GeometryReader { proxy in
            let width = HomeDetailLayout.contentWidth(for: proxy.size.width)
            let film = displayItem
            let colors = artColors ?? HomeDetailTheme.gradientColors(for: item)
            ScrollView {
                VStack(spacing: 0) {
                    DetailCover(
                        film: film, detail: detail, width: proxy.size.width,
                        selection: HomeDetailHeroMedia.selection(for: item, hydratedItem: film),
                        api: api as? any AuthenticatedImageAPI, baseURL: imageBaseURL,
                        colors: colors, artColors: $artColors
                    )
                    VStack(alignment: .leading, spacing: 0) {
                        actions(for: film, width: width)
                            .padding(.top, 18)
                        ratings(for: film, width: width)
                            .padding(.vertical, 20)
                        if let holdings, holdings.local, !holdings.versions.isEmpty {
                            DetailSection("馆藏版本") { FilmEditions(holdings: holdings) }
                                .padding(.bottom, 22)
                        }
                        DetailNotes(film: film, detail: detail, imageBaseURL: imageBaseURL,
                                    wide: width > 650 && typeSize < .xxLarge)
                    }
                    .frame(width: width, alignment: .leading)
                    .padding(.bottom, 30)
                }
                .frame(width: proxy.size.width)
            }
            .scrollIndicators(.hidden)
            .background {
                LinearGradient(colors: colors, startPoint: .topLeading, endPoint: .bottomTrailing)
                    .opacity(scheme == .dark ? 0.07 : 0.025).background(Cinema.paper).ignoresSafeArea()
            }
        }
        .foregroundStyle(Cinema.ink)
        .modifier(DetailPageSizing())
        .fullScreenCover(item: $review) { entry in
            if let companion { VersionFlow(session: companion, entry: entry) }
        }
        .task(id: item.id) { await loadDetail() }
        .task(id: companion?.can("我的媒体库")) {
            holdings = nil
            guard let companion, companion.can("我的媒体库"),
                item.mediaType == "MOV", item.tmdbID.wholeMatch(of: /[1-9][0-9]{0,15}/) != nil else { return }
            let result: FilmHoldings? = try? await companion.api.companion("films/MOV/\(item.tmdbID)/library")
            if !Task.isCancelled { holdings = result }
        }
        .alert("操作失败", isPresented: Binding(
            get: { errorMessage != nil },
            set: { if !$0 { errorMessage = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(errorMessage ?? "")
        }
    }

    @ViewBuilder private func ratings(for film: MediaDetailItem, width: CGFloat) -> some View {
        let badges = HomeDetailRating.badges(for: film)
        if !badges.isEmpty {
            DetailRatings(badges: badges, width: width)
        }
        if loadFailed {
            Button {
                Task { await loadDetail() }
            } label: {
                Label("影片资料加载失败，轻点重试", systemImage: "arrow.clockwise")
                    .font(.footnote).foregroundStyle(Cinema.accent).frame(minHeight: 44)
            }
            .buttonStyle(.plain)
        } else if detail == nil && badges.isEmpty {
            ProgressView("正在获取影片资料").tint(Cinema.accent)
                .font(.footnote).foregroundStyle(Cinema.quiet).frame(maxWidth: .infinity, minHeight: 48)
        } else if badges.isEmpty {
            Text("暂无评分").font(.footnote).foregroundStyle(Cinema.quiet)
        }
    }

    private func actions(for film: MediaDetailItem, width: CGFloat) -> some View {
        let stacked = typeSize.isAccessibilitySize || width < 255
        let buttonWidth = stacked ? width : HomeDetailLayout.compactActionButtonWidth(for: width)
        let layout = stacked ? AnyLayout(VStackLayout(spacing: 10))
            : AnyLayout(HStackLayout(spacing: HomeDetailLayout.compactActionSpacing))
        let hasSubscription = subscribed || film.rssID != nil
        return layout {
            Button {
                if let submittedSearch { review = submittedSearch }
                else { Task { await search(film) } }
            } label: {
                Label(submittedSearch == nil ? HomeDetailSearchActionPresentation.title(for: searchState) : "查看结果",
                      systemImage: HomeDetailSearchActionPresentation.systemImageName(for: searchState))
                    .frame(width: buttonWidth).padding(.vertical, 3).frame(minHeight: 47)
                    .foregroundStyle(Cinema.paper)
                    .background(HomeDetailSearchActionPresentation.tintColor(for: searchState), in: Capsule())
                    .contentShape(Capsule())
            }
            .disabled(HomeDetailSearchActionPresentation.isDisabled(state: searchState))
            .accessibilityIdentifier("detail.search")
            Button {
                Task { await subscribe(film) }
            } label: {
                Group {
                    if subscribing {
                        ProgressView("正在订阅").tint(Cinema.ink)
                    } else {
                        Label(hasSubscription ? "已订阅" : "订阅", systemImage: hasSubscription ? "bookmark.fill" : "bookmark")
                    }
                }
                .frame(width: buttonWidth).padding(.vertical, 3).frame(minHeight: 47)
                .foregroundStyle(hasSubscription ? Cinema.accent : Cinema.ink)
                .background(Cinema.surface, in: Capsule())
                .overlay { Capsule().strokeBorder(Cinema.line) }
                .contentShape(Capsule())
            }
            .disabled(subscribing || hasSubscription)
            .accessibilityIdentifier("detail.subscribe")
        }
        .buttonStyle(.plain).font(.subheadline.weight(.semibold))
    }

    private func loadDetail() async {
        let key = HomeMediaDetailCacheKey(item: item)
        if let cached = detailCache.detail(for: key) {
            detail = cached
            return
        }
        loadFailed = false
        do {
            let response = try await api.fetchHomeMediaDetail(tmdbID: item.tmdbID, mediaType: item.mediaType)
            guard !Task.isCancelled else { return }
            guard response.code == 0, let result = response.data else {
                loadFailed = true
                return
            }
            detailCache.store(result, for: key)
            detail = result
        } catch {
            if !Task.isCancelled { loadFailed = true }
        }
    }

    private func search(_ film: MediaDetailItem) async {
        guard searchState == .idle else { return }
        searchState = .submitting
        do {
            let response = try await api.searchKeyword(
                film.title, quickMode: false, tmdbID: film.tmdbID, mediaType: film.mediaType, searchID: nil)
            searchState = response.isSuccess ? .submitted : .idle
            if response.isSuccess, let companion, companion.resourceReview, let id = response.searchID {
                let entry = VersionEntry(title: film.title, year: film.year, backdrop: film.backdropPath,
                                         poster: film.posterPath, searchID: id)
                if entry.validID {
                    companion.resourceSearches.register(entry)
                    submittedSearch = entry
                }
            }
            if !response.isSuccess { showError(response) }
        } catch {
            searchState = .idle
            errorMessage = error.localizedDescription
        }
    }

    private func subscribe(_ film: MediaDetailItem) async {
        guard !subscribing, !subscribed, film.rssID == nil else { return }
        guard let mediaType = AddSubscriptionRequest.MediaType(homeType: film.mediaType) else {
            errorMessage = "暂不支持订阅此类型。"
            return
        }
        subscribing = true
        defer { subscribing = false }
        do {
            let response = try await api.addSubscription(
                AddSubscriptionRequest(
                    name: film.title, mediaType: mediaType, year: film.year, keyword: nil,
                    season: mediaType == .tv ? 1 : nil, mediaID: film.tmdbID
                )
            )
            if response.isSuccess {
                subscribed = true
            } else {
                showError(response)
            }
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    private func showError(_ response: NastoolCommandResponse) {
        errorMessage = response.message ?? response.msg ?? response.retmsg ?? "服务器未接受请求，请稍后重试。"
    }
}

private struct DetailPageSizing: ViewModifier {
    @ViewBuilder func body(content: Content) -> some View {
        if #available(iOS 18.0, *), UIDevice.current.userInterfaceIdiom == .pad {
            content.presentationSizing(.page)
        } else {
            content
        }
    }
}

struct FilmByline: View {
    let kind: String
    let metadata: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 9) {
            Text(kind)
                .tracking(1.2).fontWeight(.bold).foregroundStyle(Cinema.accent)
                .fixedSize()
            if !metadata.isEmpty {
                Rectangle().fill(Cinema.vermilion).frame(width: 20, height: 1)
                    .alignmentGuide(.firstTextBaseline) { _ in 5 }
                Text(metadata).fixedSize(horizontal: false, vertical: true)
            }
        }
        .font(.footnote.weight(.medium)).foregroundStyle(.white.opacity(0.92))
        .accessibilityElement(children: .combine)
            .environment(\.colorScheme, .dark)
    }
}

private struct DetailCover: View {
    let film: MediaDetailItem
    let detail: HomeMediaDetail?
    let width: CGFloat
    let selection: HomeDetailHeroImageSelection
    let api: (any AuthenticatedImageAPI)?
    let baseURL: URL?
    let colors: [Color]
    @Binding var artColors: [Color]?

    @Environment(\.colorScheme) private var scheme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.dynamicTypeSize) private var size
    @State private var image: UIImage?
    @State private var loaded: HomeDetailHeroImageSelection?

    private var candidates: [HomeDetailHeroImageSelection] {
        guard selection.hasBackdrop, let poster = film.posterPath?.nilIfEmpty, poster != selection.path
        else { return [selection] }
        return [selection, .init(path: poster, hasBackdrop: false)]
    }

    var body: some View {
        let height = HomeDetailLayout.heroHeight(for: width, hasBackdrop: true)
        let hasPoster = loaded?.hasBackdrop == false
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Spacer()
                Button {
                    dismiss()
                } label: {
                    Image(systemName: "xmark").font(.subheadline.weight(.semibold))
                        .frame(width: 34, height: 34).versionGlass()
                        .frame(width: 44, height: 44).contentShape(Circle())
                }
                .buttonStyle(.plain).accessibilityLabel("关闭").accessibilityIdentifier("detail.close")
            }
            .padding(.top, 14).padding(.horizontal, 14)
            Spacer(minLength: 16)
            HStack(alignment: .bottom, spacing: 14) {
                VStack(alignment: .leading, spacing: 7) {
                    Text(film.title)
                        .font(Cinema.heading(width > 500 ? 42 : 37))
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityAddTraits(.isHeader)
                        .accessibilityIdentifier("detail.title")
                    let metadata = HomeDetailSubtitle.text(for: film, detail: detail)
                    FilmByline(kind: HomeDetailSubtitle.kind(film.mediaType), metadata: metadata)
                }
                .shadow(color: .black.opacity(0.45), radius: 6, y: 1)
                .frame(maxWidth: .infinity, alignment: .leading)
                if hasPoster, let image, !size.isAccessibilitySize {
                    Image(uiImage: image).resizable().scaledToFit().frame(width: min(105, width * 0.24))
                        .clipShape(RoundedRectangle(cornerRadius: 7))
                        .shadow(color: .black.opacity(0.32), radius: 8, y: 3).accessibilityHidden(true)
                }
            }
            .padding(.horizontal, HomeDetailLayout.inset(for: width)).padding(.bottom, width > 550 ? 26 : 19)
        }
        .frame(width: width).frame(minHeight: height, alignment: .bottomLeading)
        .foregroundStyle(.white)
        .background {
            LinearGradient(colors: colors, startPoint: .topLeading, endPoint: .bottomTrailing)
                .overlay {
                    if let image {
                        Image(uiImage: image).resizable().scaledToFill().blur(radius: 24)
                            .opacity(hasPoster ? 0.6 : 1)
                        if !hasPoster {
                            Image(uiImage: image).resizable().scaledToFit()
                        }
                    } else if selection.path == nil {
                        OrbitMark().padding(36).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                    }
                }
                .clipped()
                .overlay {
                    LinearGradient(stops: [
                        .init(color: .black.opacity(0.16), location: 0),
                        .init(color: .black.opacity(0.03), location: 0.3),
                        .init(color: .black.opacity(0.58), location: 0.69),
                        .init(color: .black.opacity(0.93), location: 1),
                    ], startPoint: .top, endPoint: .bottom)
                }
                .overlay {
                    if scheme == .dark {
                        LinearGradient(colors: [.clear, Cinema.paper], startPoint: UnitPoint(x: 0.5, y: 0.72), endPoint: .bottom)
                    }
                }
                .accessibilityHidden(true)
        }
        .environment(\.colorScheme, .dark)
        .task(id: candidates) { await loadCover() }
    }

    // Reuse the displayed artwork for the paper tint, including authenticated server images.
    private func loadCover() async {
        guard loaded != selection else { return }
        for candidate in candidates {
            guard !Task.isCancelled, loaded != candidate else { return }
            guard let url = HomeImageURLResolver.resolvedURL(path: candidate.path, baseURL: baseURL) else { continue }
            do {
                let data: Data
                if let api {
                    data = try await api.fetchAuthenticatedImage(from: url)
                } else {
                    data = try await URLSession.shared.data(from: url).0
                }
                guard !Task.isCancelled, let cover = UIImage(data: data) else { continue }
                image = cover
                loaded = candidate
                artColors = HomeDetailTheme.gradientColors(from: data)
                return
            } catch {
                continue
            }
        }
    }
}

struct DetailRatings: View {
    let badges: [HomeDetailRatingBadge]
    let width: CGFloat
    @ScaledMetric(relativeTo: .caption) private var columnWidth: CGFloat = 86
    @State private var expanded = false

    var body: some View {
        let hasMore = width < 500 && badges.count > 4
        let gridWidth = max(0, width - (hasMore ? 44 : 0))
        let slots = HomeDetailLayout.ratingColumns(count: badges.count, width: gridWidth, minimum: columnWidth * 0.8)
        let cellWidth = min(205, gridWidth / CGFloat(slots))
        let columns = Array(repeating: GridItem(.fixed(cellWidth), spacing: 0), count: slots)
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 0) {
                grid(hasMore ? badges.prefix(4) : badges[...], columns: columns)
                if hasMore {
                    CinemaDisclosureButton(
                        expanded: $expanded,
                        title: expanded ? "收起 \(badges.count) 项评分" : "全部 \(badges.count) 项评分",
                        iconOnly: true
                    )
                    .frame(width: 44).accessibilityIdentifier("detail.moreRatings")
                }
            }
            if hasMore {
                grid(badges.dropFirst(4), columns: columns)
                    .frame(width: gridWidth)
                    .padding(.top, 17)
                    .cinemaReveal(expanded)
            }
        }
        .frame(width: max(0, width))
    }

    private func grid(_ items: ArraySlice<HomeDetailRatingBadge>, columns: [GridItem]) -> some View {
        LazyVGrid(columns: columns, spacing: 17) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, badge in
                DetailScore(badge: badge)
                    .overlay(alignment: .leading) {
                        if !index.isMultiple(of: columns.count) {
                            Cinema.line.frame(width: 1).padding(.vertical, 7).allowsHitTesting(false)
                        }
                    }
            }
        }
    }
}

private struct DetailScore: View {
    let badge: HomeDetailRatingBadge

    // Match the visible height of marks with different canvas padding.
    private var markSize: CGFloat {
        switch badge.logoAssetName {
        case "rating-tmdb": 24
        case "rating-rotten_popcorn": 21
        case "rating-letterboxd", "rating-myanimelist": 28
        case "rating-imdb": 16
        default: 18
        }
    }

    var body: some View {
        if let url = badge.url {
            Link(destination: url) { score }
                .buttonStyle(.plain).accessibilityHint("打开评分网站")
        } else {
            score
        }
    }

    private var score: some View {
        VStack(spacing: 4) {
            Text(badge.displayText).font(.system(.title2, design: .serif, weight: .semibold))
                .monospacedDigit().lineLimit(1).minimumScaleFactor(0.76)
                .foregroundStyle(Cinema.ink)
            if badge.logoAssetName != nil {
                HomeRatingMark(badge: badge, size: markSize)
                    .frame(height: 18)
                    .foregroundStyle(Cinema.mark)
            } else {
                Text(badge.label).font(.caption2.weight(.medium)).lineLimit(2)
                    .minimumScaleFactor(0.84).multilineTextAlignment(.center)
                    .foregroundStyle(Cinema.quiet)
            }
        }
        .frame(maxWidth: .infinity, minHeight: 50)
        .contentShape(Rectangle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(badge.label) \(badge.displayText)")
        .accessibilityIdentifier("detail.rating.\(badge.source)")
    }
}

struct DetailSection<Content: View>: View {
    let title: String
    private let content: Content

    init(_ title: String, @ViewBuilder content: () -> Content) {
        self.title = title
        self.content = content()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 12) {
                Text(title).font(Cinema.heading(22)).accessibilityAddTraits(.isHeader)
                GeometryReader { proxy in
                    Path { path in
                        path.move(to: .zero)
                        path.addLine(to: CGPoint(x: proxy.size.width, y: 0))
                    }.stroke(Cinema.quiet.opacity(0.36), style: StrokeStyle(lineWidth: 1, dash: [3, 4]))
                }.frame(height: 1).accessibilityHidden(true)
            }
            content
        }
    }
}

private struct DetailNotes: View {
    let film: MediaDetailItem
    let detail: HomeMediaDetail?
    let imageBaseURL: URL?
    let wide: Bool
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        let credits = HomeDetailCredit.credits(for: detail?.crews ?? [])
        VStack(alignment: .leading, spacing: 22) {
            if wide && !credits.isEmpty && (film.overview?.nilIfEmpty != nil || detail?.facts.isEmpty == false) {
                HStack(alignment: .top, spacing: 42) {
                    VStack(alignment: .leading, spacing: 25) { synopsis; facts }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    crew(credits).frame(maxWidth: .infinity, alignment: .leading)
                }
            } else {
                synopsis
                crew(credits)
                facts
            }
            if let actors = detail?.actors, !actors.isEmpty {
                DetailSection("演员") {
                    DetailCast(actors: actors, imageBaseURL: imageBaseURL)
                }
            }
            if let detail, detail.link != nil || detail.doubanLink != nil {
                HStack(spacing: 24) {
                    if let url = detail.link { external("TMDB", url: url) }
                    if let url = detail.doubanLink { external("豆瓣", url: url) }
                }
                .frame(maxWidth: .infinity, alignment: .leading).padding(.top, 6)
                .overlay(alignment: .top) { Divider() }
            }
        }
    }

    @ViewBuilder private var synopsis: some View {
        if let overview = film.overview?.nilIfEmpty {
            DetailSection("简介") {
                Text(overview).font(wide ? .body : .callout).lineSpacing(wide ? 7 : 5)
                    .foregroundStyle(Cinema.ink.opacity(0.82))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    @ViewBuilder private var facts: some View {
        if let facts = detail?.facts, !facts.isEmpty {
            DetailSection("影片资料") {
                ForEach(facts, id: \.self) { fact in line(fact.title, fact.value) }
            }
        }
    }

    @ViewBuilder private func crew(_ credits: [HomeDetailCredit]) -> some View {
        if !credits.isEmpty {
            DetailSection("主创") {
                VStack(alignment: .leading, spacing: wide ? 19 : 12) {
                    ForEach(credits) { credit in
                        line(credit.jobs.joined(separator: " · "), credit.person)
                    }
                }
            }
        }
    }

    private func line(_ label: String, _ value: String) -> some View {
        let stacked = size.isAccessibilitySize
        let layout = stacked ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4))
            : AnyLayout(HStackLayout(alignment: .firstTextBaseline, spacing: 16))
        return layout {
            Text(label).font(.footnote).foregroundStyle(Cinema.quiet)
                .frame(width: stacked ? nil : 100, alignment: .leading)
            Text(value).font(.callout.weight(.medium))
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .fixedSize(horizontal: false, vertical: true)
        .accessibilityElement(children: .combine)
    }

    private func external(_ title: String, url: URL) -> some View {
        Link(destination: url) {
            HStack(spacing: 5) {
                Text(title)
                Image(systemName: "arrow.up.right").font(.caption)
            }
            .font(.subheadline.weight(.semibold)).foregroundStyle(Cinema.accent).frame(minHeight: 44)
        }
    }
}

private struct DetailCast: View {
    let actors: [HomeMediaActor]
    let imageBaseURL: URL?
    @ScaledMetric(relativeTo: .caption) private var nameWidth: CGFloat = 90

    var body: some View {
        ScrollView(.horizontal) {
            LazyHStack(alignment: .top, spacing: 14) {
                ForEach(actors) { actor in
                    VStack(alignment: .leading, spacing: 6) {
                        HomeRemoteImage(path: actor.imagePath, baseURL: imageBaseURL)
                            .frame(width: min(130, nameWidth), height: min(130, nameWidth) * 1.35)
                            .clipShape(RoundedRectangle(cornerRadius: 9))
                            .accessibilityHidden(true)
                        Text(actor.name).font(.caption.weight(.semibold))
                        if let role = actor.role?.nilIfEmpty {
                            Text(role).font(.caption2).foregroundStyle(Cinema.quiet)
                        }
                    }
                    .frame(width: nameWidth, alignment: .leading)
                    .accessibilityElement(children: .combine)
                }
            }
            .scrollTargetLayout()
        }
        .scrollIndicators(.hidden)
        .scrollTargetBehavior(.viewAligned)
    }
}
