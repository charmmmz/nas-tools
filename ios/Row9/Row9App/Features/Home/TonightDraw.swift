import SwiftUI

struct TonightButton: View {
    let store: ForYouStore
    let api: NastoolAPIClient
    @State private var showingDeck = false

    var body: some View {
        Button("今晚放映", systemImage: "die.face.5") { showingDeck = true }
            .labelStyle(.iconOnly)
            .accessibilityIdentifier("home.tonight")
            .accessibilityHint("选一张票，查看推荐电影")
            .help("今晚放映")
            .disabled(store.isLoading)
            .fullScreenCover(isPresented: $showingDeck) {
                TonightDraw(store: store, api: api)
                    .task {
                        if store.cards.isEmpty { await store.reload() }
                    }
            }
    }
}

struct TonightDraw: View {
    let store: ForYouStore
    let api: NastoolAPIClient

    @Environment(\.dismiss) private var dismiss
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dynamicTypeSize) private var typeSize
    @Namespace private var tickets
    @State private var preferences = ForYouDrawPreferences()
    @State private var hand: [ForYouDeckCard] = []
    @State private var seat: Int?
    @State private var canShuffle = false
    @AccessibilityFocusState private var headingFocused: Bool

    var body: some View {
        NavigationStack {
            GeometryReader { proxy in
                let wide = proxy.size.width >= 750 && proxy.size.width > proxy.size.height && !typeSize.isAccessibilitySize
                ScrollView {
                    Group {
                        if let seat, hand.indices.contains(seat) {
                            let item = hand[seat].item
                            TonightResult(item: item, seat: seat, wide: wide, api: api, tickets: tickets) {
                                deal(avoiding: [item.key])
                            }
                        } else if store.cards.count < 3 {
                            unavailable
                        } else if wide {
                            HStack(alignment: .center, spacing: 48) {
                                VStack(alignment: .leading, spacing: 30) {
                                    heading
                                    options
                                }.frame(width: 262)
                                seats
                            }
                        } else {
                            VStack(alignment: .leading, spacing: 26) {
                                heading
                                seats
                                options
                            }
                        }
                    }
                    .frame(maxWidth: wide ? 854 : 536)
                    .padding(.horizontal, wide ? 40 : 22)
                    .padding(.vertical, 22)
                    .frame(maxWidth: .infinity, minHeight: proxy.size.height, alignment: wide || proxy.size.width > 600 ? .center : .top)
                }
                .scrollBounceBehavior(.basedOnSize)
            }
            .background(Cinema.paper.ignoresSafeArea())
            .foregroundStyle(Cinema.ink)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if #available(iOS 26.0, *) {
                    ToolbarItem(placement: .topBarLeading) { CinemaWordmark(height: 30) }
                        .sharedBackgroundVisibility(.hidden)
                } else {
                    ToolbarItem(placement: .topBarLeading) { CinemaWordmark(height: 30) }
                }
                ToolbarItemGroup(placement: .topBarTrailing) {
                    if seat == nil && canShuffle {
                        Button("换一组", systemImage: "arrow.triangle.2.circlepath") {
                            deal(avoiding: Set(hand.map { $0.item.key }))
                        }
                        .labelStyle(.iconOnly)
                        .help("换一组")
                        .accessibilityIdentifier("tonight.shuffle")
                    }
                    Button("关闭", systemImage: "xmark") { dismiss() }
                        .labelStyle(.iconOnly)
                        .accessibilityIdentifier("tonight.close")
                }
            }
        }
        .onChange(of: store.cards, initial: true) {
            if seat == nil { deal() }
        }
        .onChange(of: preferences) { deal() }
        .onChange(of: seat) { if seat == nil { headingFocused = true } }
    }

    private var heading: some View {
        let today = Date.now
        let chinese = Locale(identifier: "zh_Hans_CN")
        return SectionHeading(
            title: "今晚放映",
            eyebrow: today.formatted(.dateTime.locale(chinese).month().day()),
            detail: today.formatted(.dateTime.locale(chinese).weekday(.wide))
        )
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
        .accessibilityFocused($headingFocused)
    }

    @ViewBuilder private var unavailable: some View {
        if store.isLoading {
            ProgressView("正在加载影片…").tint(Cinema.accent)
        } else {
            ContentUnavailableView {
                Label(store.errorMessage == nil ? "推荐影片不足三部" : "暂时无法加载影片", systemImage: "film")
            } actions: {
                Button("重试") { Task { await store.reload() } }
                    .foregroundStyle(Cinema.accent)
            }
        }
    }

    private var options: some View {
        VStack(spacing: 0) {
            TonightPreference("类型", icon: "film", selection: $preferences.genre,
                              choices: ForYouDrawGenre.allCases, title: \.title)
            TonightPreference("片长", icon: "clock", selection: $preferences.duration,
                              choices: ForYouDrawDuration.allCases, title: \.title)
            TonightPreference("氛围", icon: "theatermasks", selection: $preferences.mood,
                              choices: ForYouDrawMood.allCases, title: \.title)
        }
        .overlay(alignment: .top) { Divider() }
    }

    private var seats: some View {
        VStack(spacing: 8) {
            HStack(spacing: 9) {
                ForEach(0..<3, id: \.self) { index in
                    Button {
                        guard seat == nil, hand.indices.contains(index) else { return }
                        withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.28)) { seat = index }
                    } label: {
                        CinemaTicket(seat: index) {
                            // A single panoramic print across the three ticket backs.
                            Color.clear.aspectRatio(5 / 9, contentMode: .fit)
                                .overlay {
                                    GeometryReader { size in
                                        Image("Row9Horizon").resizable()
                                            .frame(width: size.size.width * 3, height: size.size.height)
                                            .offset(x: -CGFloat(index) * size.size.width)
                                    }
                                }.clipped()
                                .overlay { Rectangle().strokeBorder(Cinema.ink.opacity(0.10), lineWidth: 0.7) }
                        }
                        .contentShape(Rectangle())
                        .phaseAnimator([false, true], trigger: hand.map(\.id)) { ticket, lifted in
                            ticket.offset(y: lifted && !reduceMotion ? -6 : 0)
                        } animation: { lifted in
                            reduceMotion ? nil : .easeInOut(duration: 0.15).delay(lifted ? Double(index) * 0.04 : 0)
                        }
                        .matchedGeometryEffect(id: index, in: tickets, properties: .position)
                    }
                    .buttonStyle(.plain)
                    .disabled(hand.count != 3)
                    .accessibilityIdentifier("tonight.seat.\(index + 1)")
                    .accessibilityLabel("第 9 排，\(index + 1) 座")
                    .accessibilityHint("查看这张票对应的电影")
                }
            }
            .opacity(hand.count == 3 ? 1 : 0.5)
            .sensoryFeedback(.selection, trigger: seat)
            if hand.isEmpty {
                HStack {
                    Text("该类型的影片不足三部").foregroundStyle(Cinema.quiet)
                    Spacer()
                    Button("查看全部类型") { preferences.genre = .any }
                        .foregroundStyle(Cinema.accent)
                        .frame(minHeight: 44)
                }
                .font(.subheadline)
            }
        }
    }

    private func deal(avoiding previous: Set<String> = []) {
        // A fourth match means the toolbar can offer a different group.
        let drawn = ForYouDrawBuilder.draw(from: store.cards, preferences: preferences,
                                           seed: .random(in: 0...Int.max), count: 4, avoiding: previous)
        canShuffle = drawn.count > 3
        // Ranking selects the films, not which seat always gets the highest score.
        withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.23)) {
            hand = drawn.count >= 3 ? drawn.prefix(3).shuffled() : []
            seat = nil
        }
    }
}

private struct TonightPreference<Value: Hashable & Identifiable>: View {
    let name: String
    let icon: String
    @Binding var selection: Value
    let choices: [Value]
    let title: KeyPath<Value, String>

    init(_ name: String, icon: String, selection: Binding<Value>, choices: [Value], title: KeyPath<Value, String>) {
        self.name = name
        self.icon = icon
        _selection = selection
        self.choices = choices
        self.title = title
    }

    var body: some View {
        Menu {
            Picker(name, selection: $selection) {
                ForEach(choices) { option in
                    Text(option[keyPath: title]).tag(option)
                }
            }
        } label: {
            HStack(spacing: 12) {
                Image(systemName: icon).frame(width: 20).foregroundStyle(Cinema.quiet)
                Text(name).foregroundStyle(Cinema.ink)
                Spacer(minLength: 0)
                Text(selection[keyPath: title]).foregroundStyle(Cinema.quiet)
                Image(systemName: "chevron.up.chevron.down").font(.caption).foregroundStyle(Cinema.quiet)
            }
            .font(.body)
            .padding(.vertical, 12).frame(minHeight: 56)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .overlay(alignment: .bottom) { Divider() }
        .accessibilityLabel(name)
        .accessibilityValue(selection[keyPath: title])
    }
}

private struct CinemaTicket<Artwork: View>: View {
    let seat: Int
    @ViewBuilder let artwork: Artwork

    var body: some View {
        VStack(spacing: 0) {
            artwork
            HStack(spacing: 4) {
                Text("ROW 9").font(.system(size: 10, weight: .semibold, design: .monospaced)).tracking(0.5)
                Spacer(minLength: 0)
                Text(String(format: "%02d", seat + 1)).font(.custom("Baskerville-Italic", fixedSize: 29))
            }
            .lineLimit(1).minimumScaleFactor(0.7)
            .padding(.horizontal, 12).padding(.top, 5)
            .frame(height: 55)
            .foregroundStyle(Color(red: 0.15, green: 0.14, blue: 0.12))
            .background(Color(red: 0.94, green: 0.92, blue: 0.86))
            .overlay(alignment: .top) {
                Rectangle().stroke(style: StrokeStyle(lineWidth: 1, dash: [3, 3]))
                    .frame(height: 1).padding(.horizontal, 8).padding(.top, 6)
                    .foregroundStyle(.black.opacity(0.23))
            }
            .overlay(alignment: .top) {
                HStack {
                    Circle().frame(width: 12, height: 12).offset(x: -6)
                    Spacer()
                    Circle().frame(width: 12, height: 12).offset(x: 6)
                }.frame(height: 12).foregroundStyle(Cinema.paper)
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 7))
        .accessibilityHidden(true)
    }
}

private struct TonightResult: View {
    let item: ForYouItem
    let seat: Int
    let wide: Bool
    let api: NastoolAPIClient
    let tickets: Namespace.ID
    let redraw: () -> Void
    @State private var details: MediaDetailItem?
    @State private var cache = HomeMediaDetailCache()
    @State private var detent = PresentationDetent.medium
    @AccessibilityFocusState private var focused: Bool

    var body: some View {
        let layout = wide ? AnyLayout(HStackLayout(spacing: 46)) : AnyLayout(VStackLayout(spacing: 22))
        layout {
            CinemaTicket(seat: seat) {
                HomeAuthenticatedRemoteImage(path: item.imagePath, baseURL: api.baseURL, api: api,
                                             fallbackPath: item.backdropPath)
                    .aspectRatio(2 / 3, contentMode: .fit)
            }
            .frame(maxWidth: wide ? 248 : 164)
            .matchedGeometryEffect(id: seat, in: tickets, properties: .position)
            VStack(alignment: .leading, spacing: 12) {
                Text(item.headline).font(Cinema.heading(28))
                    .accessibilityAddTraits(.isHeader)
                    .accessibilityFocused($focused)
                if let original = item.secondTitle {
                    Text(original).font(.custom("Baskerville-Italic", size: 20, relativeTo: .headline))
                }
                if !item.programFacts.isEmpty {
                    Text(item.programFacts).font(.subheadline).foregroundStyle(Cinema.quiet)
                }
                if let overview = item.overview?.nilIfEmpty {
                    Text(overview).font(.body).lineSpacing(4).lineLimit(5)
                        .fixedSize(horizontal: false, vertical: true)
                }
                if item.progressPercent > 0 {
                    ProgressView(value: min(100, item.progressPercent), total: 100).tint(Cinema.accent)
                }
                if let url = item.playbackLink {
                    Link(destination: url) {
                        HStack {
                            MediaServerBrandLabel(mediaServer: item.mediaServer, title: "打开 \(server)")
                            Image(systemName: "arrow.up.right")
                        }.font(.headline).frame(maxWidth: .infinity, minHeight: 48)
                    }
                    .foregroundStyle(Cinema.paper)
                    .background(Cinema.ink, in: RoundedRectangle(cornerRadius: 10))
                    .padding(.top, 8)
                }
                HStack {
                    Button("再选一张", systemImage: "arrow.counterclockwise", action: redraw)
                    Spacer()
                    if let target = item.mediaDetailItem {
                        Button("影片详情") { details = target }
                    }
                }.font(.subheadline).frame(minHeight: 44)
            }.frame(maxWidth: .infinity, alignment: .leading)
        }
        .buttonStyle(.plain)
        .onAppear { focused = true }
        .sheet(item: $details) { film in
            HomeMediaDetailView(item: film, api: api, detailCache: $cache, imageBaseURL: api.baseURL,
                                selectedDetent: $detent)
                .presentationDetents([.medium, .large], selection: $detent)
                .presentationDragIndicator(.visible)
                .presentationCornerRadius(28)
        }
    }

    private var server: String {
        switch item.mediaServer?.lowercased() {
        case "emby": "Emby"
        case "jellyfin": "Jellyfin"
        case "plex": "Plex"
        default: "媒体服务器"
        }
    }
}
