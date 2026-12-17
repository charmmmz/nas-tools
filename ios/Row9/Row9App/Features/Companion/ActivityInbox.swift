import SwiftUI

extension InboxItem {
    var summary: String {
        switch state {
        case "running":
            if let time = live?.at, Date().timeIntervalSince1970 - time > 60 { return "等待下载器更新" }
            return filmLine(
                progress.map { "\(Int($0))%" },
                live.map { ByteCountFormatter.string(fromByteCount: Int64($0.speed), countStyle: .file) + "/s" })
        case "awaiting": return "订阅已命中，等待开始下载"
        case "missing": return "任务已离开队列，完成状态待核对"
        case "unlinked": return "下载器未返回可核对的编号"
        case "complete": return "等待整理"
        case "sorted": return "等待媒体库确认"
        case "ready": return "媒体库已确认"
        case "conflict": return "目标文件已存在"
        default: return events.first?.detail?.filmText ?? (client ?? "")
        }
    }
}

struct ActivityInbox: View {
    let session: CompanionSession
    let review: ReviewInbox
    @State private var page: InboxPage?
    @State private var items: [InboxItem] = []
    @State private var selected: Int?
    @State private var selectedByCover = false
    @State private var filter = "all"
    @State private var term = ""
    @State private var find = false
    @State private var tools = false
    @State private var undo: String?
    @State private var error: String?
    @State private var loading: CinemaListLoad?
    private var busy: Bool { loading != nil }
    @State private var updating = false
    @State private var requestID = UUID()
    @Environment(\.scenePhase) private var phase

    var body: some View {
        CompanionColumns(items: items, selected: $selected) { current in
            VStack(spacing: 0) {
                CompanionHeader(title: "动态") {
                    Button {
                        Task { await markAll() }
                    } label: {
                        Label(
                            undo == nil ? "全部已读" : "撤销已读",
                            systemImage: undo == nil ? "checkmark.circle" : "arrow.uturn.backward"
                        )
                        .font(.footnote).frame(minHeight: 44)
                    }.disabled(updating || (undo == nil && (page?.unread ?? 0) == 0))
                    Button {
                        find.toggle()
                        term = ""
                    } label: {
                        Image(systemName: "magnifyingglass").frame(width: 44, height: 44)
                    }
                    .accessibilityLabel("搜索动态")
                    if session.can("下载管理") || session.can("媒体整理") {
                        Button {
                            tools = true
                        } label: {
                            Image(systemName: "tray.2").frame(width: 44, height: 44)
                        }
                        .accessibilityLabel("任务与文件")
                    }
                }
                if find { CompanionField(text: $term, placeholder: "片名、年份或集数") }
                FilmFilters(
                    entries: [
                        ("all", "全部"), ("unread", "未读" + count(session.unread)), ("active", "进行中"),
                        ("issues", "待处理" + count(page?.issues ?? 0)),
                    ], selection: $filter)
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 0) {
                        if let error, !busy { Text(error).font(.footnote).foregroundStyle(Cinema.accent).padding() }
                        if items.isEmpty {
                            if loading == .initial {
                                CinemaLoading("正在加载动态").frame(maxWidth: .infinity).padding()
                            } else if !busy || (page != nil && error == nil) {
                                ContentUnavailableView(error == nil ? "暂无相关动态" : "暂时无法读取动态", systemImage: "tray")
                                if error != nil { Button("重试") { Task { await load() } }.padding() }
                            }
                        }
                        let labels = days
                        ForEach(items) { item in
                            let day = labels[item.id]
                            VStack(alignment: .leading, spacing: 0) {
                                if let day {
                                    Text(day).font(.footnote).foregroundStyle(Cinema.quiet)
                                        .padding(.top, 14).padding(.bottom, 5).padding(.leading, 14)
                                }
                                Button {
                                    selectedByCover = false
                                    selected = item.id
                                } label: {
                                    ActivityRow(item: item, api: session.api, selected: current == item.id)
                                }.buttonStyle(.plain).accessibilityIdentifier("activity.\(item.id)")
                            }
                        }
                        if loading == .more {
                            CinemaLoading("正在加载更多").frame(maxWidth: .infinity).padding()
                        } else if page?.more == true {
                            Button("载入更多") { Task { await load(next: true) } }.padding().disabled(busy)
                        }
                    }.padding(.horizontal, 6)
                }
                .scrollDismissesKeyboard(.interactively)
                .refreshable { await load(pulled: true) }
            }
        } detail: { item, wide in
            TaskRecord(
                session: session, initial: item, backTitle: wide ? nil : "动态",
                opened: selected == item.id && !selectedByCover,
                onOpenFilm: {
                    // Pin the automatic preview during refresh without marking it read.
                    if selected != item.id {
                        selectedByCover = true
                        selected = item.id
                    }
                }
            ) { selected = nil }
        }
        .task(id: [filter, term]) {
            selected = nil
            selectedByCover = false
            page = nil
            items = []
            requestID = UUID()
            loading = .initial
            if !term.isEmpty { try? await Task.sleep(for: .milliseconds(300)) }
            if !Task.isCancelled { await load() }
        }
        .onChange(of: session.revision) { Task { await load(keep: true) } }
        .onChange(of: session.changes) { Task { await load(keep: true) } }
        .onChange(of: selected) { old, new in
            if old != nil && new == nil { Task { await load() } }
        }
        .task(id: phase) {
            while phase == .active && !Task.isCancelled {
                do { try await Task.sleep(for: .seconds(12)) } catch { return }
                if !busy && !updating && !tools && selected == nil && (items.count <= 50) { await load() }
            }
        }
        .sheet(isPresented: $tools) {
            DownloadsTools(api: session.api, review: review)
        }
    }

    private var days: [Int: String] {
        let cal = Calendar.current
        var previous: Date?
        var result: [Int: String] = [:]
        for item in items {
            let date = cal.startOfDay(for: item.date)
            if date != previous {
                result[item.id] =
                    cal.isDateInToday(date)
                    ? "今天" : cal.isDateInYesterday(date) ? "昨天" : date.formatted(.dateTime.month().day())
            }
            previous = date
        }
        return result
    }

    private func count(_ number: Int) -> String { number > 0 ? " \(number)" : "" }

    private func markAll() async {
        guard let page, !updating else { return }
        updating = true
        defer { updating = false }
        do {
            undo = try await session.mark(undo == nil ? "all" : "undo", at: page.revision, batch: undo)
            selected = nil
            await load()
        } catch { self.error = error.localizedDescription }
    }

    private func load(next: Bool = false, keep: Bool = false, pulled: Bool = false) async {
        let id = UUID()
        requestID = id
        let key = [filter, term]
        var fields = ["tab": filter, "q": term]
        if next, let last = items.last { fields["before"] = String(last.revision) }
        loading = CinemaListLoad(next: next, refreshing: pulled || page != nil)
        defer { if requestID == id { loading = nil } }
        do {
            let result: InboxPage = try await session.api.companion("activity", query: fields)
            guard !Task.isCancelled, requestID == id, key == [filter, term] else { return }
            var updated = next ? items : []
            var keys = Set(updated.map(\.id))
            updated.append(contentsOf: result.items.filter { keys.insert($0.id).inserted })
            if keep, let selected, !keys.contains(selected), let item = items.first(where: { $0.id == selected })
            {
                updated.insert(item, at: 0)
            }
            items = updated
            page = result
            session.observe(result)
            error = nil
        } catch {
            if !Task.isCancelled && requestID == id { self.error = error.localizedDescription }
        }
    }
}

private struct ActivityRow: View {
    let item: InboxItem
    let api: NastoolAPIClient
    let selected: Bool
    var body: some View {
        HStack(spacing: 10) {
            HomeAuthenticatedRemoteImage(path: item.image, baseURL: api.baseURL, api: api)
                .frame(width: 36, height: 54).clipShape(RoundedRectangle(cornerRadius: 5)).accessibilityHidden(
                    true)
            VStack(alignment: .leading, spacing: 6) {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text(item.title).font(.body.weight(.semibold)).lineLimit(2)
                    Text(item.episode?.filmText ?? item.year ?? "").font(.caption).foregroundStyle(Cinema.quiet)
                }
                if let formats = item.listFormats {
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 9) {
                            status
                            FilmListFormats(formats: formats)
                        }.fixedSize(horizontal: true, vertical: false)
                        VStack(alignment: .leading, spacing: 3) {
                            status
                            FilmListFormats(formats: formats)
                        }
                    }
                } else {
                    status
                }
            }
            Spacer(minLength: 0)
            Text(item.date, format: .dateTime.hour(.twoDigits(amPM: .omitted)).minute())
                .font(.caption.monospacedDigit()).foregroundStyle(Cinema.quiet)
            Image(systemName: "chevron.right").font(.caption2).foregroundStyle(Cinema.quiet)
        }.padding(.vertical, 10).padding(.horizontal, 14)
            .background(selected ? Cinema.accent.opacity(0.09) : .clear, in: RoundedRectangle(cornerRadius: 12))
            .overlay(alignment: .leading) {
                if item.unread { Circle().fill(Cinema.vermilion).frame(width: 6, height: 6).padding(.leading, 2) }
            }
            .contentShape(Rectangle()).accessibilityElement(children: .combine)
            .accessibilityValue(item.unread ? "未读" : "已读")
    }

    private var status: some View {
        HStack(spacing: 5) {
            StageMark(state: item.state, progress: item.progress).accessibilityHidden(true)
            Text(filmLine(InboxItem.label(item.state), item.torrentChoices != nil ? "下载识别" : item.shared == true ? "共享订阅" : nil))
                .font(.caption).foregroundStyle(Cinema.quiet)
        }
    }
}

struct DownloadsTools: View {
    let api: NastoolAPIClient
    let review: ReviewInbox
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            DownloadsView(api: api, imageBaseURL: api.baseURL, inbox: review)
                .navigationTitle("任务与文件").navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
        }.task { await review.load() }
    }
}
