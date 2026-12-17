import SwiftUI

struct LibraryShelf: View {
    let api: NastoolAPIClient
    let store: ForYouStore
    @State private var rows = false
    @State private var term = ""
    @State private var detail: MediaDetailItem?
    @State private var cache = HomeMediaDetailCache()
    @State private var detent = PresentationDetent.medium
    @Environment(\.openURL) private var openURL

    var body: some View {
        let list = store.localPicks.filter { item in
            term.isEmpty
                || [item.title, item.headline, item.year ?? ""].contains {
                    $0.localizedCaseInsensitiveContains(term)
                }
        }
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    SectionHeading(title: "片库", eyebrow: "馆内选片", detail: "\(list.count)")
                    Button {
                        rows.toggle()
                    } label: {
                        Image(systemName: rows ? "square.grid.2x2" : "list.bullet")
                            .frame(width: 44, height: 44).background(Cinema.wash, in: Circle())
                    }
                    .accessibilityLabel(rows ? "切换海报" : "切换列表")
                }
                HStack {
                    Image(systemName: "magnifyingglass").foregroundStyle(Cinema.quiet)
                    TextField("筛选馆内选片", text: $term).submitLabel(.done)
                    if !term.isEmpty {
                        Button {
                            term = ""
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                        }.accessibilityLabel("清空")
                    }
                }
                .padding(13).background(Cinema.wash, in: RoundedRectangle(cornerRadius: 12))
                if let location = URL(string: "ui/#/library", relativeTo: api.baseURL.appendingPathComponent("")) {
                    Link(destination: location) {
                        Label("在网页版浏览完整片库", systemImage: "arrow.up.right")
                            .font(.subheadline)
                    }
                }
                if list.isEmpty {
                    if store.isLoading {
                        CinemaLoading("正在加载片库").frame(maxWidth: .infinity)
                    } else {
                        ContentUnavailableView(
                            store.errorMessage ?? (term.isEmpty ? "暂无馆内选片" : "未找到匹配影片"),
                            systemImage: "books.vertical")
                    }
                } else if rows {
                    LazyVStack(spacing: 0) {
                        ForEach(Array(list.enumerated()), id: \.element.key) { number, item in
                            LineupRow(
                                item: item, number: number + 1, active: false, api: api,
                                baseURL: api.baseURL, action: { select(item) }
                            )
                            .overlay(alignment: .bottom) { Divider() }
                        }
                    }
                } else {
                    LazyVGrid(
                        columns: [GridItem(.adaptive(minimum: 100, maximum: 172), spacing: 12)],
                        alignment: .leading, spacing: 20
                    ) {
                        ForEach(list) { item in
                            Button {
                                select(item)
                            } label: {
                                VStack(alignment: .leading, spacing: 5) {
                                    HomeAuthenticatedRemoteImage(
                                        path: item.imagePath, baseURL: api.baseURL, api: api
                                    )
                                    .aspectRatio(2 / 3, contentMode: .fit).clipShape(
                                        RoundedRectangle(cornerRadius: 9))
                                    Text(item.headline).font(.subheadline.weight(.semibold)).lineLimit(1)
                                    Text(item.year ?? "").font(.caption).foregroundStyle(Cinema.quiet)
                                }
                            }.buttonStyle(.plain)
                        }
                    }
                }
            }
            .foregroundStyle(Cinema.ink).padding(18)
        }
        .scrollDismissesKeyboard(.interactively)
        .task { await store.loadIfNeeded() }
        .refreshable { await store.reload() }
        .sheet(item: $detail) { item in
            HomeMediaDetailView(
                item: item, api: api, detailCache: $cache, imageBaseURL: api.baseURL, selectedDetent: $detent
            )
            .presentationDetents([.medium, .large], selection: $detent)
            .presentationDragIndicator(.visible)
        }
    }

    private func select(_ item: ForYouItem) {
        if let movie = item.mediaDetailItem {
            detent = .medium
            detail = movie
        } else if let link = item.playbackLink {
            openURL(link)
        }
    }
}
