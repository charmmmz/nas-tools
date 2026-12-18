import SwiftUI

struct TransferRow: View {
    let job: QueueTransfer
    let session: CompanionSession
    let queue: ActivityQueue
    let selected: Bool
    let open: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 8) {
                Button(action: open) {
                    HStack(spacing: 13) {
                        ActivityPoster(api: session.api, path: job.task.imagePath, width: 50)
                        VStack(alignment: .leading, spacing: 7) {
                            HStack(alignment: .firstTextBaseline) {
                                Text(job.title).font(.body.weight(.semibold)).lineLimit(2)
                                Spacer(minLength: 2)
                                if let progress = job.progress {
                                    Text("\(Int(progress))%").font(.footnote.monospacedDigit())
                                        .foregroundStyle(Cinema.quiet).fixedSize()
                                }
                            }
                            if let progress = job.progress, !job.failed {
                                ProgressView(value: progress, total: 100)
                                    .tint(job.paused ? Cinema.quiet : .blue).accessibilityHidden(true)
                            }
                            Text(job.summary).font(.caption.monospacedDigit())
                                .foregroundStyle(job.failed ? Cinema.accent : Cinema.quiet)
                                .lineLimit(2)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .contentShape(Rectangle())
                }.accessibilityIdentifier("transfer.\(job.id)")
                if job.action != nil {
                    Button {
                        Task { await queue.perform(job, session: session) }
                    } label: {
                        Group {
                            if queue.busy.contains(job.id) {
                                CinemaLoading("正在提交操作", iconOnly: true)
                            } else {
                                Image(systemName: job.failed ? "arrow.clockwise" : job.paused ? "play.fill" : "pause.fill")
                                    .font(.footnote.weight(.semibold))
                            }
                        }
                        .foregroundStyle(job.paused || job.failed ? Cinema.accent : Cinema.ink)
                        .frame(width: 33, height: 33)
                        .background(job.paused || job.failed ? Cinema.accent.opacity(0.12) : Cinema.wash, in: Circle())
                        .frame(width: 44, height: 44).contentShape(Circle())
                    }
                    .disabled(queue.busy.contains(job.id))
                    .accessibilityLabel(job.actionTitle + "，" + job.title)
                    .accessibilityIdentifier("transfer.toggle.\(job.id)")
                }
            }.buttonStyle(.plain)
            if !selected, let error = queue.operationErrors[job.id] {
                Text(error).font(.footnote).foregroundStyle(Cinema.accent)
            }
        }
        .padding(.leading, 14).padding(.trailing, 9).padding(.vertical, 10)
        .background(selected ? Cinema.wash : .clear, in: RoundedRectangle(cornerRadius: 13))
    }
}

struct TransferDetail: View {
    let session: CompanionSession
    let queue: ActivityQueue
    let id: String
    let wide: Bool
    let close: () -> Void
    @State private var record: InboxItem?
    @State private var film: CompanionFilm?
    @State private var ticket: String?
    @State private var preparing = false
    @State private var tracking = false
    @State private var trackingBusy = false
    @State private var notice: String?
    @State private var live: LiveActivityController?

    private var job: QueueTransfer? { queue.entries.first { $0.id == id } }

    var body: some View {
        ScrollView {
            if let job {
                VStack(alignment: .leading, spacing: 18) {
                    banner(job)
                    status(job)
                    if let error = queue.operationErrors[id] {
                        Text(error).font(.footnote).foregroundStyle(Cinema.accent)
                    }
                    actions(job)
                    if let notice { Text(notice).font(.footnote).foregroundStyle(Cinema.quiet) }
                    facts(job)
                    if let record { ActivityTimeline(item: record) }
                }
                .padding(.horizontal, 18).padding(.top, wide ? 14 : 22).padding(.bottom, 30)
            }
        }
        .background(Cinema.paper).foregroundStyle(Cinema.ink)
        .task(id: job?.info?.activity) {
            guard let task = job else { return }
            let controller = LiveActivityController(mobilePushAPI: session.api)
            live = controller
            tracking = controller.isTracking(taskID: task.trackingID)
            guard task.info?.activity != nil else { return }
            await loadRecord()
        }
        .onChange(of: job?.task.state) { Task { await loadRecord() } }
        .sheet(item: $film) { MovieSheet(session: session, film: $0, originTaskID: record?.id) }
        .alert("移除下载任务？", isPresented: Binding(
            get: { ticket != nil }, set: { if !$0 { ticket = nil } }
        ), presenting: ticket) { receipt in
            Button("移除任务", role: .destructive) {
                guard let job else { return }
                Task {
                    if await queue.perform(job, session: session, ticket: receipt) {
                        if tracking { await live?.end(taskID: job.trackingID) }
                        close()
                    }
                }
            }
            Button("取消", role: .cancel) {}
        } message: { _ in
            Text("仅移除「\(job?.title ?? "")」的下载任务，保留已下载的文件。")
        }
    }

    private func banner(_ job: QueueTransfer) -> some View {
        let movie = record.flatMap(CompanionFilm.init(task:)) ?? job.task.mediaDetailItem.map(CompanionFilm.init(home:))
        let cover = FilmBanner(api: session.api, image: job.task.imagePath ?? record?.image,
                               backdrop: job.info?.backdrop ?? record?.backdrop, original: record?.original_title,
                               title: job.title, subtitle: filmLine(job.task.year, job.info?.resolution ?? job.task.resolutionText),
                               showsDetailLink: movie != nil)
        return Group {
            if let movie {
                Button { film = movie } label: { cover }
                    .buttonStyle(.plain).accessibilityLabel("\(job.title)，查看影片详情")
            } else { cover }
        }.overlay(alignment: .topTrailing) {
            if !wide {
                Button(action: close) {
                    Image(systemName: "xmark").foregroundStyle(.white).frame(width: 34, height: 34)
                        .background(.black.opacity(0.5), in: Circle()).frame(width: 44, height: 44)
                }.buttonStyle(.plain).accessibilityLabel("关闭下载详情").padding(4)
            }
        }
    }

    private func status(_ job: QueueTransfer) -> some View {
        VStack(spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(job.stateText).font(.headline)
                Spacer()
                if let progress = job.progress { Text("\(Int(progress))%").font(Cinema.heading(26)) }
            }
            if let progress = job.progress {
                ProgressView(value: progress, total: 100).tint(job.paused ? Cinema.quiet : .blue)
                    .accessibilityHidden(true)
            }
            if job.failed {
                Text(job.summary).font(.footnote).foregroundStyle(Cinema.accent)
            } else {
                HStack {
                    if let amount = job.amount { Text(amount) }
                    Spacer()
                    if !job.paused, let down = job.info?.down {
                        Text(QueueTransfer.speed(down)).foregroundStyle(.blue)
                    } else if job.info == nil { Text(job.task.speedText) }
                }.font(.footnote.monospacedDigit()).foregroundStyle(Cinema.quiet)
            }
        }
    }

    @ViewBuilder private func actions(_ job: QueueTransfer) -> some View {
        let working = queue.busy.contains(id)
        if job.manageable {
            HStack(spacing: 10) {
                if job.action != nil {
                    Button {
                        Task { await queue.perform(job, session: session) }
                    } label: {
                        Group {
                            if working { CinemaLoading("正在提交操作", iconOnly: true) }
                            else { Label(job.actionTitle, systemImage: job.failed ? "arrow.clockwise" : job.paused ? "play.fill" : "pause.fill") }
                        }.frame(maxWidth: .infinity, minHeight: 44)
                            .foregroundStyle(Cinema.paper).background(Cinema.ink, in: Capsule())
                    }
                }
                if job.info != nil {
                    Button(role: .destructive) {
                        preparing = true
                        notice = nil
                        Task {
                            defer { preparing = false }
                            do { ticket = try await queue.removalTicket(job, session: session) }
                            catch { notice = error.localizedDescription }
                        }
                    } label: {
                        Group {
                            if preparing { CinemaLoading("正在核对任务", iconOnly: true) }
                            else { Label("移除任务", systemImage: "trash").foregroundStyle(.red) }
                        }.frame(maxWidth: .infinity, minHeight: 44).background(Cinema.wash, in: Capsule())
                    }
                }
            }.font(.subheadline.weight(.semibold)).buttonStyle(.plain).disabled(preparing || working)
        }
        if !job.failed && job.progress != nil {
            Button {
                Task { await follow(job) }
            } label: {
                Group {
                    if trackingBusy { CinemaLoading("正在更新锁屏跟踪", iconOnly: true) }
                    else { Label(tracking ? "停止锁屏跟踪" : "在锁屏跟踪", systemImage: tracking ? "checkmark" : "livephoto") }
                }.frame(maxWidth: .infinity, minHeight: 44).background(Cinema.wash, in: Capsule())
            }.font(.subheadline.weight(.medium)).buttonStyle(.plain).disabled(trackingBusy || working || live == nil)
        }
    }

    private func follow(_ job: QueueTransfer) async {
        guard let live, !trackingBusy else { return }
        trackingBusy = true
        notice = nil
        defer { trackingBusy = false }
        if tracking { await live.end(taskID: job.trackingID) }
        else {
            switch await live.startOrUpdate(task: job.liveTask, imageBaseURL: session.api.baseURL) {
            case .activitiesDisabled: notice = "请先在系统设置里允许 Row 9 使用实时活动。"
            case .startFailed: notice = "未能启动实时活动，请稍后重试。"
            case .registrationFailed, .localOnly, .registrationUnavailable: notice = "已在本机启动，服务器暂时无法推送进度。"
            default: break
            }
        }
        tracking = live.isTracking(taskID: job.trackingID)
    }

    private func facts(_ job: QueueTransfer) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            Divider()
            if let eta = job.remaining { LabeledContent("剩余时间", value: eta) }
            if let client = job.info?.client { LabeledContent("下载器", value: client == "Qbittorrent" ? "qBittorrent" : client) }
            if let added = job.info?.added, added > 0 {
                LabeledContent("添加时间", value: Date(timeIntervalSince1970: Double(added)).formatted(
                    .dateTime.month().day().hour(.twoDigits(amPM: .omitted)).minute().locale(Locale(identifier: "zh_CN"))))
            }
            if let name = job.task.name?.filmText, name != job.title {
                Text(name).textSelection(.enabled).font(.footnote).foregroundStyle(Cinema.quiet)
            }
            if record != nil { Divider() }
        }.font(.subheadline)
    }

    private func loadRecord() async {
        guard let activity = job?.info?.activity else { return }
        let page: InboxPage? = try? await session.api.companion("activity", query: ["item": String(activity)])
        guard !Task.isCancelled, let next = page?.items.first, next.id == activity,
              next.revision >= (record?.revision ?? 0) else { return }
        record = next
    }
}
