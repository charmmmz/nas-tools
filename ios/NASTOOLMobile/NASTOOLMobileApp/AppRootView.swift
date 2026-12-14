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
    @AppStorage("nastool.appearance") private var appearance = "system"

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
    @Environment(\.scenePhase) private var scenePhase

    init(api: NastoolAPIClient, username: String) {
        self.api = api
        _recommendations = State(initialValue: ForYouStore(api: api))
        _inbox = State(initialValue: ReviewInbox(api: api, username: username))
    }

    var body: some View {
        VStack(spacing: 0) {
            MagazineMasthead { settings = true }
            TabView(selection: $selected) {
                ForEach(AppTab.allCases) { tab in
                    NavigationStack {
                        page(tab)
                            .background(Cinema.paper)
                            .toolbar(.hidden, for: .navigationBar, .tabBar)
                    }
                    .tag(tab)
                }
            }
            .safeAreaInset(edge: .bottom, spacing: 0) {
                CinemaDock(selected: $selected, pending: inbox.files.count)
                    .frame(maxWidth: .infinity)
                    .background {
                        LinearGradient(colors: [Cinema.paper.opacity(0), Cinema.paper.opacity(0.92), Cinema.paper],
                                       startPoint: .top, endPoint: .bottom)
                            .ignoresSafeArea(edges: .bottom).allowsHitTesting(false)
                    }
            }
        }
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
            if scenePhase == .active { await inbox.load() }
        }
    }

    @ViewBuilder private func page(_ tab: AppTab) -> some View {
        switch tab {
        case .home:
            HomeView(api: api, imageBaseURL: api.baseURL, recommendations: recommendations)
        case .subscriptions:
            SubscriptionsView(api: api, imageBaseURL: api.baseURL)
        case .search:
            SearchView(api: api, imageBaseURL: api.baseURL, isActive: selected == .search) { destination in
                selected = destination
            }
        case .library:
            LibraryShelf(api: api, store: recommendations)
        case .downloads:
            DownloadsView(api: api, imageBaseURL: api.baseURL, inbox: inbox)
        }
    }
}

private struct CinemaDock: View {
    @Binding var selected: AppTab
    let pending: Int
    @Namespace private var indicator
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        HStack(spacing: 2) {
            ForEach(AppTab.allCases) { tab in
                let active = selected == tab
                Button {
                    withAnimation(reduceMotion ? nil : .snappy(duration: 0.28)) {
                        selected = tab
                    }
                } label: {
                    VStack(spacing: 3) {
                        Image(systemName: tab.systemImage)
                            .font(.system(size: tab == .search ? 19 : 16, weight: .medium))
                            .overlay(alignment: .topTrailing) {
                                if tab == .downloads && pending > 0 {
                                    Text(pending > 99 ? "99+" : String(pending))
                                        .font(.system(size: 10, weight: .bold))
                                        .foregroundStyle(.white)
                                        .padding(.horizontal, 4)
                                        .frame(minWidth: 16, minHeight: 16)
                                        .background(Color(red: 0.76, green: 0.23, blue: 0.09), in: Capsule())
                                        .fixedSize()
                                        .offset(x: 14, y: -6)
                                }
                            }
                        if tab != .search && !typeSize.isAccessibilitySize {
                            Text(tab.title).font(.caption2.weight(.medium))
                        }
                    }
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .foregroundStyle(active ? Cinema.paper : tab == .search ? Cinema.accent : Cinema.quiet)
                    .background {
                        if active {
                            Capsule().fill(Cinema.ink).matchedGeometryEffect(id: "selected", in: indicator)
                        } else if tab == .search {
                            Circle().fill(Cinema.accent.opacity(0.11)).padding(2)
                        }
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .keyboardShortcut(tab == .search ? KeyboardShortcut("k", modifiers: .command) : nil)
                .accessibilityLabel(tab.title)
                .accessibilityValue(tab == .downloads && pending > 0 ? "\(pending) 项待确认" : "")
                .accessibilityIdentifier("tab." + tab.rawValue)
                .accessibilityAddTraits(active ? .isSelected : [])
            }
        }
        .padding(5)
        .frame(maxWidth: 358)
        .background(Cinema.surface, in: Capsule())
        .overlay { Capsule().stroke(Cinema.line, lineWidth: 0.7) }
        .shadow(color: .black.opacity(0.12), radius: 14, y: 5)
        .padding(.horizontal, 18)
        .padding(.vertical, 5)
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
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
