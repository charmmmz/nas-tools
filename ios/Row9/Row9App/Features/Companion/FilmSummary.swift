import SwiftUI

struct FilmSummary: View {
    let session: CompanionSession
    let film: CompanionFilm
    let origin: String
    let wide: Bool
    let close: () -> Void
    @Environment(\.dynamicTypeSize) private var typeSize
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
        return info?.backdrop?.filmText ?? initial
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
        guard let minutes = info?.runtime_minutes, minutes > 0 else { return nil }
        if minutes < 60 { return "\(minutes) 分钟" }
        let remainder = minutes % 60
        return "\(minutes / 60) 小时" + (remainder == 0 ? "" : " \(remainder) 分")
    }

    private var scores: [HomeDetailRatingBadge] {
        guard let id = film.mediaID else { return [] }
        var ratings = extraRatings
        if let vote = info?.vote, vote > 0 && vote <= 10 {
            ratings.insert(HomeMediaRating(source: "tmdb", label: "TMDB", displayText: String(format: "%.1f", vote)), at: 0)
        }
        return HomeDetailRating.badges(for: MediaDetailItem(
            tmdbID: id, mediaType: film.type, title: film.title, year: film.released,
            posterPath: nil, backdropPath: nil, overview: nil, voteText: nil,
            ratings: ratings, isFavorite: false, rssID: nil))
    }

    var body: some View {
        Group {
            if let selected {
                TaskRecord(session: session, initial: selected, backTitle: "影片详情") {
                    self.selected = nil
                }
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        if !wide { FilmBack(title: origin, action: close) }
                        FilmBanner(
                            api: session.api, image: film.image, backdrop: backdrop,
                            original: film.original_title, title: film.title,
                            subtitle: filmLine(film.released, runtime, HomeDetailSubtitle.genres(info?.genres)), kind: film.kind,
                            onBackdropFailure: { backdropFailed = true })
                        if film.isTV, let seasons = info?.seasons, seasons.count > 1 {
                            Picker("季度", selection: Binding(get: { number }, set: { season = $0 })) {
                                ForEach(seasons, id: \.number) { Text("第 \($0.number) 季").tag($0.number) }
                            }.padding(.top, 5)
                        }
                        if session.can("资源搜索"), let mediaID = film.mediaID {
                            actions(for: ResourceSearchSubject(type: film.type, mediaID: mediaID,
                                                              season: film.isTV ? number : nil))
                                .padding(.top, 16)
                        } else if session.can("订阅管理"), film.mediaID != nil {
                            subscriptionLine
                        }
                        let badges = scores
                        if !badges.isEmpty, scoreWidth > 0 {
                            DetailRatings(badges: badges, width: scoreWidth).padding(.top, 16)
                        }
                        if session.can("我的媒体库") {
                            collection
                            Divider()
                        }
                        if session.hasInbox, film.mediaID != nil {
                            if let jobs {
                                ForEach(jobs) { task in
                                    Button {
                                        self.selected = task
                                    } label: {
                                        HStack(spacing: 12) {
                                            VStack(alignment: .leading, spacing: 7) {
                                                HStack {
                                                    StageMark(state: task.state, progress: task.progress)
                                                    Text(InboxItem.label(task.state))
                                                }.font(.subheadline).foregroundStyle(Cinema.quiet)
                                                Text(
                                                    filmLine(task.episode, task.resolution, task.effect).filmText
                                                        ?? task.title
                                                )
                                                .font(.headline)
                                                Text(task.summary).font(.caption).foregroundStyle(Cinema.quiet)
                                            }
                                            Spacer(minLength: 0)
                                            Label("查看任务", systemImage: "chevron.right").labelStyle(.titleOnly)
                                                .font(.footnote).foregroundStyle(Cinema.accent)
                                            Image(systemName: "chevron.right").font(.caption).foregroundStyle(
                                                Cinema.accent)
                                        }.padding(.vertical, 17).contentShape(Rectangle())
                                    }.buttonStyle(.plain).accessibilityIdentifier("film.task.\(task.id)")
                                    Divider()
                                }
                            } else if !fetching {
                                Text("任务状态暂不可用").font(.footnote).padding(.vertical)
                            }
                        }
                        if let message { Text(message).foregroundStyle(Cinema.accent).font(.footnote) }
                        if let overview = info?.overview?.filmText {
                            DetailSection("简介") {
                                Text(overview).font(.callout).lineSpacing(5).foregroundStyle(Cinema.ink.opacity(0.82))
                            }.padding(.vertical)
                        }
                        if let info, info.directors?.isEmpty == false || info.cast?.isEmpty == false {
                            DetailSection("主创与演员") {
                                if let directors = info.directors, !directors.isEmpty {
                                    Text((film.isTV ? "主创　" : "导演　") + directors.joined(separator: "、"))
                                }
                                if let cast = info.cast, !cast.isEmpty {
                                    Text("演员　" + cast.joined(separator: "、"))
                                }
                            }.font(.callout)
                        }
                    }
                    .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { scoreWidth = $0 }
                    .padding(.horizontal, 20).padding(.top, wide ? 24 : 6).padding(.bottom, 20)
                }
                .refreshable { await load() }
                .task(id: number) { await load() }
                .task(id: info?.imdb_id) {
                    struct Response: Decodable { let ratings: [HomeMediaRating] }
                    guard let id = info?.imdb_id, id.wholeMatch(of: /tt[0-9]{7,12}/) != nil else { return }
                    let data: Response? = try? await session.api.companion("films/\(film.type)/ratings/\(id)")
                    if !Task.isCancelled { extraRatings = data?.ratings ?? [] }
                }
            }
        }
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
                DisclosureGroup(film.isTV ? "查看已收录剧集" : "查看文件与音轨", isExpanded: $compare) {
                    if compare {
                        ForEach(versions(holdings), id: \.self) { version in
                            Text(version).font(.caption).frame(maxWidth: .infinity, alignment: .leading)
                                .padding(.vertical, 5).textSelection(.enabled)
                        }
                    }
                }.font(.footnote)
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

    @ViewBuilder private func actions(for subject: ResourceSearchSubject) -> some View {
        let searches = session.resourceSearches
        let submitted = searches.entry(for: subject)
        let submitting = searches.submitting.contains(subject)
        let layout = typeSize.isAccessibilitySize || scoreWidth < 280
            ? AnyLayout(VStackLayout(spacing: 10)) : AnyLayout(HStackLayout(spacing: 10))
        layout {
            Button {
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
                Label(submitting ? "提交中…" : submitted == nil ? "搜索资源" : "查看结果",
                      systemImage: submitted == nil ? "magnifyingglass" : "list.bullet")
                    .frame(maxWidth: .infinity, minHeight: 47)
                    .foregroundStyle(Cinema.paper).background(Cinema.ink, in: Capsule())
            }
            .disabled(submitting)
            if session.can("订阅管理") {
                Button { confirm = true } label: {
                    Label(subscriptionTitle, systemImage: subscription == nil ? "bookmark" : "bookmark.fill")
                        .frame(maxWidth: .infinity, minHeight: 47)
                        .foregroundStyle(subscription == nil ? Cinema.ink : Cinema.accent)
                        .background(Cinema.surface, in: Capsule())
                        .overlay { Capsule().strokeBorder(Cinema.line) }
                }
                .disabled(subscriptions == nil || fetching || saving)
                .accessibilityHint(subscription == nil ? "确认订阅" : "管理订阅")
            }
        }.buttonStyle(.plain).font(.subheadline.weight(.semibold))
        if submitted != nil {
            Text("已提交后台搜索，可随时到「资源搜索历史」查看。")
                .font(.footnote).foregroundStyle(Cinema.quiet).padding(.top, 8)
        }
    }

    private var subscriptionTitle: String {
        if subscriptions == nil { return fetching ? "查询订阅中" : "订阅状态未知" }
        return subscription == nil ? "订阅" : "已订阅"
    }

    private var subscriptionLine: some View {
        let label = subscriptions != nil && subscription == nil ? "未订阅" : subscriptionTitle
        return Label(filmLine(label, film.isTV ? "第 \(number) 季" : nil),
                     systemImage: subscription == nil ? "bookmark" : "bookmark.fill")
            .font(.subheadline).foregroundStyle(subscription == nil ? Cinema.quiet : Cinema.accent)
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
                jobs = page?.items.filter { $0.state != "ready" }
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
