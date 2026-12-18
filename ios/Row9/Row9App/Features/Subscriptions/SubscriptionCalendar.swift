import SwiftUI

struct SubscriptionCalendar: View {
    let store: SubscriptionsStore
    let imageBaseURL: URL?
    let add: () -> Void
    let showAll: () -> Void
    @Binding var selection: Date
    var open: ((SubscriptionItem, SubscriptionSource) -> Void)?
    @State private var expanded = false
    @State private var upcomingLimit = 8
    @State private var today = BroadcastDay.calendar.startOfDay(for: .now)
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.scenePhase) private var scenePhase

    private var empty: Bool { store.tvShows.isEmpty && store.movies.isEmpty }
    var body: some View {
        GeometryReader { space in
            let wide = space.size.width >= 760 && !typeSize.isAccessibilitySize
            let layout = wide ? AnyLayout(HStackLayout(alignment: .top, spacing: 32))
                              : AnyLayout(VStackLayout(spacing: 0))
            ScrollViewReader { proxy in
                ScrollView {
                    layout {
                        calendar(month: expanded || wide, wide: wide)
                            .frame(width: wide ? min(406, space.size.width * 0.43) : nil)
                        agenda
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.top, wide ? 8 : 22)
                    }
                    .frame(maxWidth: 1100)
                    .padding(.horizontal, wide ? 26 : 18)
                    .padding(.bottom, 36)
                    .frame(maxWidth: .infinity)
                    .id("calendar")
                }
                .refreshable { await store.load(refresh: true) }
                .onChange(of: selection) {
                    upcomingLimit = 8
                    withAnimation(reduceMotion ? nil : .easeOut(duration: 0.2)) {
                        proxy.scrollTo("calendar", anchor: .top)
                    }
                }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged)) { _ in updateToday() }
        .onChange(of: scenePhase) { _, phase in if phase == .active { updateToday() } }
        .onAppear { updateToday() }
    }

    private func updateToday() {
        let now = BroadcastDay.calendar.startOfDay(for: .now)
        if selection == today { selection = now }
        today = now
    }

    private func calendar(month: Bool, wide: Bool) -> some View {
        let cal = BroadcastDay.calendar
        let year = String(cal.component(.year, from: selection))
        let monthTitle = "\(year) 年 \(cal.component(.month, from: selection)) 月"
        return VStack(spacing: 8) {
            HStack(spacing: 0) {
                if wide {
                    Text(monthTitle).font(Cinema.heading(21)).accessibilityAddTraits(.isHeader)
                } else {
                    Button {
                        withAnimation(CinemaDisclosure.motion(reduceMotion: reduceMotion)) { expanded.toggle() }
                    } label: {
                        HStack(spacing: 6) {
                            Text(monthTitle).font(Cinema.heading(20))
                            Image(systemName: "chevron.down").font(.caption.weight(.bold))
                                .rotationEffect(.degrees(month ? 180 : 0)).foregroundStyle(Cinema.quiet)
                        }
                        .frame(minHeight: 44)
                    }
                    .buttonStyle(CinemaDisclosure.PressStyle(color: Cinema.ink))
                    .accessibilityLabel(month ? "收起月历" : "展开月历")
                    .accessibilityValue(monthTitle)
                    .accessibilityIdentifier("following.month")
                }
                Spacer(minLength: 2)
                changePeriod(-1, month: month)
                Button("今天") {
                    selection = today
                    expanded = false
                }
                .font(.subheadline.weight(.medium)).foregroundStyle(Cinema.accent)
                .frame(minWidth: 44, minHeight: 44)
                .accessibilityLabel("回到今天")
                changePeriod(1, month: month)
            }
            .lineLimit(1).minimumScaleFactor(0.7)
            .dynamicTypeSize(...DynamicTypeSize.xxxLarge)

            LazyVGrid(columns: Array(repeating: GridItem(.flexible(minimum: 0), spacing: 0), count: 7), spacing: 4) {
                ForEach(["一", "二", "三", "四", "五", "六", "日"], id: \.self) { title in
                    Text(title).font(.caption).foregroundStyle(Cinema.quiet).accessibilityHidden(true)
                }
                ForEach(BroadcastDay.days(around: selection, month: month), id: \.self) { date in
                    day(date, count: store.eventsByDay[date]?.count ?? 0, month: month)
                }
            }
            .dynamicTypeSize(...DynamicTypeSize.xxLarge)
            .padding(.bottom, 8)
            Rectangle().fill(Cinema.line).frame(height: 1).accessibilityHidden(true)
        }
        .buttonStyle(.plain)
    }

    private func changePeriod(_ delta: Int, month: Bool) -> some View {
        Button {
            if let next = BroadcastDay.calendar.date(byAdding: month ? .month : .weekOfYear,
                                                      value: delta, to: selection) {
                selection = next
            }
        } label: {
            Image(systemName: delta < 0 ? "chevron.left" : "chevron.right")
                .font(.subheadline.weight(.medium))
                .frame(width: 44, height: 44).contentShape(Rectangle())
        }
        .accessibilityLabel(month ? (delta < 0 ? "上个月" : "下个月") : (delta < 0 ? "上一周" : "下一周"))
    }

    private func day(_ date: Date, count: Int, month: Bool) -> some View {
        let cal = BroadcastDay.calendar
        let picked = date == selection
        let isToday = date == today
        let outside = month && !cal.isDate(date, equalTo: selection, toGranularity: .month)
        return Button {
            selection = date
            if expanded {
                withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.2)) { expanded = false }
            }
        } label: {
            VStack(spacing: 3) {
                Text("\(cal.component(.day, from: date))")
                    .font(.body.weight(isToday || picked ? .bold : .medium)).monospacedDigit()
                    .foregroundStyle(picked ? Cinema.paper : isToday ? Cinema.accent : Cinema.ink)
                    .frame(maxWidth: 36, minHeight: 36)
                    .background(picked ? Cinema.ink : .clear, in: Circle())
                    .overlay { if isToday && !picked { Circle().stroke(Cinema.accent.opacity(0.65)) } }
                HStack(spacing: 3) {
                    ForEach(0..<min(count, 3), id: \.self) { _ in
                        Circle().fill(Cinema.vermilion).frame(width: 5, height: 5)
                    }
                }
                .frame(height: 5)
            }
            .opacity(outside && !isToday && count == 0 ? 0.45 : 1)
            .frame(maxWidth: .infinity, minHeight: 48).contentShape(Rectangle())
        }
        .accessibilityLabel("\(isToday ? "今天，" : "")\(BroadcastDay.label(date))，周\(weekday(date))")
        .accessibilityValue("\(count) 条日程")
        .accessibilityAddTraits(picked ? .isSelected : [])
    }

    private func weekday(_ date: Date) -> String {
        ["日", "一", "二", "三", "四", "五", "六"][BroadcastDay.calendar.component(.weekday, from: date) - 1]
    }

    @ViewBuilder private var agenda: some View {
        if empty && store.isLoading {
            CinemaLoading("正在加载订阅").frame(maxWidth: .infinity).padding(.vertical, 40)
        } else if empty && store.errorMessage == nil {
            SubscriptionEmpty(title: "暂无订阅", symbol: "bookmark", text: "订阅后，播出和上映日期会显示在这里。", add: add)
        } else if !empty {
            let current = store.eventsByDay[selection] ?? []
            let upcoming = store.events.drop { $0.broadcast.date <= selection || $0.broadcast.date < today }
            VStack(alignment: .leading, spacing: 0) {
                HStack {
                    Text(selection == today ? "今天" : BroadcastDay.label(selection))
                        .font(Cinema.heading(23)).accessibilityAddTraits(.isHeader)
                    Spacer()
                    Text((selection == today ? BroadcastDay.label(selection) + " · " : "") + "周" + weekday(selection))
                        .font(.subheadline).foregroundStyle(Cinema.quiet)
                }
                .padding(.bottom, 6)
                if current.isEmpty && store.isLoadingSchedule {
                    CinemaLoading("正在读取日程").padding(.vertical, 14)
                } else if current.isEmpty {
                    Text(store.scheduleFailures > 0 ? "暂未查到这天的更新" : "这天没有更新")
                        .font(.subheadline).foregroundStyle(Cinema.quiet).padding(.vertical, 14)
                }
                ForEach(current) { event in
                    if let open {
                        Button { open(event.item, event.source) } label: {
                            BroadcastRow(event: event, imageBaseURL: imageBaseURL)
                        }.buttonStyle(.plain)
                    } else {
                        BroadcastRow(event: event, imageBaseURL: imageBaseURL)
                    }
                }
                if store.scheduleFailures > 0 {
                    HStack {
                        Text("\(store.scheduleFailures) 部作品的日程未能刷新").foregroundStyle(Cinema.quiet)
                        Spacer()
                        Button("重试") { Task { await store.load(refresh: true) } }
                            .disabled(store.isLoadingSchedule)
                    }.font(.subheadline).frame(minHeight: 44)
                }
                if !upcoming.isEmpty {
                    Text("接下来").font(Cinema.heading(21)).accessibilityAddTraits(.isHeader)
                        .padding(.top, 22).padding(.bottom, 4)
                    ForEach(upcoming.prefix(upcomingLimit)) { event in
                        Button {
                            expanded = false
                            selection = event.broadcast.date
                        } label: {
                            BroadcastRow(event: event, imageBaseURL: imageBaseURL, showDate: true)
                        }
                        .buttonStyle(.plain)
                        .accessibilityHint("查看当天更新")
                    }
                    if upcoming.count > upcomingLimit {
                        Button("查看更多日程") { upcomingLimit += 8 }
                            .font(.subheadline.weight(.medium)).foregroundStyle(Cinema.accent)
                            .frame(minHeight: 44)
                    }
                }
                if !store.unscheduled.isEmpty {
                    Text("日期待定").font(Cinema.heading(21)).accessibilityAddTraits(.isHeader)
                        .padding(.top, 22).padding(.bottom, 10)
                    Text(store.unscheduled.prefix(3).map(\.name).joined(separator: "、")
                         + (store.unscheduled.count > 3 ? " 等 \(store.unscheduled.count) 部" : ""))
                        .foregroundStyle(Cinema.quiet).font(.subheadline)
                }
                Button(action: showAll) {
                    HStack {
                        Text("查看全部订阅")
                        Image(systemName: "chevron.right").font(.caption)
                    }.font(.subheadline.weight(.medium)).foregroundStyle(Cinema.accent)
                        .frame(minHeight: 44)
                }.padding(.top, 8)
            }
        }
    }
}

private struct BroadcastRow: View {
    let event: ScheduledSubscription
    let imageBaseURL: URL?
    var showDate = false

    var body: some View {
        HStack(spacing: 14) {
            if showDate {
                let cal = BroadcastDay.calendar
                VStack(spacing: 1) {
                    Text("\(cal.component(.month, from: event.broadcast.date)) 月").font(.caption)
                    Text("\(cal.component(.day, from: event.broadcast.date))").font(Cinema.heading(23))
                }
                .frame(minWidth: 42).foregroundStyle(Cinema.accent)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(BroadcastDay.label(event.broadcast.date))
            }
            if event.item.posterPath?.nilIfEmpty != nil {
                HomeRemoteImage(path: event.item.posterPath, baseURL: imageBaseURL)
                    .frame(width: 46, height: 66).clipShape(RoundedRectangle(cornerRadius: 6))
                    .accessibilityHidden(true)
            } else {
                Image(systemName: event.source.isMovie ? "film" : "tv")
                    .foregroundStyle(Cinema.quiet).frame(width: 46, height: 66)
                    .background(Cinema.wash, in: RoundedRectangle(cornerRadius: 6))
                    .accessibilityHidden(true)
            }
            VStack(alignment: .leading, spacing: 5) {
                Text(event.item.name).font(.headline).lineLimit(2)
                Text(event.broadcast.label + (event.item.isPaused ? " · 订阅已暂停" : ""))
                    .font(.subheadline.monospacedDigit()).foregroundStyle(Cinema.quiet)
            }
            .multilineTextAlignment(.leading)
            Spacer(minLength: 0)
            if showDate { Image(systemName: "chevron.right").font(.caption).foregroundStyle(Cinema.quiet) }
        }
        .padding(.vertical, 12)
        .overlay(alignment: .bottom) { Rectangle().fill(Cinema.line).frame(height: 0.5) }
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }
}
