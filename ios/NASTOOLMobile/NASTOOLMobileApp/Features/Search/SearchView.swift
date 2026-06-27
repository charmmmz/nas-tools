import SwiftUI

struct SearchView: View {
    @State private var store: SearchStore
    private let imageBaseURL: URL?

    init(api: SearchAPI, imageBaseURL: URL? = nil) {
        _store = State(initialValue: SearchStore(api: api))
        self.imageBaseURL = imageBaseURL
    }

    var body: some View {
        @Bindable var store = store

        List {
            if let errorMessage = store.errorMessage {
                Section {
                    Text(errorMessage)
                        .foregroundStyle(.red)
                }
            }

            if let statusMessage = store.statusMessage {
                Section {
                    Label(statusMessage, systemImage: "checkmark.circle.fill")
                        .foregroundStyle(.green)
                }
            }

            if store.isSearching {
                Section {
                    ProgressView("Searching")
                }
            }

            if store.selectedHistory != nil || store.selectedCandidate != nil {
                Section {
                    Button {
                        store.showHistory()
                    } label: {
                        Label("Query History", systemImage: "clock.arrow.circlepath")
                    }
                }
            }

            if !store.candidates.isEmpty {
                Section("Media Matches") {
                    ForEach(store.candidates) { candidate in
                        Button {
                            Task {
                                await store.searchResources(for: candidate)
                            }
                        } label: {
                            MediaCandidateRow(candidate: candidate, imageBaseURL: imageBaseURL)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }

            if !store.histories.isEmpty && store.candidates.isEmpty && store.results.isEmpty {
                Section("Query History") {
                    ForEach(store.histories) { history in
                        Button {
                            Task {
                                await store.openHistory(history)
                            }
                        } label: {
                            SearchHistoryRow(history: history, imageBaseURL: imageBaseURL)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }

            if !store.results.isEmpty {
                Section(resourceSectionTitle) {
                    ForEach(store.results) { result in
                        SearchResourceResultRow(
                            result: result,
                            imageBaseURL: imageBaseURL,
                            downloadingIDs: store.downloadingIDs,
                            onDownloadResult: {
                                Task {
                                    await store.download(result)
                                }
                            },
                            onDownloadTorrent: { torrent in
                                Task {
                                    await store.download(torrent)
                                }
                            }
                        )
                    }
                }
            }

            if !store.isSearching && store.histories.isEmpty && store.candidates.isEmpty && store.results.isEmpty {
                ContentUnavailableView(emptyTitle, systemImage: emptySystemImage)
            }
        }
        .scrollContentBackground(.hidden)
        .background(.clear)
        .navigationTitle("Query")
        .searchable(text: $store.query, prompt: "Movie or TV title")
        .onSubmit(of: .search) {
            Task {
                await store.submitSearch()
            }
        }
        .task {
            await store.loadHistory()
        }
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    Task {
                        await store.submitSearch()
                    }
                } label: {
                    Image(systemName: "magnifyingglass")
                }
                .accessibilityLabel("Search")
            }
        }
    }

    private var resourceSectionTitle: String {
        if let title = store.selectedHistory?.title {
            return title
        }
        if let title = store.selectedCandidate?.title {
            return "Resources for \(title)"
        }
        return "Resources"
    }

    private var emptyTitle: String {
        if store.selectedCandidate != nil {
            return "No Resources"
        }
        if !store.query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            return "No Media Matches"
        }
        return "No Query History"
    }

    private var emptySystemImage: String {
        store.selectedCandidate == nil && store.selectedHistory == nil ? "clock.arrow.circlepath" : "tray"
    }
}

private struct SearchHistoryRow: View {
    let history: SearchHistoryItem
    let imageBaseURL: URL?

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            PosterThumbnail(path: history.posterPath, baseURL: imageBaseURL, width: 56, height: 84)

            VStack(alignment: .leading, spacing: 6) {
                Text(history.title)
                    .font(.headline)
                    .lineLimit(2)

                Text(historySubtitle)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }

            Spacer(minLength: 8)

            Image(systemName: "chevron.right")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.tertiary)
                .padding(.top, 4)
        }
        .padding(.vertical, 6)
        .accessibilityElement(children: .combine)
    }

    private var historySubtitle: String {
        var parts: [String] = []
        if let searchTime = history.searchTime?.trimmingCharacters(in: .whitespacesAndNewlines),
           !searchTime.isEmpty {
            parts.append(searchTime)
        }
        parts.append("\(history.torrentCount) torrents")
        parts.append("\(history.siteCount) sites")
        return parts.joined(separator: " / ")
    }
}

private struct MediaCandidateRow: View {
    let candidate: MediaCandidate
    let imageBaseURL: URL?

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            PosterThumbnail(path: candidate.posterPath, baseURL: imageBaseURL, width: 64, height: 96)

            VStack(alignment: .leading, spacing: 6) {
                Text(candidate.title)
                    .font(.headline)
                    .lineLimit(2)

                Text(candidateSubtitle)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)

                if let overview = candidate.overview, !overview.isEmpty {
                    Text(overview)
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                        .lineLimit(3)
                }
            }

            Spacer(minLength: 8)

            Image(systemName: "chevron.right")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.tertiary)
                .padding(.top, 4)
        }
        .padding(.vertical, 6)
        .accessibilityElement(children: .combine)
    }

    private var candidateSubtitle: String {
        var parts: [String] = []
        if let year = candidate.year, !year.isEmpty {
            parts.append(year)
        }
        if let mediaType = candidate.mediaType, !mediaType.isEmpty {
            parts.append(mediaType)
        }
        if let vote = candidate.vote, !vote.isEmpty, vote != "0" {
            parts.append("Rating \(vote)")
        }
        return parts.joined(separator: " / ")
    }
}

private struct SearchResourceResultRow: View {
    let result: SearchMediaResult
    let imageBaseURL: URL?
    let downloadingIDs: Set<String>
    let onDownloadResult: () -> Void
    let onDownloadTorrent: (SearchTorrent) -> Void
    @State private var groupExpansionState = SearchTorrentGroupExpansionState()

    var body: some View {
        DisclosureGroup {
            if result.torrents.isEmpty {
                Button(action: onDownloadResult) {
                    Label("Download", systemImage: "arrow.down.circle")
                }
                .disabled(downloadingIDs.contains(result.id))
            } else if result.torrentSections.isEmpty {
                SearchTorrentQualityGroupView(
                    group: SearchTorrentQualityGroup(
                        groupKey: "all",
                        restype: nil,
                        respix: nil,
                        total: result.torrents.count,
                        torrents: result.torrents
                    ),
                    groupID: fallbackGroupID,
                    isExpanded: groupExpansionState.isExpanded(fallbackGroupID),
                    onToggle: {
                        toggleGroup(fallbackGroupID)
                    },
                    downloadingIDs: downloadingIDs,
                    onDownloadTorrent: onDownloadTorrent
                )
            } else {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(result.torrentSections) { section in
                        SearchTorrentSeasonSectionView(
                            section: section,
                            groupExpansionState: groupExpansionState,
                            onToggleGroup: toggleGroup,
                            downloadingIDs: downloadingIDs,
                            onDownloadTorrent: onDownloadTorrent
                        )
                    }
                }
                .padding(.top, 6)
            }
        } label: {
            HStack(alignment: .top, spacing: 12) {
                PosterThumbnail(path: result.posterPath, baseURL: imageBaseURL, width: 68, height: 102)

                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text(result.title)
                            .font(.headline)
                            .lineLimit(2)

                        if result.existsInLibrary {
                            Image(systemName: "checkmark.circle.fill")
                                .foregroundStyle(.green)
                                .accessibilityLabel("Exists in Library")
                        }
                    }

                    Text(resultSubtitle)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)

                    if let overview = result.overview, !overview.isEmpty {
                        Text(overview)
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                            .lineLimit(2)
                    }
                }
            }
            .padding(.vertical, 4)
        }
        .onAppear {
            seedInitialGroupExpansionState()
        }
        .onChange(of: result.torrentSections) { _, _ in
            seedInitialGroupExpansionState(reset: true)
        }
    }

    private var resultSubtitle: String {
        var parts: [String] = []
        if let year = result.year, !year.isEmpty {
            parts.append(year)
        }
        if let mediaType = result.mediaType, !mediaType.isEmpty {
            parts.append(mediaType)
        }
        if !result.torrents.isEmpty {
            parts.append("\(result.torrents.count) torrents")
        }
        return parts.joined(separator: " / ")
    }

    private var fallbackGroupID: String {
        SearchTorrentGroupExpansionState.groupID(seasonKey: "ALL", groupKey: "all")
    }

    private func seedInitialGroupExpansionState(reset: Bool = false) {
        groupExpansionState.seedInitialGroupExpansionState(
            for: result.id,
            reset: reset
        )
    }

    private func toggleGroup(_ groupID: String) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) {
            groupExpansionState.toggle(groupID)
        }
    }
}

struct SearchTorrentGroupExpansionState: Equatable {
    private(set) var expandedGroupIDs: Set<String> = []
    private var seededResultID: String?

    static func groupID(seasonKey: String, groupKey: String) -> String {
        "\(seasonKey)::\(groupKey)"
    }

    func isExpanded(_ groupID: String) -> Bool {
        expandedGroupIDs.contains(groupID)
    }

    mutating func toggle(_ groupID: String) {
        if expandedGroupIDs.contains(groupID) {
            expandedGroupIDs.remove(groupID)
        } else {
            expandedGroupIDs.insert(groupID)
        }
    }

    mutating func seedInitialGroupExpansionState(
        for resultID: String,
        reset: Bool = false
    ) {
        guard reset || seededResultID != resultID else {
            return
        }

        seededResultID = resultID
        expandedGroupIDs = []
    }
}

private struct SearchTorrentSeasonSectionView: View {
    let section: SearchTorrentSeasonSection
    let groupExpansionState: SearchTorrentGroupExpansionState
    let onToggleGroup: (String) -> Void
    let downloadingIDs: Set<String>
    let onDownloadTorrent: (SearchTorrent) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if !section.isMovieSection {
                Text(section.displayTitle)
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .textCase(.uppercase)
                    .padding(.top, 2)
            }

            ForEach(section.groups) { group in
                let groupID = SearchTorrentGroupExpansionState.groupID(
                    seasonKey: section.seasonKey,
                    groupKey: group.groupKey
                )
                SearchTorrentQualityGroupView(
                    group: group,
                    groupID: groupID,
                    isExpanded: groupExpansionState.isExpanded(groupID),
                    onToggle: {
                        onToggleGroup(groupID)
                    },
                    downloadingIDs: downloadingIDs,
                    onDownloadTorrent: onDownloadTorrent
                )
            }
        }
    }
}

private struct SearchTorrentQualityGroupView: View {
    let group: SearchTorrentQualityGroup
    let groupID: String
    let isExpanded: Bool
    let onToggle: () -> Void
    let downloadingIDs: Set<String>
    let onDownloadTorrent: (SearchTorrent) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Button(action: onToggle) {
                HStack(spacing: 6) {
                    Image(systemName: isExpanded ? "chevron.down" : "chevron.right")
                        .font(.caption.weight(.bold))
                        .foregroundStyle(.secondary)
                        .frame(width: 12)

                    Text(group.restypeDisplay)
                        .foregroundStyle(.red)
                        .lineLimit(1)
                    Text("/")
                        .foregroundStyle(.secondary)
                    Text(group.respixDisplay)
                        .foregroundStyle(.orange)
                        .lineLimit(1)
                    Spacer(minLength: 8)
                    Text("\(group.total) torrents")
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.secondary)
                }
                .font(.subheadline.weight(.semibold))
                .padding(.vertical, 4)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("\(group.restypeDisplay) \(group.respixDisplay)")
            .accessibilityValue(isExpanded ? "Expanded" : "Collapsed")

            if isExpanded {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(group.torrents) { torrent in
                        SearchTorrentRow(
                            torrent: torrent,
                            isDownloading: downloadingIDs.contains(torrent.id),
                            onDownload: {
                                onDownloadTorrent(torrent)
                            }
                        )
                    }
                }
            }
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(
            RoundedRectangle(cornerRadius: 10, style: .continuous)
                .fill(Color.secondary.opacity(0.08))
        )
        .transaction { transaction in
            transaction.animation = nil
        }
        .id(groupID)
    }
}

private struct SearchTorrentBadgeInfo {
    let text: String
    let color: Color
}

private struct SearchTorrentBadgeCloud: View {
    let torrent: SearchTorrent

    var body: some View {
        WrappingHStack(horizontalSpacing: 5, verticalSpacing: 5) {
            ForEach(Array(badges.enumerated()), id: \.offset) { _, badge in
                SearchTorrentBadge(text: badge.text, color: badge.color)
            }
        }
    }

    private var badges: [SearchTorrentBadgeInfo] {
        var result: [SearchTorrentBadgeInfo] = []
        append(torrent.site, color: .secondary, to: &result)
        append(torrent.videoEncode, color: .orange, to: &result)
        append(torrent.reseffect, color: .purple, to: &result)
        append(torrent.size, color: .yellow, to: &result)
        append(torrent.releasegroup, color: .cyan, to: &result)
        if let uploadValue = torrent.uploadValue, uploadValue != 1 {
            result.append(SearchTorrentBadgeInfo(text: "\(percentage(uploadValue))%UL", color: .blue))
        }
        if let downloadValue = torrent.downloadValue, downloadValue != 1 {
            let text = downloadValue == 0 ? "FREE" : "\(percentage(downloadValue))%DL"
            result.append(SearchTorrentBadgeInfo(text: text, color: downloadValue == 0 ? .green : .indigo))
        }
        if let seeders = torrent.seeders {
            result.append(SearchTorrentBadgeInfo(text: "\(seeders)↑", color: .green))
        }
        return result
    }

    private func append(_ value: String?, color: Color, to result: inout [SearchTorrentBadgeInfo]) {
        let text = value?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if !text.isEmpty {
            result.append(SearchTorrentBadgeInfo(text: text, color: color))
        }
    }

    private func percentage(_ value: Double) -> Int {
        Int((value * 100).rounded())
    }
}

private struct SearchTorrentBadge: View {
    let text: String
    let color: Color

    var body: some View {
        Text(text)
            .font(.caption2.weight(.semibold))
            .lineLimit(1)
            .padding(.horizontal, 7)
            .padding(.vertical, 4)
            .foregroundStyle(color)
            .background(
                Capsule(style: .continuous)
                    .fill(color.opacity(0.16))
            )
            .overlay(
                Capsule(style: .continuous)
                    .stroke(color.opacity(0.35), lineWidth: 1)
            )
    }
}

private struct WrappingHStack: Layout {
    var horizontalSpacing: CGFloat = 6
    var verticalSpacing: CGFloat = 6

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let rows = makeRows(maxWidth: proposal.width, subviews: subviews)
        let width = rows.map(\.width).max() ?? 0
        let height = rows.reduce(0) { partial, row in
            partial + row.height
        } + CGFloat(max(rows.count - 1, 0)) * verticalSpacing
        return CGSize(width: width, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let rows = makeRows(maxWidth: bounds.width, subviews: subviews)
        var y = bounds.minY
        for row in rows {
            var x = bounds.minX
            for item in row.items {
                subviews[item.index].place(
                    at: CGPoint(x: x, y: y),
                    proposal: ProposedViewSize(item.size)
                )
                x += item.size.width + horizontalSpacing
            }
            y += row.height + verticalSpacing
        }
    }

    private func makeRows(maxWidth proposedWidth: CGFloat?, subviews: Subviews) -> [Row] {
        let maxWidth = max(proposedWidth ?? 320, 1)
        var rows: [Row] = []
        var currentItems: [RowItem] = []
        var currentWidth: CGFloat = 0
        var currentHeight: CGFloat = 0

        for index in subviews.indices {
            let size = subviews[index].sizeThatFits(.unspecified)
            let spacing = currentItems.isEmpty ? 0 : horizontalSpacing
            if !currentItems.isEmpty && currentWidth + spacing + size.width > maxWidth {
                rows.append(Row(items: currentItems, width: currentWidth, height: currentHeight))
                currentItems = []
                currentWidth = 0
                currentHeight = 0
            }

            currentItems.append(RowItem(index: index, size: size))
            currentWidth += (currentItems.count == 1 ? 0 : horizontalSpacing) + size.width
            currentHeight = max(currentHeight, size.height)
        }

        if !currentItems.isEmpty {
            rows.append(Row(items: currentItems, width: currentWidth, height: currentHeight))
        }
        return rows
    }

    private struct Row {
        let items: [RowItem]
        let width: CGFloat
        let height: CGFloat
    }

    private struct RowItem {
        let index: Int
        let size: CGSize
    }
}

private struct SearchTorrentRow: View {
    let torrent: SearchTorrent
    let isDownloading: Bool
    let onDownload: () -> Void

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            VStack(alignment: .leading, spacing: 5) {
                Text(torrent.torrentName)
                    .font(.subheadline.weight(.semibold))
                    .lineLimit(3)

                if let description = torrent.description, !description.isEmpty {
                    Text(description)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                }

                SearchTorrentBadgeCloud(torrent: torrent)
            }

            Spacer(minLength: 8)

            Button(action: onDownload) {
                if isDownloading {
                    ProgressView()
                } else {
                    Image(systemName: "arrow.down.circle")
                }
            }
            .buttonStyle(.borderless)
            .accessibilityLabel("Download Torrent")
        }
        .padding(.vertical, 6)
    }

}

private struct PosterThumbnail: View {
    let path: String?
    let baseURL: URL?
    let width: CGFloat
    let height: CGFloat

    var body: some View {
        Group {
            if let url = resolvedURL {
                AsyncImage(url: url) { phase in
                    switch phase {
                    case .success(let image):
                        image
                            .resizable()
                            .scaledToFill()
                    case .failure:
                        placeholder
                    case .empty:
                        ProgressView()
                    @unknown default:
                        placeholder
                    }
                }
            } else {
                placeholder
            }
        }
        .frame(width: width, height: height)
        .background(Color.secondary.opacity(0.12))
        .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
    }

    private var placeholder: some View {
        Image(systemName: "film")
            .font(.title2)
            .foregroundStyle(.secondary)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var resolvedURL: URL? {
        guard let path, !path.isEmpty else {
            return nil
        }
        if let absoluteURL = URL(string: path), absoluteURL.scheme != nil {
            return absoluteURL
        }
        guard let baseURL else {
            return nil
        }
        if path.hasPrefix("/") {
            guard var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false) else {
                return nil
            }
            components.path = path
            return components.url
        }
        return URL(string: path, relativeTo: baseURL)?.absoluteURL
    }
}

#Preview {
    NavigationStack {
        SearchView(api: PreviewSearchAPI(), imageBaseURL: URL(string: "https://nas.example.com"))
    }
}

private struct PreviewSearchAPI: SearchAPI {
    func fetchMediaCandidates(keyword: String, source: String?) async throws -> NastoolResultResponse<[MediaCandidate]> {
        NastoolResultResponse(
            code: 0,
            success: true,
            message: nil,
            msg: nil,
            total: 1,
            result: [
                MediaCandidate(
                    id: "preview",
                    title: "Example Movie",
                    year: "2024",
                    mediaType: "电影",
                    vote: "7.6",
                    posterPath: "/poster.jpg",
                    tmdbID: "preview",
                    overview: "A TMDB match from NASTOOL.",
                    link: "https://www.themoviedb.org/movie/preview"
                )
            ]
        )
    }

    func searchKeyword(_ keyword: String, quickMode: Bool, tmdbID: String?, mediaType: String?) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func fetchSearchHistory() async throws -> SearchHistoryResponse {
        SearchHistoryResponse(code: 0, total: 1, result: [
            SearchHistoryItem(
                searchID: "preview-search",
                title: "Example Movie (2024)",
                mediaCount: 1,
                torrentCount: 1,
                siteCount: 1,
                latestID: 1,
                posterPath: "/poster.jpg"
            )
        ])
    }

    func fetchSearchResults(searchID: String?) async throws -> SearchResultsResponse {
        let data = Data("""
        {
          "code": 0,
          "total": 1,
          "result": {
            "Example Movie": {
              "key": "preview",
              "title": "Example Movie",
              "year": "2024",
              "type": "电影",
              "poster": "/poster.jpg",
              "overview": "A search result from NASTOOL.",
              "exist": false,
              "torrent_dict": [
                [
                  "MOV",
                  {
                    "webdl_1080p": {
                      "group_total": 1,
                      "group_torrents": {
                        "unique": {
                          "torrent_list": [
                            {
                              "id": "torrent-preview",
                              "site": "PTSite",
                              "torrent_name": "Example.Movie.2024.1080p.WEB-DL",
                              "description": "WEB-DL / 1080p",
                              "size": "8 GB",
                              "respix": "1080p",
                              "restype": "WEB-DL",
                              "seeders": 24,
                              "uploadvalue": 1.0,
                              "downloadvalue": 0.0
                            }
                          ]
                        }
                      }
                    }
                  }
                ]
              ]
            }
          }
        }
        """.utf8)
        return try JSONDecoder().decode(SearchResultsResponse.self, from: data)
    }

    func downloadSearchResult(id: String, searchID: String?, directory: String?, setting: String?) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }
}
