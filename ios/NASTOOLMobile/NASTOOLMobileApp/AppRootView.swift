import SwiftUI
import UIKit
import Observation

enum AppTab: String, CaseIterable, Identifiable {
    case home
    case downloads
    case search
    case subscriptions
    case settings

    var id: String { rawValue }

    var title: String {
        switch self {
        case .home:
            "Home"
        case .downloads:
            "Downloads"
        case .search:
            "Query"
        case .subscriptions:
            "Subscriptions"
        case .settings:
            "Settings"
        }
    }

    var tabTitle: String {
        switch self {
        case .home:
            "Home"
        case .downloads:
            "Down"
        case .search:
            "Query"
        case .subscriptions:
            "Subs"
        case .settings:
            "Settings"
        }
    }

    var systemImage: String {
        switch self {
        case .home:
            "square.grid.2x2"
        case .downloads:
            "arrow.down.circle"
        case .search:
            "magnifyingglass"
        case .subscriptions:
            "bookmark"
        case .settings:
            "gearshape"
        }
    }
}

struct AppRootView: View {
    @Environment(SessionStore.self) private var sessionStore
    @State private var selectedTab: AppTab = .home
    @State private var ambientBackdropState = AmbientPosterBackdropState()

    var body: some View {
        Group {
            if sessionStore.isAuthenticated {
                TabView(selection: $selectedTab) {
                    ForEach(AppTab.allCases) { tab in
                        NavigationStack {
                            AmbientTabContentRoot(state: ambientBackdropState) {
                                AppTabContentView(
                                    tab: tab,
                                    onAmbientPosterPathsChange: updateAmbientPosterPaths
                                )
                            }
                            .toolbarBackground(.hidden, for: .navigationBar)
                        }
                        .background(.clear)
                        .tabItem {
                            Label(tab.tabTitle, systemImage: tab.systemImage)
                        }
                        .tag(tab)
                    }
                }
                .background(.clear)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .ignoresSafeArea(.keyboard, edges: .bottom)
                .preferredColorScheme(.dark)
            } else {
                LoginView()
            }
        }
    }

    private func updateAmbientPosterPaths(_ paths: [String]) {
        var seenPaths = Set<String>()
        let deduplicatedPaths = paths.compactMap { path -> String? in
            let normalizedPath = path.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !normalizedPath.isEmpty, seenPaths.insert(normalizedPath).inserted else {
                return nil
            }
            return normalizedPath
        }
        guard !deduplicatedPaths.isEmpty else {
            return
        }
        ambientBackdropState.update(paths: deduplicatedPaths, baseURL: sessionStore.apiClient?.baseURL)
    }
}

private struct AppTabContentView: View {
    @Environment(SessionStore.self) private var sessionStore

    let tab: AppTab
    let onAmbientPosterPathsChange: ([String]) -> Void

    @ViewBuilder
    var body: some View {
        switch tab {
        case .home:
            if let apiClient = sessionStore.apiClient {
                HomeView(
                    api: apiClient,
                    imageBaseURL: apiClient.baseURL,
                    onAmbientPosterPathsChange: onAmbientPosterPathsChange
                )
            } else {
                ContentUnavailableView(tab.title, systemImage: tab.systemImage)
                    .navigationTitle(tab.title)
            }
        case .downloads:
            if let apiClient = sessionStore.apiClient {
                DownloadsView(api: apiClient, imageBaseURL: apiClient.baseURL)
            } else {
                ContentUnavailableView(tab.title, systemImage: tab.systemImage)
                    .navigationTitle(tab.title)
            }
        case .search:
            if let apiClient = sessionStore.apiClient {
                SearchView(api: apiClient, imageBaseURL: apiClient.baseURL)
            } else {
                ContentUnavailableView(tab.title, systemImage: tab.systemImage)
                    .navigationTitle(tab.title)
            }
        case .subscriptions:
            if let apiClient = sessionStore.apiClient {
                SubscriptionsView(api: apiClient)
            } else {
                ContentUnavailableView(tab.title, systemImage: tab.systemImage)
                    .navigationTitle(tab.title)
            }
        case .settings:
            SettingsView()
        }
    }
}

private struct AmbientTabContentRoot<Content: View>: View {
    let state: AmbientPosterBackdropState
    @ViewBuilder let content: Content

    init(state: AmbientPosterBackdropState, @ViewBuilder content: () -> Content) {
        self.state = state
        self.content = content()
    }

    var body: some View {
        ZStack {
            AmbientPosterBackdrop(state: state)

            content
                .background(.clear)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .background(.clear)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

@MainActor
@Observable
private final class AmbientPosterBackdropState {
    var visibleImage: UIImage?
    var visibleImageVersion = 0

    private var visibleURL: URL?
    private var currentSignature = ""
    private var rotationTask: Task<Void, Never>?

    func update(paths: [String], baseURL: URL?) {
        let urls = Self.resolvedURLs(paths: paths, baseURL: baseURL)
        let signature = urls.map(\.absoluteString).joined(separator: "|")
        guard signature != currentSignature else {
            return
        }

        currentSignature = signature
        rotationTask?.cancel()

        guard !urls.isEmpty else {
            return
        }

        rotationTask = Task { [weak self] in
            await self?.rotateBackdrop(urls: urls)
        }
    }

    private func rotateBackdrop(urls: [URL]) async {
        await loadNextImage(from: urls)

        guard urls.count > 1 else {
            return
        }

        while !Task.isCancelled {
            try? await Task.sleep(nanoseconds: 30_000_000_000)
            guard !Task.isCancelled else {
                return
            }
            await loadNextImage(from: urls)
        }
    }

    private func loadNextImage(from urls: [URL]) async {
        guard let url = Self.nextURL(from: urls, avoiding: visibleURL) else {
            return
        }

        do {
            let (data, response) = try await URLSession.shared.data(from: url)
            if let httpResponse = response as? HTTPURLResponse,
               !(200..<300).contains(httpResponse.statusCode) {
                return
            }
            guard let image = UIImage(data: data), !Task.isCancelled else {
                return
            }
            visibleURL = url
            visibleImage = image
            visibleImageVersion += 1
        } catch {
            return
        }
    }

    private static func resolvedURLs(paths: [String], baseURL: URL?) -> [URL] {
        var seenURLs = Set<URL>()
        return paths.compactMap { path -> URL? in
            guard let url = HomeImageURLResolver.resolvedURL(path: path, baseURL: baseURL),
                  seenURLs.insert(url).inserted else {
                return nil
            }
            return url
        }
    }

    private static func nextURL(from urls: [URL], avoiding currentURL: URL?) -> URL? {
        guard !urls.isEmpty else {
            return nil
        }
        guard urls.count > 1 else {
            return urls.first
        }
        let candidates = urls.filter { $0 != currentURL }
        return candidates.randomElement() ?? urls.randomElement()
    }
}

private struct AmbientPosterBackdrop: View {
    let state: AmbientPosterBackdropState

    var body: some View {
        GeometryReader { proxy in
            ZStack {
                fallbackGradient

                if let visibleImage = state.visibleImage {
                    Image(uiImage: visibleImage)
                        .resizable()
                        .scaledToFill()
                        .frame(width: proxy.size.width, height: proxy.size.height)
                        .scaleEffect(1.18)
                        .blur(radius: 34)
                        .saturation(1.18)
                        .opacity(0.82)
                        .clipped()
                        .transition(.opacity)
                }

                LinearGradient(
                    colors: [
                        .black.opacity(0.24),
                        .black.opacity(0.44),
                        .black.opacity(0.68)
                    ],
                    startPoint: .top,
                    endPoint: .bottom
                )
            }
            .frame(width: proxy.size.width, height: proxy.size.height)
            .clipped()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .animation(.easeInOut(duration: 1.8), value: state.visibleImageVersion)
        .ignoresSafeArea()
        .allowsHitTesting(false)
    }

    private var fallbackGradient: some View {
        LinearGradient(
            colors: [
                Color(red: 0.07, green: 0.08, blue: 0.10),
                Color(red: 0.03, green: 0.04, blue: 0.06),
                .black
            ],
            startPoint: .topLeading,
            endPoint: .bottomTrailing
        )
    }

}

struct FilmContactSheetGrid: View {
    var prominence: Double = 1

    var body: some View {
        Canvas { context, size in
            let cellWidth = max(108, min(136, size.width * 0.32))
            let cellHeight = cellWidth * 1.34
            let stripWidth: CGFloat = 8
            let columns = Int(ceil(size.width / cellWidth)) + 1
            let rows = Int(ceil(size.height / cellHeight)) + 1
            let originX = (size.width.truncatingRemainder(dividingBy: cellWidth) / 2) - cellWidth
            let originY = (size.height.truncatingRemainder(dividingBy: cellHeight) / 2) - cellHeight

            let stripColor = Color.black.opacity(0.11 * prominence)
            let edgeColor = Color.white.opacity(0.040 * prominence)
            let perforationColor = Color.white.opacity(0.068 * prominence)

            for column in 0...columns {
                let x = originX + CGFloat(column) * cellWidth
                context.fill(
                    Path(CGRect(
                        x: x - stripWidth / 2,
                        y: 0,
                        width: stripWidth,
                        height: size.height
                    )),
                    with: .color(stripColor)
                )

                var edgePath = Path()
                edgePath.move(to: CGPoint(x: x - stripWidth / 2, y: 0))
                edgePath.addLine(to: CGPoint(x: x - stripWidth / 2, y: size.height))
                edgePath.move(to: CGPoint(x: x + stripWidth / 2, y: 0))
                edgePath.addLine(to: CGPoint(x: x + stripWidth / 2, y: size.height))
                context.stroke(edgePath, with: .color(edgeColor), lineWidth: 0.6)

                for y in stride(from: originY + 12, through: size.height, by: 18) {
                    let hole = CGRect(x: x - 2.1, y: y, width: 4.2, height: 8)
                    context.fill(
                        Path(roundedRect: hole, cornerRadius: 1.5),
                        with: .color(perforationColor)
                    )
                }
            }

            for row in 0...rows {
                let y = originY + CGFloat(row) * cellHeight
                context.fill(
                    Path(CGRect(
                        x: 0,
                        y: y - stripWidth / 2,
                        width: size.width,
                        height: stripWidth
                    )),
                    with: .color(stripColor)
                )

                var edgePath = Path()
                edgePath.move(to: CGPoint(x: 0, y: y - stripWidth / 2))
                edgePath.addLine(to: CGPoint(x: size.width, y: y - stripWidth / 2))
                edgePath.move(to: CGPoint(x: 0, y: y + stripWidth / 2))
                edgePath.addLine(to: CGPoint(x: size.width, y: y + stripWidth / 2))
                context.stroke(edgePath, with: .color(edgeColor), lineWidth: 0.6)

                for x in stride(from: originX + 14, through: size.width, by: 20) {
                    let hole = CGRect(x: x, y: y - 2, width: 8, height: 4)
                    context.fill(
                        Path(roundedRect: hole, cornerRadius: 1.4),
                        with: .color(perforationColor)
                    )
                }
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

struct FilmEdgePerforations: View {
    var opacity: Double = 0.18

    var body: some View {
        GeometryReader { proxy in
            let holeHeight: CGFloat = 11
            let spacing: CGFloat = 10
            let count = max(1, Int(proxy.size.height / (holeHeight + spacing)))

            HStack {
                perforationColumn(count: count, holeHeight: holeHeight, spacing: spacing)
                Spacer()
                perforationColumn(count: count, holeHeight: holeHeight, spacing: spacing)
            }
            .padding(.horizontal, 10)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    private func perforationColumn(
        count: Int,
        holeHeight: CGFloat,
        spacing: CGFloat
    ) -> some View {
        VStack(spacing: spacing) {
            ForEach(0..<count, id: \.self) { _ in
                RoundedRectangle(cornerRadius: 1.8, style: .continuous)
                    .fill(.white.opacity(opacity))
                    .frame(width: 5, height: holeHeight)
            }
        }
    }
}

#Preview {
    AppRootView()
        .environment(SessionStore(credentialStore: VolatileCredentialStore()))
}
