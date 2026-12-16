import SwiftUI

enum AppTab: String, CaseIterable, Identifiable {
    case home, subscriptions, search, library, downloads
    var id: String { rawValue }

    var title: String {
        switch self {
        case .home: "发现"
        case .subscriptions: "追更"
        case .search: "搜索"
        case .library: "片库"
        case .downloads: "动态"
        }
    }

    var systemImage: String {
        switch self {
        case .home: "safari"
        case .subscriptions: "calendar"
        case .search: "magnifyingglass"
        case .library: "books.vertical"
        case .downloads: "tray"
        }
    }
}

struct AppRootView: View {
    @Environment(SessionStore.self) private var sessionStore
    @Environment(\.scenePhase) private var scenePhase
    @State private var viewingVersion: String?
    @AppStorage("row9.appearance") private var appearance = "system"

    var body: some View {
        Group {
            if let api = sessionStore.apiClient, let user = sessionStore.credentials?.username {
                CinemaWorkspace(api: api, username: user)
                    .id(sessionStore.workspaceID)
                    .task(id: scenePhase) {
                        guard scenePhase == .active else { return }
                        let previous = sessionStore.workspaceID
                        let result: ViewingStatus? = try? await api.postForm(path: "/api/v1/mobile/viewing")
                        guard !Task.isCancelled, previous == sessionStore.workspaceID else { return }
                        let version = result?.data.version
                        if let old = viewingVersion, old != version {
                            sessionStore.refreshWorkspace()
                        }
                        viewingVersion = version
                    }
            } else {
                LoginView()
            }
        }
        .preferredColorScheme(appearance == "system" ? nil : appearance == "dark" ? .dark : .light)
        .tint(Cinema.accent)
    }

    private struct ViewingStatus: Decodable {
        struct Profile: Decodable { let version: String }
        let data: Profile
    }
}

private struct CinemaWorkspace: View {
    let api: NastoolAPIClient
    @State private var selected: AppTab = .home
    @State private var settings = false
    @State private var recommendations: ForYouStore
    @State private var inbox: ReviewInbox
    @State private var companion: CompanionSession
    @Environment(\.scenePhase) private var scenePhase

    init(api: NastoolAPIClient, username: String) {
        self.api = api
        _recommendations = State(initialValue: ForYouStore(api: api))
        _inbox = State(initialValue: ReviewInbox(api: api, username: username))
        _companion = State(initialValue: CompanionSession(api: api))
    }

    var body: some View {
        tabs
            .environment(companion)
            .focusedSceneValue(\.workspaceTab, $selected)
            .background(Cinema.paper.ignoresSafeArea())
            .sheet(isPresented: $settings) {
                NavigationStack {
                    SettingsView()
                        .background(Cinema.paper)
                        .navigationBarTitleDisplayMode(.inline)
                        .toolbar {
                            ToolbarItem(placement: .confirmationAction) {
                                Button("完成") { settings = false }
                            }
                        }
                }
            }
            .task(id: scenePhase) {
                guard scenePhase == .active else { return }
                await companion.connect()
                if companion.legacy { await inbox.load() }
                while companion.hasInbox && !Task.isCancelled {
                    await companion.syncBadge()
                    do { try await Task.sleep(for: .seconds(45)) } catch { return }
                }
            }
    }

    @ViewBuilder private var tabs: some View {
        if #available(iOS 18.0, *) {
            TabView(selection: $selected) {
                ForEach(AppTab.allCases) { tab in
                    Tab(tab.title, systemImage: tab.systemImage, value: tab) {
                        tabRoot(tab)
                    }
                    .badge(tab == .downloads ? companion.unread : 0)
                    .accessibilityIdentifier("tab." + tab.rawValue)
                }
            }
        } else {
            TabView(selection: $selected) {
                ForEach(AppTab.allCases) { tab in
                    tabRoot(tab)
                        .tabItem {
                            Label(tab.title, systemImage: tab.systemImage)
                                .accessibilityIdentifier("tab." + tab.rawValue)
                        }
                        .badge(tab == .downloads ? companion.unread : 0)
                        .tag(tab)
                }
            }
        }
    }

    private func tabRoot(_ tab: AppTab) -> some View {
        NavigationStack {
            page(tab)
                .background(Cinema.paper)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    if #available(iOS 26.0, *) {
                        ToolbarItem(placement: .topBarLeading) { CinemaWordmark() }
                            .sharedBackgroundVisibility(.hidden)
                    } else {
                        ToolbarItem(placement: .topBarLeading) { CinemaWordmark() }
                    }
                    ToolbarItemGroup(placement: .topBarTrailing) {
                        if tab == .home {
                            TonightButton(store: recommendations, api: api)
                        }
                        Button { settings = true } label: {
                            Label("设置", systemImage: "slider.horizontal.3")
                        }
                    }
                }
        }
    }

    @ViewBuilder private func page(_ tab: AppTab) -> some View {
        if tab != .home && tab != .subscriptions && !companion.legacy && companion.permissions == nil {
            if let message = companion.connectionError {
                ContentUnavailableView {
                    Label("无法连接服务", systemImage: "exclamationmark.icloud")
                } description: {
                    Text(message)
                } actions: {
                    Button("重新连接") { Task { await companion.connect(); await companion.syncBadge() } }
                }
            } else {
                ProgressView()
            }
        } else {
            workspacePage(tab)
        }
    }

    @ViewBuilder private func workspacePage(_ tab: AppTab) -> some View {
        switch tab {
        case .home:
            HomeView(api: api, imageBaseURL: api.baseURL, recommendations: recommendations)
        case .subscriptions:
            SubscriptionsView(api: api, imageBaseURL: api.baseURL)
        case .search:
            if companion.permissions == nil {
                SearchView(api: api, imageBaseURL: api.baseURL, isActive: selected == .search) { selected = $0 }
            } else if companion.can("资源搜索") || (companion.unifiedSearch && companion.can("我的媒体库")) {
                FilmBrowser(session: companion, library: false) { selected = $0 }
            } else {
                ContentUnavailableView("没有搜索权限", systemImage: "lock")
            }
        case .library:
            if companion.permissions == nil {
                LibraryShelf(api: api, store: recommendations)
            } else if companion.can("我的媒体库") {
                FilmBrowser(session: companion, library: true) { selected = $0 }
            } else {
                ContentUnavailableView("没有片库权限", systemImage: "lock")
            }
        case .downloads:
            if companion.permissions == nil {
                DownloadsView(api: api, imageBaseURL: api.baseURL, inbox: inbox)
            } else if companion.hasInbox {
                ActivityInbox(session: companion, review: inbox)
            } else {
                ContentUnavailableView("没有动态权限", systemImage: "lock")
            }
        }
    }
}

extension FocusedValues {
    @Entry var workspaceTab: Binding<AppTab>?
}

struct WorkspaceCommands: Commands {
    @FocusedBinding(\.workspaceTab) private var selected

    var body: some Commands {
        CommandGroup(after: .textEditing) {
            Button("搜索影片") { selected = .search }
                .keyboardShortcut(KeyboardShortcut("k", modifiers: .command))
                .disabled(selected == nil)
        }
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
