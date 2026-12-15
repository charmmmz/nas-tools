import SwiftUI

struct FilmBrowser: View {
    let session: CompanionSession
    let library: Bool
    let navigate: (AppTab) -> Void
    @State private var items: [CompanionFilm] = []
    @State private var selected: String?
    @State private var text = ""
    @State private var filter = "all"
    @State private var page = 0
    @State private var more = false
    @State private var loading = false
    @State private var message: String?
    @State private var requestID = UUID()
    @State private var find = false
    @State private var history = false
    @State private var reload = 0
    @AppStorage("companion.library.grid") private var grid = false
    @Environment(\.dynamicTypeSize) private var typeSize

    private var query: String { text.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var command: Bool { !library && query.hasPrefix(">") }
    private var rows: [CompanionFilm] {
        if library || filter == "all" { return items }
        return items.filter { $0.type == filter }
    }

    var body: some View {
        CompanionColumns(items: rows, selected: $selected) { current in
            VStack(spacing: 0) {
                header
                if !library || find {
                    CompanionField(text: $text, placeholder: library ? "筛选片库" : "输入片名，或用 > 查找页面")
                }
                if command {
                    commands
                } else {
                    if !library {
                        FilmFilters(entries: [("all", "全部"), ("MOV", "电影"), ("TV", "剧集")], selection: $filter)
                    } else {
                        Divider().padding(.horizontal, 20).padding(.top, 7)
                    }
                    catalog(current)
                }
            }
        } detail: { film, wide in
            FilmSummary(session: session, film: film, origin: library ? "片库" : "搜索", wide: wide) {
                selected = nil
            }
        }
        .task(id: query) {
            selected = nil
            requestID = UUID()
            items = []
            more = false
            loading = false
            message = nil
            if command || (!library && query.isEmpty) { return }
            if !query.isEmpty { try? await Task.sleep(for: .milliseconds(360)) }
            guard !Task.isCancelled else { return }
            await fetch()
        }
        .onChange(of: filter) { selected = nil }
        .onChange(of: session.changes) {
            Task { await fetch(preservingPages: true) }
        }
        .sheet(isPresented: $history) {
            ResourceWorkspace(session: session, film: nil)
        }
    }

    private var header: some View {
        CompanionHeader(title: library ? "片库" : "搜索") {
            if library {
                Button {
                    find.toggle()
                    text = ""
                } label: {
                    Image(systemName: find ? "xmark" : "magnifyingglass").frame(width: 44, height: 44)
                }.accessibilityLabel(find ? "关闭片库搜索" : "搜索片库")
                Button {
                    grid.toggle()
                } label: {
                    Image(systemName: grid ? "list.bullet" : "square.grid.2x2").frame(width: 44, height: 44)
                }.accessibilityLabel(grid ? "切换列表" : "切换海报")
            } else {
                Button {
                    history = true
                } label: {
                    Image(systemName: "clock.arrow.circlepath").frame(width: 44, height: 44)
                }.accessibilityLabel("资源搜索历史")
            }
        }
    }

    private var commands: some View {
        let word = query.dropFirst().trimmingCharacters(in: .whitespaces)
        return List(AppTab.allCases.filter { $0 != .search && (word.isEmpty || $0.title.contains(word)) }) {
            tab in
            Button {
                text = ""
                navigate(tab)
            } label: {
                Label(tab.title, systemImage: tab.systemImage)
            }.listRowBackground(Color.clear)
        }.listStyle(.plain).scrollContentBackground(.hidden)
    }

    private func catalog(_ current: String?) -> some View {
        let tiles = grid && library
        return ScrollView {
            if let message {
                VStack {
                    Text(message).font(.footnote).foregroundStyle(Cinema.accent)
                    Button("重新加载") { Task { await fetch() } }
                }.padding()
            }
            if rows.isEmpty && !loading && message == nil {
                if !library && query.isEmpty {
                    ContentUnavailableView(
                        "搜索电影、剧集", systemImage: "magnifyingglass",
                        description: Text("可按片名搜索，或从右上角查看资源搜索历史。"))
                } else {
                    ContentUnavailableView(library && text.isEmpty ? "暂无已同步的影片" : "没有匹配影片", systemImage: "film")
                }
            }
            let columns =
                tiles
                ? [GridItem(.adaptive(minimum: typeSize.isAccessibilitySize ? 200 : 118), spacing: 14)]
                : [GridItem(.flexible())]
            LazyVGrid(columns: columns, alignment: .leading, spacing: tiles ? 18 : 0) {
                ForEach(rows) { film in
                    Button {
                        selected = film.id
                    } label: {
                        FilmListRow(
                            film: film, api: session.api, library: library, grid: tiles,
                            selected: current == film.id, reload: reload
                        )
                        .frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
                    }.buttonStyle(.plain).accessibilityIdentifier("film." + film.id)
                }
            }.padding(.horizontal, tiles ? 20 : 10).padding(.top, tiles ? 16 : 2)
            if loading {
                ProgressView().padding()
            } else if more {
                Button("载入更多") { Task { await fetch(next: true) } }.padding()
            }
        }
        .scrollDismissesKeyboard(.interactively)
        .refreshable { await fetch() }
    }

    private func fetch(next: Bool = false, preservingPages: Bool = false) async {
        guard !command, library || !query.isEmpty else { return }
        let id = UUID()
        requestID = id
        loading = true
        defer { if id == requestID { loading = false } }
        let start = next ? page + 1 : 1
        let end = preservingPages ? max(1, page) : start
        let term = query
        do {
            var results: [CompanionFilm] = next ? items : []
            var keys = Set(results.map(\.id))
            for index in start...end {
                let response: CompanionPage = try await session.api.companion(
                    library ? "library" : "films", query: ["q": term, "page": String(index), "source": "tmdb"])
                guard !Task.isCancelled, id == requestID, term == query else { return }
                results.append(contentsOf: response.items.filter { keys.insert($0.id).inserted })
                let hasMore = response.more ?? (index < (response.pages ?? 1))
                if !hasMore || index == end {
                    items = results
                    page = index
                    more = hasMore
                    if !next { reload += 1 }
                    message = response.unavailable?.isEmpty == false ? "部分状态暂时不可用" : nil
                    break
                }
            }
        } catch {
            if id == requestID && !Task.isCancelled { message = error.localizedDescription }
        }
    }
}

struct ResourceWorkspace: View {
    let session: CompanionSession
    let film: CompanionFilm?
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            SearchView(api: session.api, imageBaseURL: session.api.baseURL, isActive: false,
                       initialFilm: film?.candidate, reviewSession: session.resourceReview ? session : nil)
                .navigationTitle(film?.title ?? "资源搜索历史")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
        }
    }
}
