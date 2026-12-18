import Foundation
import Observation

enum InboxSection: String, CaseIterable {
    case recent = "最近", downloads = "下载", issues = "待处理"

    static func available(downloads: Bool) -> [Self] {
        downloads ? allCases : [.recent, .issues]
    }
}

enum InboxEntry: Identifiable {
    enum ID: Hashable {
        case record(Int), transfer(String), file(Int)
    }
    case record(InboxItem), transfer(QueueTransfer), file(ReviewFile)

    var id: ID {
        switch self {
        case .record(let item): .record(item.id)
        case .transfer(let task): .transfer(task.id)
        case .file(let file): .file(file.id)
        }
    }
}

struct QueueTransfer: Decodable, Identifiable {
    struct Details: Decodable {
        let client, identity, episode, backdrop, resolution, failure, trackingID: String?
        let activity, eta: Int?
        let size, down, added: Int64?
        let noprogress, retry, nomenu, issue: Bool?
    }

    let task: DownloadTask
    let info: Details?
    init(from decoder: Decoder) throws {
        task = try DownloadTask(from: decoder)
        info = try Details(from: decoder)
    }
    init(legacy: DownloadTask) {
        task = legacy
        info = nil
    }

    // A re-added torrent may have the same hash but is a different transfer.
    var id: String { info?.identity ?? task.id }
    var trackingID: String { info?.trackingID ?? task.id }
    var title: String { filmLine(task.displayTitle, info?.episode) }
    var failed: Bool { task.state == "Error" }
    var paused: Bool { !task.isDownloading }
    var manageable: Bool { info == nil || (info?.nomenu != true && info?.identity?.filmText != nil) }
    var progress: Double? {
        guard info?.noprogress != true, task.progress.isFinite else { return nil }
        return min(100, max(0, task.progress))
    }
    var action: String? {
        guard manageable, task.state != "Checking" else { return nil }
        if failed { return info?.retry == true ? "retry" : nil }
        return paused ? "resume" : "pause"
    }
    var actionTitle: String {
        if failed { return "重试" }
        return paused ? "继续下载" : "暂停下载"
    }
    var stateText: String {
        if paused { return "已暂停" }
        switch task.state {
        case "Error": return "下载异常"
        case "Checking": return "正在校验"
        case "Queued": return "排队中"
        case "Metadata": return "正在获取元数据"
        default: return "下载中"
        }
    }
    static func bytes(_ n: Int64) -> String {
        ByteCountFormatter.string(fromByteCount: n, countStyle: .file)
    }
    static func speed(_ n: Int64) -> String { bytes(n) + "/s" }
    var amount: String? {
        guard let size = info?.size, size > 0 else { return nil }
        guard let progress else { return Self.bytes(size) }
        let done = progress >= 100 ? size : Int64(Double(size) * (progress / 100))
        return "\(Self.bytes(done)) / \(Self.bytes(size))"
    }
    var remaining: String? {
        guard task.state == "Downloading", let seconds = info?.eta, (1..<8_640_000).contains(seconds) else { return nil }
        if seconds < 60 { return "不足 1 分钟" }
        let mins = (seconds + 59) / 60
        if mins < 60 { return "\(mins) 分钟" }
        return "\(mins / 60) 小时" + (mins % 60 == 0 ? "" : " \(mins % 60) 分")
    }
    var summary: String {
        if paused { return filmLine(stateText, amount) }
        if failed { return info?.failure?.filmText ?? stateText }
        if info == nil { return task.speedText.filmText ?? stateText }
        guard task.state == "Downloading", let speed = info?.down else { return stateText }
        return filmLine(Self.speed(speed), remaining.map { "剩余 " + $0 })
    }
    func matches(_ text: String) -> Bool {
        text.isEmpty || filmLine(title, task.name, task.year, info?.resolution, stateText)
            .localizedCaseInsensitiveContains(text)
    }
    var liveTask: DownloadTask {
        guard let info else { return task }
        let safeTitle = task.title?.filmText.map { filmLine($0, info.episode) }
        return DownloadTask(id: trackingID, name: task.name, title: safeTitle, speedText: summary,
                            state: task.state, progress: progress ?? 0, imagePath: task.imagePath,
                            tmdbID: task.tmdbID, mediaType: task.mediaType, year: task.year,
                            resolutionText: info.resolution)
    }
}

@MainActor @Observable
final class ActivityQueue {
    struct Snapshot: Decodable {
        let items: [QueueTransfer]
    }
    struct Receipt: Decodable { let ticket: String }

    private(set) var entries: [QueueTransfer] = []
    private(set) var loaded = false
    private(set) var fetching = false
    private(set) var busy: Set<String> = []
    private(set) var error: String?
    private(set) var operationErrors: [String: String] = [:]
    private var generation = 0
    var totalSpeed: Int64 {
        entries.reduce(0) { $0 + ($1.task.state == "Downloading" ? max(0, $1.info?.down ?? 0) : 0) }
    }
    var extraIssues: [QueueTransfer] { entries.filter { $0.failed && $0.info?.issue != true } }

    func clear() {
        generation += 1
        entries = []
        loaded = false
        fetching = false
        error = nil
        operationErrors.removeAll()
    }

    func refresh(_ session: CompanionSession) async {
        guard session.can("下载管理") else { clear(); return }
        generation += 1
        let version = generation
        fetching = true
        defer { if version == generation { fetching = false } }
        do {
            let rows: [QueueTransfer]
            if session.activityTools {
                let result: Snapshot = try await session.api.companion("downloads/manager")
                rows = result.items
            } else {
                let response = try await session.api.fetchDownloading()
                guard response.code == 0, response.success != false else {
                    throw NastoolAPIError.serverMessage(response.message ?? response.msg ?? "暂时无法读取队列")
                }
                rows = response.result.map(QueueTransfer.init(legacy:))
            }
            guard !Task.isCancelled, generation == version, session.can("下载管理") else { return }
            var seen = Set<String>()
            entries = rows.filter { seen.insert($0.id).inserted }.sorted {
                ($0.info?.added ?? 0) > ($1.info?.added ?? 0)
            }
            operationErrors = operationErrors.filter { seen.contains($0.key) }
            loaded = true
            error = nil
        } catch {
            guard !Task.isCancelled, generation == version else { return }
            self.error = error.localizedDescription
        }
    }

    private func fields(_ job: QueueTransfer) throws -> [String: any Sendable] {
        guard let client = job.info?.client, let identity = job.info?.identity else {
            throw NastoolAPIError.serverMessage("任务已变化，请刷新队列")
        }
        return ["id": job.task.id, "client": client, "identity": identity]
    }

    func removalTicket(_ job: QueueTransfer, session: CompanionSession) async throws -> String {
        guard session.can("下载管理"), session.activityTools, job.manageable else {
            throw NastoolAPIError.serverMessage("当前无法移除任务")
        }
        var body = try fields(job)
        body["erase"] = false
        let receipt: Receipt = try await session.api.companion("downloads/manager/review-remove", body: body)
        return receipt.ticket
    }

    @discardableResult
    func perform(_ job: QueueTransfer, session: CompanionSession, ticket: String? = nil) async -> Bool {
        guard session.can("下载管理"), let current = entries.first(where: { $0.id == job.id }),
              current.manageable, !busy.contains(job.id) else { return false }
        let operation = ticket == nil ? job.action : "remove"
        guard let operation, ticket != nil || current.action == operation else { return false }
        busy.insert(job.id)
        operationErrors[job.id] = nil
        defer { busy.remove(job.id) }
        do {
            if session.activityTools {
                var body = try fields(job)
                if let ticket { body["ticket"] = ticket; body["erase"] = false }
                let response: CompanionReply = try await session.api.companion("downloads/manager/" + operation, body: body)
                guard response.submitted == true else { throw NastoolAPIError.serverMessage("下载器未确认操作") }
            } else {
                guard job.info == nil, ["pause", "resume"].contains(operation) else { return false }
                let response = try await (operation == "pause"
                    ? session.api.stopDownload(id: job.task.id) : session.api.startDownload(id: job.task.id))
                guard response.isSuccess else {
                    throw NastoolAPIError.serverMessage(response.message ?? response.msg ?? "下载器未确认操作")
                }
            }
            await refresh(session)
            session.changed()
            return true
        } catch {
            if !Task.isCancelled { operationErrors[job.id] = error.localizedDescription }
            return false
        }
    }
}
