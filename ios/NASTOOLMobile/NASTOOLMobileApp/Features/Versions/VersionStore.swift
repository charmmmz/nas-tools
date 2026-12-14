import Foundation
import Observation

struct VersionEntry: Identifiable {
    let id = UUID()
    let title: String
    var year: String?
    var original: String?
    var backdrop: String?
    var poster: String?
    var searchID: String?
    var film: CompanionFilm?
    var season: Int?
}

private struct ReleasePage: Decodable {
    let running: Bool
    let failed: Bool?
    let items: [ReleaseOption]
    let backdrop, title: String?
}

@MainActor @Observable
final class VersionStore {
    enum Page: String {
        case list = "选择版本"
        case compare = "版本比较"
        case score = "推荐分"
        case confirm = "确认下载"
    }
    enum Sort: String, CaseIterable {
        case score = "推荐优先"
        case seeds = "做种最多"
        case small = "体积最小"
        case original = "原始顺序"
    }
    let entry: VersionEntry
    let session: CompanionSession
    private(set) var searchID: String?
    private(set) var releases: [ReleaseOption] = []
    private(set) var selected: [ReleaseOption] = []
    private(set) var current: ReleaseOption? {
        didSet {
            if oldValue?.target != current?.target {
                library = nil
                fileIndex = 0
                shelfNote = ""
            }
        }
    }
    private(set) var page = Page.list
    private(set) var plan: DownloadPlan?
    private(set) var loading = false
    private(set) var failure: String?
    private(set) var preferences = ScorePreferences()
    private(set) var saving = false
    private(set) var preferencesReady = false
    private(set) var preferenceError: String?
    private var library: FilmHoldings?
    private(set) var shelfNote = ""
    private(set) var backdrop: String?
    private(set) var title: String
    private var scoreFrom = Page.list
    private var confirmFrom = Page.list
    private var beforeScore: ReleaseOption?
    var fileIndex = 0
    var differences = false
    var order = Sort.score
    var filter = ""
    var listPosition: Int?

    init(session: CompanionSession, entry: VersionEntry) {
        self.session = session
        self.entry = entry
        searchID = entry.searchID
        title = entry.title
        backdrop = entry.backdrop
    }

    var target: ReleaseTarget? { current?.target }
    var versions: [FilmHoldings.Version] { target?.versions(in: library) ?? [] }
    var file: FilmHoldings.Version? { versions.indices.contains(fileIndex) ? versions[fileIndex] : nil }
    var shelf: VersionSpecs? { file.map { VersionSpecs($0, server: library?.server) } }
    var scoreFromList: Bool { page == .score && scoreFrom == .list }
    var canCompare: Bool { !selected.isEmpty }
    var canPick: Bool { page == .compare || (page == .score && !scoreFromList) }
    var stage: String { page == .confirm && plan?.step != .preview ? "下载任务" : page.rawValue }

    func score(_ x: ReleaseOption) -> RecommendationScore {
        RecommendationScore(x, weight: preferences.weight)
    }

    var ordered: [ReleaseOption] {
        let term = filter.trimmingCharacters(in: .whitespaces)
        let rows =
            term.isEmpty
            ? releases
            : releases.filter {
                [$0.name, $0.media, $0.group, $0.target.episode, $0.specs[.site], $0.title].contains {
                    $0.localizedCaseInsensitiveContains(term)
                }
            }
        switch order {
        case .original: return rows
        case .small: return rows.sorted { ($0.bytes ?? .infinity) < ($1.bytes ?? .infinity) }
        case .seeds: return rows.sorted { ($0.seeds ?? -1) > ($1.seeds ?? -1) }
        case .score:
            return rows.map { ($0, score($0).total) }.sorted {
                $0.1 == $1.1 ? ($0.0.seeds ?? -1) > ($1.0.seeds ?? -1) : $0.1 > $1.1
            }.map(\.0)
        }
    }

    func toggle(_ x: ReleaseOption) {
        if let index = selected.firstIndex(where: { $0.id == x.id }) {
            selected.remove(at: index)
            if current?.id == x.id { current = selected.first }
        } else {
            if selected.first?.target != x.target { selected.removeAll() }
            if selected.count == 2 { selected.removeFirst() }
            selected.append(x)
            current = x
        }
    }

    func compare() {
        guard let first = selected.first else { return }
        if !selected.contains(where: { $0.id == current?.id }) { current = first }
        page = .compare
    }

    func pageToList() {
        if canPick { page = .list }
    }

    func pick(_ x: ReleaseOption) {
        guard canPick, selected.contains(where: { $0.id == x.id }) else { return }
        current = x
    }

    func showScore(_ x: ReleaseOption) {
        scoreFrom = page
        beforeScore = current
        current = x
        page = .score
    }

    func confirm(_ option: ReleaseOption) {
        guard let searchID, page != .confirm, session.can("下载管理") else { return }
        confirmFrom = page
        if page == .list { beforeScore = current }
        current = option
        plan = DownloadPlan(session: session, searchID: searchID, option: option)
        page = .confirm
    }

    func back() {
        switch page {
        case .list: return
        case .compare:
            page = .list
            return
        case .score: page = scoreFrom
        case .confirm:
            guard plan?.busy != true else { return }
            page = confirmFrom
            plan = nil
        }
        if page == .list { current = selected.first { $0.id == beforeScore?.id } ?? selected.first }
    }

    func load() async {
        guard !loading, releases.isEmpty else { return }
        loading = true
        failure = nil
        defer { loading = false }
        do {
            if searchID == nil, let film = entry.film, let mid = film.mediaID {
                struct Start: Decodable { let search_id: String }
                var fields: [String: any Sendable] = ["title": film.title, "type": film.type, "id": mid]
                if film.isTV { fields["season"] = entry.season }
                let started: Start = try await session.api.companion("searches", body: fields)
                searchID = started.search_id
            }
            guard let searchID, searchID.wholeMatch(of: /[a-zA-Z0-9_-]{1,128}/) != nil else {
                failure = "搜索记录无效，请重新搜索。"
                return
            }
            for _ in 0..<120 {
                let result: ReleasePage = try await session.api.companion("searches/" + searchID)
                try Task.checkCancellation()
                if result.running {
                    try await Task.sleep(for: .seconds(1.4))
                    continue
                }
                releases = result.items
                if entry.film == nil { title = result.title?.filmText ?? entry.title }
                if backdrop == nil { backdrop = result.backdrop?.filmText }
                if releases.isEmpty { failure = result.failed == true ? "搜索未完成，请重试。" : "没有可用资源。" }
                return
            }
            failure = "仍在搜索，可稍后从搜索历史查看。"
        } catch {
            if !Task.isCancelled { failure = error.localizedDescription }
        }
    }

    func refreshLibrary() async {
        guard let target else { return }
        library = nil
        fileIndex = 0
        guard session.can("我的媒体库") else {
            shelfNote = "无片库权限"
            return
        }
        guard let lookup = target.lookup else {
            shelfNote = target.kind == "TV" ? "仅支持单集对照" : "无法匹配馆藏"
            return
        }
        shelfNote = "正在核对…"
        do {
            let result: FilmHoldings = try await session.api.companion(
                "films/\(target.kind)/\(target.mediaID)/library", query: ["season": String(lookup.season)])
            guard self.target == target, !Task.isCancelled else { return }
            library = result
            if !result.local {
                shelfNote = "未入库"
            } else if !result.complete {
                shelfNote = "馆藏信息不全"
            } else if file == nil {
                shelfNote = target.kind == "TV" ? "本集未入库" : "未找到版本"
            } else {
                shelfNote = ""
            }
        } catch {
            if !Task.isCancelled && self.target == target { shelfNote = "馆藏读取失败" }
        }
    }

    func updatePreferences(weight: Int? = nil, profile: PlaybackProfile? = nil) async {
        guard !saving else { return }
        saving = true
        defer { saving = false }
        var body: [String: any Sendable]?
        if let weight { body = ["weight": weight] }
        if let p = profile {
            let values: [String: any Sendable] = [
                "device": p.device, "player": p.player, "dv": p.dv, "truehd": p.truehd, "dtsx": p.dtsx,
            ]
            body = ["profile": values]
        }
        do {
            let saved: ScorePreferences = try await session.api.companion("resource-preferences", body: body)
            preferences = saved
            preferencesReady = true
            preferenceError = nil
        } catch {
            preferenceError = body == nil ? "暂时使用默认评分，点此重试" : "未保存，仍使用原偏好"
        }
    }
}
