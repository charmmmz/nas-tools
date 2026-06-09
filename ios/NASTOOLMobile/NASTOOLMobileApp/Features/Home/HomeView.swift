import SwiftUI
import UIKit

typealias HomeViewAPI = HomeAPI & HomeDetailAPI

struct HomeView: View {
    @State private var store: HomeStore
    @State private var isShowingRegionSheet = false
    @State private var selectedItem: HomePosterItem?

    private let detailAPI: any HomeDetailAPI
    private let imageBaseURL: URL?

    init(api: any HomeViewAPI, imageBaseURL: URL? = nil) {
        _store = State(initialValue: HomeStore(api: api))
        self.detailAPI = api
        self.imageBaseURL = imageBaseURL
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HomeHeader(
                    groupSelection: groupSelection,
                    filterSelection: filterSelection,
                    filters: store.filters,
                    regionTitle: regionTitle,
                    isRegionScoped: store.selectedGroup == .popular,
                    onRegionTap: {
                        isShowingRegionSheet = true
                    }
                )

                if let errorMessage = store.errorMessage {
                    Text(errorMessage)
                        .font(.footnote)
                        .foregroundStyle(.red)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal)
                }

                if store.items.isEmpty {
                    HomeEmptyState(isLoading: store.isLoading)
                        .frame(maxWidth: .infinity)
                        .padding(.top, 56)
                } else {
                    HomePosterWall(
                        items: store.items,
                        imageBaseURL: imageBaseURL,
                        onSelect: { item in
                            selectedItem = item
                        },
                        onLastItemAppear: {
                            Task {
                                await store.loadMore()
                            }
                        }
                    )
                    .padding(.horizontal)

                    if store.isLoading {
                        ProgressView()
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 18)
                    }
                }
            }
            .padding(.top, 12)
            .padding(.bottom, 24)
        }
        .background(Color(.systemGroupedBackground))
        .navigationTitle("Home")
        .toolbar {
            if store.selectedGroup == .popular {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        isShowingRegionSheet = true
                    } label: {
                        Image(systemName: "globe")
                    }
                    .accessibilityLabel("Region")
                }
            }
        }
        .refreshable {
            await store.loadInitial()
        }
        .task {
            await store.loadInitial()
        }
        .sheet(isPresented: $isShowingRegionSheet) {
            HomeRegionSelectionSheet(
                selection: store.regionSelection,
                effectiveRegion: store.effectiveRegion,
                onSelect: selectRegion
            )
        }
        .sheet(item: $selectedItem) { item in
            HomeMediaDetailView(
                item: item,
                api: detailAPI,
                imageBaseURL: imageBaseURL
            )
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationCornerRadius(28)
        }
    }

    private var groupSelection: Binding<HomeFeedGroup> {
        Binding {
            store.selectedGroup
        } set: { group in
            guard group != store.selectedGroup else {
                return
            }
            store.select(group: group)
            Task {
                await store.loadInitial()
            }
        }
    }

    private var filterSelection: Binding<HomeFeedFilter> {
        Binding {
            store.selectedFilter
        } set: { filter in
            guard filter != store.selectedFilter else {
                return
            }
            store.select(filter: filter)
            Task {
                await store.loadInitial()
            }
        }
    }

    private var regionTitle: String {
        switch store.regionSelection {
        case .automatic:
            if let effectiveRegion = store.effectiveRegion {
                return "Auto \(effectiveRegion)"
            }
            return "Auto"
        case .region(let code):
            return HomeRegionSelection.normalizedRegionCode(code) ?? code
        }
    }

    private func selectRegion(_ selection: HomeRegionSelection) {
        store.regionSelection = selection
        if store.selectedGroup == .popular {
            Task {
                await store.loadInitial()
            }
        }
    }
}

private struct HomeHeader: View {
    @Binding var groupSelection: HomeFeedGroup
    @Binding var filterSelection: HomeFeedFilter

    let filters: [HomeFeedFilter]
    let regionTitle: String
    let isRegionScoped: Bool
    let onRegionTap: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Picker("Feed", selection: $groupSelection) {
                ForEach(HomeFeedGroup.allCases) { group in
                    Text(group.title).tag(group)
                }
            }
            .pickerStyle(.segmented)

            if !filters.isEmpty || isRegionScoped {
                HStack(spacing: 10) {
                    if !filters.isEmpty {
                        Picker("Filter", selection: $filterSelection) {
                            ForEach(filters) { filter in
                                Text(filter.title).tag(filter)
                            }
                        }
                        .pickerStyle(.segmented)
                    }

                    if isRegionScoped {
                        Button(action: onRegionTap) {
                            Label(regionTitle, systemImage: "globe")
                        }
                        .buttonStyle(.bordered)
                        .accessibilityLabel("Region \(regionTitle)")
                    }
                }
            }
        }
        .padding(.horizontal)
    }
}

private struct HomePosterWall: View {
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass

    let items: [HomePosterItem]
    let imageBaseURL: URL?
    let onSelect: (HomePosterItem) -> Void
    let onLastItemAppear: () -> Void

    var body: some View {
        let columns = Self.makeColumns(items: items, count: columnCount)

        HStack(alignment: .top, spacing: 12) {
            ForEach(columns.indices, id: \.self) { columnIndex in
                LazyVStack(spacing: 12) {
                    ForEach(columns[columnIndex]) { item in
                        Button {
                            onSelect(item)
                        } label: {
                            HomePosterCard(
                                item: item,
                                imageBaseURL: imageBaseURL
                            )
                        }
                        .buttonStyle(.plain)
                        .onAppear {
                            if item.id == items.last?.id {
                                onLastItemAppear()
                            }
                        }
                    }
                }
                .frame(maxWidth: .infinity)
            }
        }
    }

    private var columnCount: Int {
        horizontalSizeClass == .regular ? 3 : 2
    }

    private static func makeColumns(items: [HomePosterItem], count: Int) -> [[HomePosterItem]] {
        guard count > 1 else {
            return [items]
        }

        var columns = Array(repeating: [HomePosterItem](), count: count)

        for (index, item) in items.enumerated() {
            columns[index % count].append(item)
        }

        return columns
    }
}

enum HomePosterLayout {
    static let posterAspectRatio: CGFloat = 2.0 / 3.0
}

struct HomeDetailRatingBadge: Equatable, Hashable, Identifiable {
    let source: String
    let title: String

    var id: String { "\(source)-\(title)" }
}

enum HomeDetailRating {
    static func badges(for item: HomePosterItem, limit: Int = 6) -> [HomeDetailRatingBadge] {
        let explicitBadges = item.ratings.compactMap { rating -> HomeDetailRatingBadge? in
            let displayText = rating.displayText.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !displayText.isEmpty, displayText != "0" else {
                return nil
            }
            let label = rating.label.trimmingCharacters(in: .whitespacesAndNewlines)
            let title = label.isEmpty ? displayText : "\(label) \(displayText)"
            return HomeDetailRatingBadge(source: rating.source, title: title)
        }
        if !explicitBadges.isEmpty {
            return Array(explicitBadges.prefix(max(0, limit)))
        }

        guard let voteText = item.voteText?.trimmingCharacters(in: .whitespacesAndNewlines),
              !voteText.isEmpty,
              voteText != "0" else {
            return []
        }
        return [HomeDetailRatingBadge(source: "vote", title: voteText)]
    }
}

enum HomeDetailSubtitle {
    static func text(for item: HomePosterItem) -> String {
        var parts: [String] = [item.type == "TV" ? "TV" : "Movie"]
        if let year = item.year, !year.isEmpty {
            parts.append(year)
        }
        return parts.joined(separator: " / ")
    }
}

private struct HomePosterCard: View {
    let item: HomePosterItem
    let imageBaseURL: URL?

    var body: some View {
        ZStack(alignment: .bottomLeading) {
            HomeRemoteImage(
                path: item.posterPath,
                baseURL: imageBaseURL,
                contentMode: .fit
            )
            .aspectRatio(HomePosterLayout.posterAspectRatio, contentMode: .fit)

            LinearGradient(
                colors: [.clear, .black.opacity(0.82)],
                startPoint: .center,
                endPoint: .bottom
            )

            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 6) {
                    if let year = item.year, !year.isEmpty {
                        Text(year)
                    }
                }
                .font(.caption2.weight(.semibold))
                .foregroundStyle(.white.opacity(0.82))

                Text(item.title)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(.white)
                    .lineLimit(2)
                    .multilineTextAlignment(.leading)

                HStack(spacing: 5) {
                    if item.isFavorite {
                        Image(systemName: "checkmark.circle.fill")
                            .foregroundStyle(.green)
                    }
                    Text(item.type == "TV" ? "TV" : "Movie")
                        .font(.caption2.weight(.bold))
                        .foregroundStyle(.white.opacity(0.82))
                }
            }
            .padding(10)
        }
        .background(Color.secondary.opacity(0.12))
        .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        .contentShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        .shadow(color: .black.opacity(0.12), radius: 9, y: 5)
        .accessibilityElement(children: .combine)
    }
}

private struct HomeDetailRatingBadgeView: View {
    let badge: HomeDetailRatingBadge

    var body: some View {
        Text(badge.title)
            .font(.caption.weight(.bold))
            .lineLimit(1)
            .minimumScaleFactor(0.82)
            .foregroundStyle(.white)
            .padding(.horizontal, 10)
            .padding(.vertical, 7)
            .background(.white.opacity(0.12), in: Capsule())
            .overlay(
                Capsule()
                    .stroke(.white.opacity(0.16), lineWidth: 1)
            )
    }
}

enum HomeDetailActionLayout: Equatable {
    case horizontal
    case vertical

    static func preferred(for horizontalSizeClass: UserInterfaceSizeClass?) -> HomeDetailActionLayout {
        horizontalSizeClass == .regular ? .horizontal : .vertical
    }
}

enum HomeDetailLayout {
    static let horizontalInset: CGFloat = 16
    static let compactActionSpacing: CGFloat = 10
    static let backdropAspectRatio: CGFloat = 16.0 / 9.0
    static let posterHeroHeight: CGFloat = 260
    static let minBackdropHeroHeight: CGFloat = 180
    static let maxBackdropHeroHeight: CGFloat = 260

    static func contentWidth(for containerWidth: CGFloat) -> CGFloat {
        max(0, containerWidth - horizontalInset * 2)
    }

    static func compactActionButtonWidth(for contentWidth: CGFloat) -> CGFloat {
        max(0, (contentWidth - compactActionSpacing) / 2)
    }

    static func heroImageContentMode(hasBackdrop: Bool) -> HomeRemoteImageContentMode {
        .fit
    }

    static func heroHeight(for contentWidth: CGFloat, hasBackdrop: Bool) -> CGFloat {
        guard hasBackdrop else {
            return posterHeroHeight
        }
        guard contentWidth > 0 else {
            return 0
        }
        return min(maxBackdropHeroHeight, max(minBackdropHeroHeight, contentWidth / backdropAspectRatio))
    }
}

enum HomeDetailTheme {
    static func seed(for item: HomePosterItem) -> Double {
        let source = [
            item.backdropPath,
            item.posterPath,
            item.tmdbID,
            item.id,
            item.title
        ]
        .compactMap { $0 }
        .joined(separator: "|")

        let hash = source.unicodeScalars.reduce(5381) { partial, scalar in
            ((partial << 5) &+ partial) &+ Int(scalar.value)
        }
        return Double(abs(hash % 360)) / 360
    }

    static func gradientColors(for item: HomePosterItem) -> [Color] {
        let seed = seed(for: item)
        let primary = Color(hue: seed, saturation: 0.58, brightness: 0.24)
        let secondary = Color(hue: seed.rotated(by: 0.08), saturation: 0.46, brightness: 0.18)
        let accent = Color(hue: seed.rotated(by: 0.18), saturation: 0.62, brightness: 0.13)
        return [primary, secondary, accent, .black]
    }

    static func averageColor(from data: Data) -> UIColor? {
        guard let image = UIImage(data: data), let cgImage = image.cgImage else {
            return nil
        }

        var pixel = [UInt8](repeating: 0, count: 4)
        guard let context = CGContext(
            data: &pixel,
            width: 1,
            height: 1,
            bitsPerComponent: 8,
            bytesPerRow: 4,
            space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
        ) else {
            return nil
        }

        context.interpolationQuality = .medium
        context.draw(cgImage, in: CGRect(x: 0, y: 0, width: 1, height: 1))

        return UIColor(
            red: CGFloat(pixel[0]) / 255,
            green: CGFloat(pixel[1]) / 255,
            blue: CGFloat(pixel[2]) / 255,
            alpha: 1
        )
    }

    static func gradientColors(from data: Data) -> [Color]? {
        guard let color = averageColor(from: data) else {
            return nil
        }

        var hue: CGFloat = 0
        var saturation: CGFloat = 0
        var brightness: CGFloat = 0
        var alpha: CGFloat = 0
        guard color.getHue(&hue, saturation: &saturation, brightness: &brightness, alpha: &alpha) else {
            return nil
        }

        let adjustedSaturation = max(0.38, min(0.76, saturation))
        let adjustedBrightness = max(0.12, min(0.30, brightness * 0.42))

        return [
            Color(hue: Double(hue), saturation: Double(adjustedSaturation), brightness: Double(adjustedBrightness + 0.08)),
            Color(hue: Double(hue).rotated(by: 0.08), saturation: Double(adjustedSaturation * 0.82), brightness: Double(adjustedBrightness)),
            Color(hue: Double(hue).rotated(by: 0.16), saturation: Double(adjustedSaturation), brightness: Double(max(0.10, adjustedBrightness - 0.04))),
            .black
        ]
    }
}

private struct HomeMediaDetailView: View {
    let item: HomePosterItem
    let api: any HomeDetailAPI
    let imageBaseURL: URL?

    @State private var isSearching = false
    @State private var isSubscribing = false
    @State private var alertTitle = ""
    @State private var alertMessage = ""
    @State private var isShowingAlert = false
    @State private var sampledThemeColors: [Color]?

    var body: some View {
        GeometryReader { proxy in
            let containerWidth = proxy.size.width

            ZStack(alignment: .top) {
                themedBackground
                    .ignoresSafeArea()

                ScrollView {
                    detailContent(containerWidth: containerWidth)
                        .frame(width: containerWidth, alignment: .leading)
                }
                .scrollIndicators(.hidden)
            }
        }
        .alert(alertTitle, isPresented: $isShowingAlert) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(alertMessage)
        }
        .task(id: item.id) {
            await loadThemeColors()
        }
    }

    private func detailContent(containerWidth: CGFloat) -> some View {
        let contentWidth = HomeDetailLayout.contentWidth(for: containerWidth)
        let hasBackdrop = !(item.backdropPath?.isEmpty ?? true)

        return VStack(alignment: .leading, spacing: 18) {
            ZStack(alignment: .bottomLeading) {
                HomeRemoteImage(
                    path: hasBackdrop ? item.backdropPath : item.posterPath,
                    baseURL: imageBaseURL,
                    contentMode: HomeDetailLayout.heroImageContentMode(hasBackdrop: hasBackdrop)
                )
                    .frame(maxWidth: .infinity)
                    .frame(height: HomeDetailLayout.heroHeight(for: contentWidth, hasBackdrop: hasBackdrop))
                    .clipped()

                LinearGradient(
                    colors: [.black.opacity(0.05), .black.opacity(0.86)],
                    startPoint: .top,
                    endPoint: .bottom
                )

                VStack(alignment: .leading, spacing: 8) {
                    Text(item.title)
                        .font(.largeTitle.weight(.bold))
                        .foregroundStyle(.white)
                        .lineLimit(3)
                        .minimumScaleFactor(0.72)
                        .frame(maxWidth: .infinity, alignment: .leading)

                    Text(detailSubtitle)
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.white.opacity(0.82))
                        .lineLimit(2)
                }
                .padding()
            }
            .frame(maxWidth: .infinity)
            .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
            .padding(.horizontal, HomeDetailLayout.horizontalInset)

            ratingBadges(contentWidth: contentWidth)

            actionButtons(contentWidth: contentWidth)

            if let overview = item.overview, !overview.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Overview")
                        .font(.headline)
                    Text(overview)
                        .font(.body)
                        .foregroundStyle(.white.opacity(0.72))
                        .fixedSize(horizontal: false, vertical: true)
                }
                .foregroundStyle(.white)
                .frame(width: contentWidth, alignment: .leading)
                .padding(.horizontal, HomeDetailLayout.horizontalInset)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.top, 16)
        .padding(.bottom, 24)
    }

    private func actionButtons(contentWidth: CGFloat) -> some View {
        let buttonWidth = HomeDetailLayout.compactActionButtonWidth(for: contentWidth)

        return HStack(spacing: HomeDetailLayout.compactActionSpacing) {
            searchButton
                .frame(width: buttonWidth)
            subscriptionButton
                .frame(width: buttonWidth)
        }
        .frame(width: contentWidth)
        .controlSize(.regular)
        .padding(.horizontal, HomeDetailLayout.horizontalInset)
    }

    @ViewBuilder
    private func ratingBadges(contentWidth: CGFloat) -> some View {
        let badges = HomeDetailRating.badges(for: item)
        if !badges.isEmpty {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(badges) { badge in
                        HomeDetailRatingBadgeView(badge: badge)
                    }
                }
                .frame(minWidth: contentWidth, alignment: .leading)
                .padding(.horizontal, HomeDetailLayout.horizontalInset)
            }
            .accessibilityLabel("Ratings")
        }
    }

    private var themedBackground: some View {
        LinearGradient(
            colors: sampledThemeColors ?? HomeDetailTheme.gradientColors(for: item),
            startPoint: .topLeading,
            endPoint: .bottomTrailing
        )
        .overlay(.black.opacity(0.28))
    }

    private func loadThemeColors() async {
        guard let url = HomeImageURLResolver.resolvedURL(
            path: item.backdropPath ?? item.posterPath,
            baseURL: imageBaseURL
        ) else {
            return
        }

        do {
            let (data, _) = try await URLSession.shared.data(from: url)
            guard let colors = HomeDetailTheme.gradientColors(from: data) else {
                return
            }
            await MainActor.run {
                sampledThemeColors = colors
            }
        } catch {
            return
        }
    }

    @ViewBuilder
    private var searchButtonLabel: some View {
        if isSearching {
            ProgressView()
                .frame(maxWidth: .infinity)
        } else {
            Label("搜索", systemImage: "magnifyingglass")
                .lineLimit(1)
                .minimumScaleFactor(0.82)
                .frame(maxWidth: .infinity)
        }
    }

    @ViewBuilder
    private var subscriptionButtonLabel: some View {
        if isSubscribing {
            ProgressView()
                .frame(maxWidth: .infinity)
        } else {
            Label(subscriptionButtonTitle, systemImage: "bookmark")
                .lineLimit(1)
                .minimumScaleFactor(0.82)
                .frame(maxWidth: .infinity)
        }
    }

    private var searchButton: some View {
        Button {
            Task {
                await searchResources()
            }
        } label: {
            searchButtonLabel
        }
        .buttonStyle(.borderedProminent)
        .frame(maxWidth: .infinity)
        .disabled(isSearching)
    }

    private var subscriptionButton: some View {
        Button {
            Task {
                await addSubscription()
            }
        } label: {
            subscriptionButtonLabel
        }
        .buttonStyle(.bordered)
        .frame(maxWidth: .infinity)
        .disabled(isSubscribing || item.rssID != nil)
    }

    private var detailSubtitle: String {
        HomeDetailSubtitle.text(for: item)
    }

    private var subscriptionButtonTitle: String {
        item.rssID == nil ? "订阅" : "已订阅"
    }

    private func searchResources() async {
        isSearching = true
        defer { isSearching = false }

        do {
            let response = try await api.searchKeyword(
                item.title,
                quickMode: false,
                tmdbID: item.tmdbID,
                mediaType: item.type
            )
            showCommandResult(response, successMessage: "Search started.")
        } catch {
            showAlert(title: "Search Failed", message: error.localizedDescription)
        }
    }

    private func addSubscription() async {
        guard let mediaType = AddSubscriptionRequest.MediaType(homeType: item.type) else {
            showAlert(title: "Subscription Failed", message: "Unsupported media type.")
            return
        }

        isSubscribing = true
        defer { isSubscribing = false }

        do {
            let response = try await api.addSubscription(
                AddSubscriptionRequest(
                    name: item.title,
                    mediaType: mediaType,
                    year: item.year,
                    keyword: nil,
                    season: mediaType == .tv ? 1 : nil,
                    mediaID: item.tmdbID
                )
            )
            showCommandResult(response, successMessage: "Subscription added.")
        } catch {
            showAlert(title: "Subscription Failed", message: error.localizedDescription)
        }
    }

    private func showCommandResult(_ response: NastoolCommandResponse, successMessage: String) {
        if response.isSuccess {
            showAlert(title: "Done", message: successMessage)
        } else {
            showAlert(
                title: "Request Failed",
                message: response.message ?? response.msg ?? response.retmsg ?? "The server did not accept the request."
            )
        }
    }

    private func showAlert(title: String, message: String) {
        alertTitle = title
        alertMessage = message
        isShowingAlert = true
    }
}

private struct HomeRegionSelectionSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""

    let selection: HomeRegionSelection
    let effectiveRegion: String?
    let onSelect: (HomeRegionSelection) -> Void

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Button {
                        onSelect(.automatic)
                        dismiss()
                    } label: {
                        HomeRegionRow(
                            title: "Automatic",
                            subtitle: effectiveRegion.map { "System \($0)" },
                            isSelected: selection == .automatic
                        )
                    }
                    .buttonStyle(.plain)
                }

                Section("Regions") {
                    ForEach(filteredRegions) { region in
                        Button {
                            onSelect(.region(region.code))
                            dismiss()
                        } label: {
                            HomeRegionRow(
                                title: region.name,
                                subtitle: region.code,
                                isSelected: selection.storedRegionCode == region.code
                            )
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            .searchable(text: $query, prompt: "Region")
            .navigationTitle("Region")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Close") {
                        dismiss()
                    }
                }
            }
        }
    }

    private var filteredRegions: [HomeRegionOption] {
        let trimmedQuery = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedQuery.isEmpty else {
            return HomeRegionOption.all
        }

        return HomeRegionOption.all.filter { region in
            region.code.localizedCaseInsensitiveContains(trimmedQuery)
                || region.name.localizedCaseInsensitiveContains(trimmedQuery)
        }
    }
}

private struct HomeRegionRow: View {
    let title: String
    let subtitle: String?
    let isSelected: Bool

    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .leading, spacing: 3) {
                Text(title)
                    .foregroundStyle(.primary)
                if let subtitle {
                    Text(subtitle)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }

            Spacer()

            if isSelected {
                Image(systemName: "checkmark")
                    .font(.headline)
                    .foregroundStyle(.tint)
            }
        }
        .contentShape(Rectangle())
    }
}

private struct HomeEmptyState: View {
    let isLoading: Bool

    var body: some View {
        if isLoading {
            ProgressView("Loading")
        } else {
            ContentUnavailableView("No Posters", systemImage: "film.stack")
        }
    }
}

enum HomeImageURLResolver {
    static func resolvedURL(path: String?, baseURL: URL?) -> URL? {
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

enum HomeRemoteImageContentMode: Equatable {
    case fill
    case fit
}

private struct HomeRemoteImage: View {
    let path: String?
    let baseURL: URL?
    let contentMode: HomeRemoteImageContentMode

    init(
        path: String?,
        baseURL: URL?,
        contentMode: HomeRemoteImageContentMode = .fill
    ) {
        self.path = path
        self.baseURL = baseURL
        self.contentMode = contentMode
    }

    var body: some View {
        Group {
            if let url = resolvedURL {
                AsyncImage(url: url) { phase in
                    switch phase {
                    case .success(let image):
                        renderedImage(image)
                    case .failure:
                        placeholder
                    case .empty:
                        ProgressView()
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                    @unknown default:
                        placeholder
                    }
                }
            } else {
                placeholder
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.secondary.opacity(0.14))
    }

    @ViewBuilder
    private func renderedImage(_ image: Image) -> some View {
        switch contentMode {
        case .fill:
            image
                .resizable()
                .scaledToFill()
        case .fit:
            image
                .resizable()
                .scaledToFit()
        }
    }

    private var placeholder: some View {
        Image(systemName: "film")
            .font(.largeTitle)
            .foregroundStyle(.secondary)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private var resolvedURL: URL? {
        HomeImageURLResolver.resolvedURL(path: path, baseURL: baseURL)
    }
}

private struct HomeRegionOption: Identifiable, Hashable {
    let code: String
    let name: String

    var id: String { code }

    static let all: [HomeRegionOption] = Locale.Region.isoRegions
        .map(\.identifier)
        .filter { code in
            code.count == 2 && code.allSatisfy(\.isLetter)
        }
        .map { code in
            HomeRegionOption(
                code: code,
                name: Locale.autoupdatingCurrent.localizedString(forRegionCode: code) ?? code
            )
        }
        .sorted { lhs, rhs in
            lhs.name.localizedStandardCompare(rhs.name) == .orderedAscending
        }
}

private extension AddSubscriptionRequest.MediaType {
    init?(homeType: String) {
        switch homeType.uppercased() {
        case "MOV", "MOVIE":
            self = .movie
        case "TV", "SHOW":
            self = .tv
        default:
            return nil
        }
    }
}

private extension Double {
    func rotated(by offset: Double) -> Double {
        let value = self + offset
        return value - floor(value)
    }
}

#Preview {
    NavigationStack {
        HomeView(api: PreviewHomeAPI(), imageBaseURL: URL(string: "https://nas.example.com"))
    }
}

private struct PreviewHomeAPI: HomeViewAPI {
    func fetchHomeFeed(
        group: HomeFeedGroup,
        filter: HomeFeedFilter,
        region: String?,
        language: String?,
        page: Int
    ) async throws -> HomeFeedResponse {
        HomeFeedResponse(
            code: 0,
            success: true,
            message: nil,
            data: HomeFeedPayload(
                group: group,
                filter: filter,
                region: region,
                page: page,
                hasMore: false,
                items: [
                    HomePosterItem(
                        id: "movie-1",
                        title: "The Electric State",
                        type: "MOV",
                        mediaType: "Movie",
                        year: "2025",
                        voteText: "7.2",
                        posterPath: nil,
                        overview: "A drifter searches for a missing sibling across a strange machine-haunted landscape."
                    ),
                    HomePosterItem(
                        id: "tv-1",
                        title: "The Last of Us",
                        type: "TV",
                        mediaType: "TV",
                        year: "2025",
                        voteText: "8.6",
                        posterPath: nil,
                        overview: "Survivors cross a changed world."
                    )
                ]
            )
        )
    }

    func searchKeyword(
        _ keyword: String,
        quickMode: Bool,
        tmdbID: String?,
        mediaType: String?
    ) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }

    func addSubscription(_ request: AddSubscriptionRequest) async throws -> NastoolCommandResponse {
        NastoolCommandResponse(code: 0, retcode: nil, success: true, message: nil, msg: nil, retmsg: nil)
    }
}
