import SwiftUI

struct ActivityFileReview: View {
    let session: CompanionSession
    let item: InboxItem
    let conflict: Bool
    let completed: () async -> Void
    @State private var presenting = false

    var body: some View {
        Button("核对文件", systemImage: "doc.text.magnifyingglass") { presenting = true }
            .buttonStyle(.borderedProminent).buttonBorderShape(.capsule).tint(Cinema.ink)
            .foregroundStyle(Cinema.paper).padding(.bottom, 14)
            .sheet(isPresented: $presenting) {
                ReviewMovie(session: session, item: item, conflict: conflict) {
                    presenting = false
                    await completed()
                }
            }
    }
}

private struct ReviewMovie: View {
    struct File: Decodable {
        let name: String
        let folder: String
    }
    struct Inspection: Decodable {
        let source: File
        let query: String
    }
    struct Preview: Decodable {
        struct Movie: Decodable { let title: String }
        let movie: Movie
        let source, target: File
        let old: File?
        let ticket, method: String
        let subtitles: [String]
    }
    struct Result: Decodable { let state: String }

    let session: CompanionSession
    let item: InboxItem
    let conflict: Bool
    let completed: () async -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var inspection: Inspection?
    @State private var preview: Preview?
    @State private var query = ""
    @State private var results: [CompanionFilm]?
    @State private var subtitles = true
    @State private var waiting: String?
    @State private var error: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if let preview { confirmation(preview) }
                    else if let inspection { search(inspection) }
                    if let waiting { CinemaLoading(waiting) }
                    else if let error {
                        Text(error).foregroundStyle(Cinema.accent).font(.subheadline)
                        if inspection == nil && preview == nil { Button("重新核对") { Task { await inspect() } } }
                    }
                }.frame(maxWidth: .infinity, alignment: .leading).padding(20)
            }
            .disabled(waiting != nil)
            .background(Cinema.paper).foregroundStyle(Cinema.ink)
            .navigationTitle("核对文件").navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }.disabled(waiting == "正在提交整理")
                }
            }
        }
        .interactiveDismissDisabled(waiting == "正在提交整理")
        .task { await inspect() }
    }

    @ViewBuilder private func search(_ inspection: Inspection) -> some View {
        Text(inspection.source.name).font(.footnote).foregroundStyle(Cinema.quiet)
        HStack {
            TextField("片名或 TMDB 编号", text: $query)
                .textFieldStyle(.roundedBorder).autocorrectionDisabled().submitLabel(.search)
                .onSubmit { Task { await lookup() } }
                .onChange(of: query) { results = nil }
            Button("搜索") { Task { await lookup() } }.disabled(query.trimmingCharacters(in: .whitespaces).isEmpty)
        }
        if let results, waiting == nil && error == nil {
            if results.isEmpty { Text("没有匹配的电影").foregroundStyle(Cinema.quiet) }
            ForEach(results) { film in
                Button {
                    if let mid = film.mediaID { Task { await plan(mid) } }
                } label: {
                    HStack {
                        HomeAuthenticatedRemoteImage(path: film.image, baseURL: session.api.baseURL, api: session.api)
                            .frame(width: 40, height: 60).clipShape(RoundedRectangle(cornerRadius: 5))
                        Text(filmLine(film.title, film.released))
                        Spacer()
                        Image(systemName: "chevron.right").foregroundStyle(Cinema.quiet)
                    }.contentShape(Rectangle())
                }.buttonStyle(.plain)
            }
        }
    }

    @ViewBuilder private func confirmation(_ plan: Preview) -> some View {
        Text(plan.movie.title).font(Cinema.heading(23))
        Text(plan.source.name).font(.footnote).foregroundStyle(Cinema.quiet)
        if let old = plan.old {
            Text("保留原文件").font(.headline)
            Text(old.name).font(.footnote)
        }
        Text(plan.method == "copy" ? "复制到" : "硬链接到").font(.headline)
        Text(plan.target.folder + "/" + plan.target.name).font(.footnote).textSelection(.enabled)
        if !plan.subtitles.isEmpty {
            Toggle("同时整理 \(plan.subtitles.count) 个字幕文件", isOn: $subtitles)
        }
        Button {
            Task { await submit(plan) }
        } label: {
            Text(plan.old == nil ? "确认匹配并整理" : "保留两个版本").frame(maxWidth: .infinity, minHeight: 42)
        }.buttonStyle(.borderedProminent).buttonBorderShape(.capsule).tint(Cinema.ink).foregroundStyle(Cinema.paper)
        if !conflict { Button("重新选择电影") { preview = nil; error = nil } }
    }

    private func request<T: Decodable & Sendable>(_ operation: String, _ extra: [String: any Sendable] = [:]) async throws -> T {
        var body = extra
        body["id"] = item.id
        body["revision"] = item.revision
        return try await session.api.companion("activity/review/" + operation, body: body)
    }

    private func inspect() async {
        await run("正在核对文件") {
            if conflict { preview = try await request("inspect") }
            else {
                let value: Inspection = try await request("inspect")
                query = value.query
                inspection = value
            }
        }
        if !conflict, inspection != nil, !query.isEmpty, !Task.isCancelled { await lookup() }
    }

    private func lookup() async {
        let text = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        if text.wholeMatch(of: /[1-9][0-9]{0,15}/) != nil { await plan(text); return }
        await run("正在搜索电影") {
            let page: CompanionPage = try await session.api.companion("films", query: ["q": text, "source": "tmdb"])
            results = page.items.filter { !$0.isTV && $0.mediaID != nil }
        }
    }

    private func plan(_ mid: String) async {
        await run("正在核对入库路径") { preview = try await request("preview", ["tmdbid": mid]) }
    }

    private func submit(_ plan: Preview) async {
        await run("正在提交整理") {
            let _: Result = try await request("commit", [
                "ticket": plan.ticket, "decision": plan.old == nil ? "import" : "both",
                "method": plan.method, "subtitles": subtitles,
            ])
            await completed()
        }
    }

    private func run(_ label: String, work: () async throws -> Void) async {
        guard waiting == nil else { return }
        waiting = label
        error = nil
        defer { waiting = nil }
        do { try await work() }
        catch { if !Task.isCancelled { self.error = error.localizedDescription } }
    }
}
