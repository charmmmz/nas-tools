import SwiftUI

struct FilmographySheet: View {
    struct Person: Identifiable {
        let id: Int
        let name: String
    }

    let session: CompanionSession
    let person: Person
    @State private var kind: String
    @Environment(\.dismiss) private var dismiss

    init(session: CompanionSession, person: Person, isTV: Bool) {
        self.session = session
        self.person = person
        _kind = State(initialValue: isTV ? "TV" : "MOV")
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            CompanionHeader(title: person.name) {
                Button { dismiss() } label: {
                    Image(systemName: "xmark").frame(width: 44, height: 44).contentShape(Rectangle())
                }.accessibilityLabel("关闭作品列表")
            }
            CinemaFilter(items: [("MOV", "电影"), ("TV", "剧集")], selection: $kind)
                .padding(.horizontal, 20).padding(.bottom, 8)
            // Each type owns its scroll position and the lifetime of its page requests.
            FilmographyList(session: session, personID: person.id, kind: kind).id(kind)
        }
        .padding(.top, 12)
        .foregroundStyle(Cinema.ink).background(Cinema.paper)
        .presentationDragIndicator(.visible)
        .presentationBackground(Cinema.paper)
    }
}

private struct FilmographyList: View {
    let session: CompanionSession
    let personID: Int
    let kind: String
    @State private var works = FilmographyResults()
    @State private var selected: CompanionFilm?

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 0) {
                ForEach(works.items) { film in
                    Button { selected = film } label: {
                        HStack(spacing: 14) {
                            HomeAuthenticatedRemoteImage(path: film.image, baseURL: session.api.baseURL, api: session.api)
                                .frame(width: 48, height: 72).clipShape(RoundedRectangle(cornerRadius: 6))
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 5) {
                                Text(film.title).font(.headline)
                                let subtitle = filmLine(film.released, film.role)
                                if !subtitle.isEmpty {
                                    Text(subtitle).font(.subheadline).foregroundStyle(Cinema.quiet)
                                }
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            Image(systemName: "chevron.right").font(.caption).foregroundStyle(Cinema.quiet)
                        }
                        .padding(.vertical, 11).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("work." + film.id)
                    .overlay(alignment: .bottom) { Divider() }
                }
                if works.failed {
                    Button { works.retry() } label: {
                        Label("作品加载失败，点击重试", systemImage: "arrow.clockwise").padding()
                    }.tint(Cinema.accent)
                } else if let page = works.nextPage {
                    CinemaLoading(works.items.isEmpty ? "正在加载作品" : "正在加载更多").padding()
                        .task {
                            await works.loadNext(session.api, personID: personID, kind: kind)
                        }
                        .id(page)
                } else if works.items.isEmpty {
                    ContentUnavailableView("暂无相关作品", systemImage: "film")
                }
            }.padding(.horizontal, 20)
        }
        .sheet(item: $selected) { film in MovieSheet(session: session, film: film) }
    }
}

@MainActor @Observable
final class FilmographyResults {
    private(set) var items: [CompanionFilm] = []
    private(set) var nextPage: Int? = 1
    private(set) var failed = false
    private var loading = false

    func retry() { failed = false }

    func loadNext(_ api: NastoolAPIClient, personID: Int, kind: String) async {
        guard let page = nextPage, !loading, !failed else { return }
        loading = true
        defer { loading = false }
        do {
            let result: CompanionPage = try await api.companion(
                "discover/people/\(personID)", query: ["kind": kind, "page": String(page)])
            try Task.checkCancellation()
            var seen = Set(items.map(\.id))
            items += result.items.filter { seen.insert($0.id).inserted }
            nextPage = result.more == true && !result.items.isEmpty && page < 500 ? page + 1 : nil
        } catch {
            if !Task.isCancelled { failed = true }
        }
    }
}
