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

#Preview {
    AppRootView()
        .environment(SessionStore(credentialStore: VolatileCredentialStore()))
}
