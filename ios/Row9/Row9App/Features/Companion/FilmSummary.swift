import SwiftUI

struct FilmSummary: View {
    let session: CompanionSession
    let film: CompanionFilm
    let origin: String
    let wide: Bool
    var originTaskID: Int?
    var detent: Binding<PresentationDetent>?
    var home: MediaDetailItem?
    var detail: HomeMediaDetail?
    let close: () -> Void

    private enum Section: String {
        case overview = "概览", library = "版本与文件", activity = "任务记录"
    }
    private enum Anchor { case tabs }
    @State private var section: Section = .overview
    @State private var tabsPinned = false
    @State private var related: CompanionFilm?
    @State private var info: FilmCatalog?
    @State private var extraRatings: [HomeMediaRating] = []
    @State private var scoreWidth: CGFloat = 0
    @State private var firstBackdrop: String?
    @State private var backdropFailed = false
    @State private var holdings: FilmHoldings?
    @State private var subscriptions: [FilmSubscription]?
    @State private var jobs: [InboxItem]?
    @State private var season: Int?
    @State private var selected: InboxItem?
    @State private var resources = false
    @State private var review: VersionEntry?
    @State private var searchError: String?
    @State private var compare = false
    @State private var confirm = false
    @State private var saving = false
    @State private var message: String?
    @State private var fetching = false
    @Environment(\.openURL) private var openURL
    // CompanionColumns keys the detail by film ID. Keep its first image source
    // even when online and library rows for this same film arrive separately.
    private var backdrop: String? {
        let initial = firstBackdrop ?? film.art
        if !backdropFailed, let initial { return initial }
        return info?.backdrop?.filmText ?? home?.backdropPath?.filmText ?? initial
    }

    private var number: Int { season ?? film.seasonNumber }
    private var subscription: FilmSubscription? {
        subscriptions?.first { !film.isTV || $0.number == number }
    }
    private var total: Int? { info?.seasons?.first { $0.number == number }?.total ?? subscription?.total }
    private var spec: String {
        if let holdings {
            guard holdings.local else { return "未入库" }
            return holdings.label(tv: film.isTV, season: number, total: total).filmText
                ?? (film.isTV && holdings.complete ? String(format: "S%02d · 暂无已收录剧集", number) : "已入库")
        }
        return film.ownedSpec.filmText ?? (film.local == true ? "已入库" : fetching ? "正在核对" : "暂时无法核对")
    }
    private var description: String {
        if let holdings {
            if !holdings.complete { return "未能获取完整版本信息" }
            if film.isTV, let total, (1...9999).contains(total) {
                let missing = (1...total).filter { holdings.episodes[String($0)] == nil }
                if missing.isEmpty { return "本季已收齐" }
                if missing.count <= 5 { return "还缺第 " + missing.map(String.init).joined(separator: "、") + " 集" }
                return "还缺 \(missing.count) 集"
            }
            if let first = holdings.versions.first {
                return filmLine(
                    first.codec, first.size, holdings.versions.count > 1 ? "\(holdings.versions.count) 个版本" : nil)
            }
        }
        return ""
    }
    private var playback: URL? {
        guard let value = holdings?.url?.filmText ?? film.media_server_url,
            let url = URL(string: value), ["http", "https"].contains(url.scheme?.lowercased())
        else { return nil }
        return url
    }

    private var runtime: String? {
        guard let minutes = info?.runtime_minutes, minutes > 0 else { return detail?.runtime }
        if minutes < 60 { return "\(minutes) 分钟" }
        let remainder = minutes % 60
        return "\(minutes / 60) 小时" + (remainder == 0 ? "" : " \(remainder) 分")
    }

    private var scores: [HomeDetailRatingBadge] {
        guard let id = film.mediaID else { return home.map { HomeDetailRating.badges(for: $0) } ?? [] }
        var ratings = (home?.ratings ?? []) + extraRatings
        if let vote = info?.vote, vote > 0 && vote <= 10 {
            ratings.insert(HomeMediaRating(source: "tmdb", label: "TMDB", displayText: String(format: "%.1f", vote)), at: 0)
        }
        return HomeDetailRating.badges(for: MediaDetailItem(
            tmdbID: id, mediaType: film.type, title: film.title, year: film.released,
            posterPath: nil, backdropPath: nil, overview: nil, voteText: home?.voteText,
            ratings: ratings, isFavorite: false, rssID: nil))
    }

    var body: some View {
        Group {
            if let selected {
                TaskRecord(session: session, initial: selected, backTitle: "影片详情", parentFilm: film) {
                    self.selected = nil
                }
            } else {
                scrollingDetail
                    .background(Cinema.paper).foregroundStyle(Cinema.ink)
                    .onChange(of: home?.backdropPath, initial: true) { _, path in
                        if firstBackdrop == nil { firstBackdrop = film.art ?? path?.filmText }
                    }
                    .task(id: number) { await load() }
                    .task(id: info?.imdb_id) {
                        struct Response: Decodable { let ratings: [HomeMediaRating] }
                        guard let id = info?.imdb_id, id.wholeMatch(of: /tt[0-9]{7,12}/) != nil else { return }
                        let data: Response? = try? await session.api.companion("films/\(film.type)/ratings/\(id)")
                        if !Task.isCancelled { extraRatings = data?.ratings ?? [] }
                    }
            }
        }
        .sheet(item: $related) { MovieSheet(session: session, film: $0) }
        .fullScreenCover(isPresented: $resources) {
            ResourceWorkspace(session: session, film: film)
        }
        .fullScreenCover(item: $review) { entry in
            VersionFlow(session: session, entry: entry)
        }
        .alert("搜索未提交", isPresented: Binding(
            get: { searchError != nil }, set: { if !$0 { searchError = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(searchError ?? "")
        }
        .confirmationDialog(
            subscription == nil ? "添加共享订阅？" : "取消共享订阅？", isPresented: $confirm,
            titleVisibility: .visible
        ) {
            if let subscription {
                Button("取消订阅", role: .destructive) { Task { await update(subscription) } }
            } else {
                Button("添加订阅") { Task { await update(nil) } }
            }
            Button("返回", role: .cancel) {}
        } message: {
            Text("《\(film.title)》\(film.isTV ? "第 \(number) 季" : "")的订阅由服务器用户共享。")
        }
    }

    @ViewBuilder private var scrollingDetail: some View {
        let scroller = ScrollViewReader { scroll in
            ScrollView { content(scroll) }
        }
        if let detent {
            // Pull-to-refresh competes with the sheet's pan gesture in both detents.
            scroller
                .presentationContentInteraction(.resizes)
                .onChange(of: detent.wrappedValue) { _, size in
                    if size == .medium { section = .overview }
                }
        } else {
            scroller.refreshable {
                if session.canFavorite { await session.favorites.reload(session.api) }
                await load()
            }
        }
    }

    private func content(_ scroll: ScrollViewProxy) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            if !wide && detent == nil {
                FilmBack(title: origin, action: close).padding(.horizontal, 20)
            }
            cover
            VStack(alignment: .leading, spacing: 0) {
                if film.isTV, let seasons = info?.seasons, seasons.count > 1 {
                    Picker("季度", selection: Binding(get: { number }, set: { season = $0 })) {
                        ForEach(seasons, id: \.number) { Text("第 \($0.number) 季").tag($0.number) }
                    }
                }
                actions
                if let message { Text(message).foregroundStyle(Cinema.accent).font(.footnote) }
                if let detent, detent.wrappedValue == .medium {
                    ratings
                    Button { detent.wrappedValue = .large } label: {
                        Label("完整详情", systemImage: "chevron.up")
                            .font(.footnote.weight(.medium)).frame(maxWidth: .infinity, minHeight: 46)
                    }
                    .foregroundStyle(Cinema.accent)
                    .overlay(alignment: .top) { Divider() }
                    .padding(.top, 12)
                } else {
                    sections(scroll)
                }
            }
            .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { scoreWidth = $0 }
            .padding(.horizontal, 18).padding(.top, 10).padding(.bottom, 24)
        }
    }

    private var cover: some View {
        FilmBanner(
            api: session.api, image: film.image ?? home?.posterPath, backdrop: backdrop,
            original: nil, title: film.title,
            subtitle: filmLine(film.released ?? home?.year, runtime, HomeDetailSubtitle.genres(info?.genres ?? detail?.genres)),
            kind: film.kind, immersive: true, onBackdropFailure: { backdropFailed = true })
            .overlay(alignment: .topTrailing) {
                if detent != nil {
                    Button(action: close) {
                        Image(systemName: "xmark").font(.subheadline.weight(.semibold))
                            .foregroundStyle(.white).frame(width: 36, height: 36)
                            .background(.black.opacity(0.44), in: Circle())
                            .frame(width: 46, height: 46).contentShape(Rectangle())
                    }.buttonStyle(.plain).accessibilityLabel("关闭").padding(9)
                }
            }
    }

    @ViewBuilder private var ratings: some View {
        let badges = detent?.wrappedValue == .medium ? Array(scores.prefix(4)) : scores
        if !badges.isEmpty, scoreWidth > 0 {
            DetailRatings(badges: badges, width: scoreWidth).padding(.top, 16)
        }
    }

    private var available: [Section] {
        var result: [Section] = [.overview]
        if session.can("我的媒体库") { result.append(.library) }
        if session.hasInbox && film.mediaID != nil { result.append(.activity) }
        return result
    }

    @ViewBuilder private func sections(_ scroll: ScrollViewProxy) -> some View {
        let active = available.contains(section) ? section : .overview
        if available.count > 1 {
            LazyVStack(alignment: .leading, spacing: 0, pinnedViews: [.sectionHeaders]) {
                SwiftUI.Section {
                    VStack(alignment: .leading, spacing: 0) { sectionContent(active) }
                } header: {
                    tabs(active) { target in
                        section = target
                        if tabsPinned { scroll.scrollTo(Anchor.tabs, anchor: .top) }
                    }
                }
            }
            .id(Anchor.tabs)
            .onGeometryChange(for: Bool.self) { proxy in
                proxy.frame(in: .scrollView(axis: .vertical)).minY <= 0
            } action: { tabsPinned = $0 }
        } else {
            sectionContent(active)
        }
    }

    private func tabs(_ active: Section, select: @escaping (Section) -> Void) -> some View {
        ScrollView(.horizontal) {
            HStack(spacing: 24) {
                ForEach(available, id: \.self) { target in
                    Button { select(target) } label: {
                        Text(target.rawValue)
                            .font(.subheadline.weight(target == active ? .semibold : .regular))
                            .foregroundStyle(target == active ? Cinema.ink : Cinema.quiet)
                            .frame(minWidth: 44, minHeight: 50)
                            .overlay(alignment: .bottom) {
                                if target == active { Capsule().fill(Cinema.accent).frame(height: 2) }
                            }
                    }.buttonStyle(.plain).accessibilityAddTraits(target == active ? .isSelected : [])
                }
            }
        }
        .scrollIndicators(.hidden)
        .background(alignment: .bottom) { Divider() }
        .background(Cinema.paper)
    }

    @ViewBuilder private func sectionContent(_ active: Section) -> some View {
        switch active {
        case .overview:
            ratings
            FilmOverview(session: session, film: film, catalog: info, home: home, detail: detail) { related = $0 }
            if !fetching && info == nil && film.catalogID != nil {
                Button("重新获取影片资料") { Task { await load() } }.padding(.vertical)
            }
        case .library: collection
        case .activity: activity
        }
    }

    @ViewBuilder private var activity: some View {
        if let jobs {
            if jobs.isEmpty {
                Text("暂无任务记录").font(.callout).foregroundStyle(Cinema.quiet).padding(.vertical)
            }
            ForEach(jobs) { task in
                let isOrigin = task.id == originTaskID
                Button {
                    if isOrigin { close() } else { self.selected = task }
                } label: {
                    HStack(spacing: 12) {
                        VStack(alignment: .leading, spacing: 7) {
                            HStack {
                                StageMark(state: task.state, progress: task.progress)
                                Text(InboxItem.label(task.state))
                            }.font(.subheadline).foregroundStyle(Cinema.quiet)
                            if let episode = task.episode?.filmText { Text(episode).font(.headline) }
                            if let formats = task.listFormats { FilmListFormats(formats: formats) }
                            Text(task.summary).font(.caption).foregroundStyle(Cinema.quiet)
                        }
                        Spacer(minLength: 0)
                        Text(isOrigin ? "返回任务" : "查看任务")
                            .font(.footnote).foregroundStyle(Cinema.accent)
                        Image(systemName: isOrigin ? "chevron.left" : "chevron.right").font(.caption).foregroundStyle(
                            Cinema.accent)
                    }.padding(.vertical, 17).contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityIdentifier("film.task.\(task.id)")
                Divider()
            }
        } else if !fetching {
            Text("任务状态暂不可用").font(.footnote).padding(.vertical)
        }
    }

    private var collection: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack {
                if let holdings, holdings.local, !film.isTV, !holdings.versions.isEmpty {
                    Text("馆藏版本").font(Cinema.heading(22)).accessibilityAddTraits(.isHeader)
                } else {
                    Label(spec, systemImage: "books.vertical").font(.headline)
                }
                Spacer()
                if let playback {
                    Button {
                        openURL(playback)
                    } label: {
                        Label("打开", systemImage: "play.fill").font(.footnote).frame(minHeight: 44)
                    }
                }
            }
            if let holdings, !film.isTV, holdings.local, !holdings.versions.isEmpty {
                FilmEditions(holdings: holdings)
            } else if !description.isEmpty {
                Text(description).font(.caption).foregroundStyle(Cinema.quiet)
            }
            if let holdings, !holdings.versions.isEmpty || !holdings.episodes.isEmpty {
                VStack(spacing: 0) {
                    CinemaDisclosureButton(
                        expanded: $compare, title: film.isTV ? "已收录剧集" : "文件与音轨", alignment: .leading
                    )
                    LazyVStack(alignment: .leading, spacing: 0) {
                        ForEach(versions(holdings), id: \.self) { version in
                            Text(version).font(.caption).frame(maxWidth: .infinity, alignment: .leading)
                                .padding(.vertical, 5).textSelection(.enabled)
                        }
                    }
                    .cinemaReveal(compare)
                }
            }
        }.padding(.vertical, 15)
    }

    private func versions(_ holdings: FilmHoldings) -> [String] {
        func label(_ version: FilmHoldings.Version) -> String {
            var lines = [filmLine(version.spec, version.codec, version.size)]
            if let detail = version.video_detail?.filmText { lines.append(detail) }
            lines += version.audioLines
            if let inferred = version.inference_note?.filmText { lines.append("推断项 · " + inferred) }
            if let file = version.file?.filmText { lines.append(file) }
            return lines.joined(separator: "\n")
        }
        if film.isTV {
            return holdings.episodes.keys.compactMap(Int.init).sorted().map { n in
                filmLine(
                    String(format: "E%02d", n), holdings.episodes[String(n)]?.map(label).joined(separator: "\n"))
            }
        }
        return holdings.versions.enumerated().map { "版本 \($0.offset + 1) · " + label($0.element) }
    }

    @ViewBuilder private var actions: some View {
        HStack(alignment: .top, spacing: FilmActionMetrics.spacing) {
            FilmActionBar {
                if session.can("资源搜索"), let mediaID = film.mediaID {
                    searchButton(ResourceSearchSubject(type: film.type, mediaID: mediaID,
                                                       season: film.isTV ? number : nil))
                    if session.can("订阅管理") {
                        Button { confirm = true } label: {
                            FilmActionLabel(title: subscriptionTitle,
                                            systemImage: subscription == nil ? "bell" : "bell.fill",
                                            selected: subscription != nil)
                        }
                        .disabled(subscriptions == nil || fetching || saving)
                        .accessibilityAddTraits(subscription != nil ? .isSelected : [])
                        .accessibilityIdentifier("detail.subscribe")
                        .accessibilityHint(subscription == nil ? "确认订阅" : "管理订阅")
                    }
                } else if session.can("订阅管理"), film.mediaID != nil {
                    subscriptionLine
                }
            }
            if session.canFavorite, film.favoriteKey != nil {
                FavoriteHeart(session: session, film: film)
            }
        }
        if session.canFavorite, film.favoriteKey != nil {
            if let error = session.favorites.error {
                Text(error).font(.footnote).foregroundStyle(Cinema.accent)
            } else if session.favorites.entry(film)?.pending == true {
                Text("已收藏，入库后同步到 Jellyfin").font(.footnote).foregroundStyle(Cinema.quiet)
            }
        }
    }

    private func searchButton(_ subject: ResourceSearchSubject) -> some View {
        let searches = session.resourceSearches
        let submitted = searches.entry(for: subject)
        let submitting = searches.submitting.contains(subject)
        return Button {
            if !session.resourceReview {
                resources = true
            } else if let submitted {
                review = submitted
            } else {
                Task { [backdrop] in
                    do { try await searches.submit(subject, film: film, backdrop: backdrop, api: session.api) }
                    catch { searchError = error.localizedDescription }
                }
            }
        } label: {
            FilmActionLabel(title: submitting ? "提交中…" : submitted == nil ? "查找资源" : "查看结果",
                            systemImage: submitted == nil ? "magnifyingglass" : "list.bullet", search: true)
        }
        .disabled(submitting)
        .accessibilityIdentifier("detail.search")
        .accessibilityHint(submitted == nil ? "查找可用资源" : "已提交后台搜索，可在资源搜索历史查看")
    }

    private var subscriptionTitle: String {
        if subscriptions == nil { return fetching ? "查询中" : "待核对" }
        return subscription == nil ? "订阅" : "已订阅"
    }

    private var subscriptionLine: some View {
        let label = subscriptions != nil && subscription == nil ? "未订阅" : subscriptionTitle
        return Label(filmLine(label, film.isTV ? "第 \(number) 季" : nil),
                     systemImage: subscription == nil ? "bell" : "bell.fill")
            .font(.subheadline).foregroundStyle(subscription == nil ? Cinema.quiet : Cinema.ink)
            .frame(minHeight: 44)
    }

    private func update(_ existing: FilmSubscription?) async {
        guard !saving, let id = film.mediaID else { return }
        saving = true
        defer { saving = false }
        var body: [String: any Sendable] = [
            "id": id, "title": film.title, "type": film.type, "operation": existing == nil ? "add" : "remove",
        ]
        body["subscription"] = existing?.id
        if film.isTV {
            if let existing { body["season"] = existing.season } else { body["season"] = number }
        }
        do {
            let _: CompanionReply = try await session.api.companion("films/subscription", body: body)
            session.changed()
            await load()
        } catch { message = error.localizedDescription }
    }

    private func load() async {
        let requested = number
        if firstBackdrop == nil { firstBackdrop = film.art }
        fetching = true
        message = nil
        compare = false
        holdings = nil
        defer { if !Task.isCancelled { fetching = false } }
        async let catalog = try? session.api.catalog(film)
        if session.can("我的媒体库"), film.mediaID != nil || film.item_id?.filmText != nil {
            let result = try? await session.api.holdings(film, season: requested)
            guard !Task.isCancelled else { return }
            holdings = result
        }
        if let mid = film.mediaID {
            if session.hasInbox {
                let page: InboxPage? = try? await session.api.companion(
                    "activity", query: ["film": film.type + ":" + mid])
                guard !Task.isCancelled else { return }
                jobs = page?.items.filter { $0.state != "ready" || $0.id == originTaskID }
            }
            if session.can("订阅管理") {
                struct Subscriptions: Decodable { let items: [FilmSubscription] }
                let response: Subscriptions? = try? await session.api.companion(
                    "films/\(film.type)/\(mid)/subscriptions")
                guard !Task.isCancelled else { return }
                subscriptions = response?.items
            }
        }
        let data = await catalog
        if !Task.isCancelled, let data {
            info = data
            if firstBackdrop == nil { firstBackdrop = film.art ?? data.backdrop?.filmText }
        }
    }
}
