import Foundation
import Network
import Observation

enum ServerAddress {
    static func parse(_ text: String) -> URL? {
        let value = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty, !value.contains("\\"), !value.contains("%"),
              !value.contains(where: { $0.isWhitespace || $0.isNewline }) else { return nil }
        let input = value.contains("://") ? value : "https://" + value
        guard var parts = URLComponents(string: input, encodingInvalidCharacters: false),
              let scheme = parts.scheme?.lowercased(), ["http", "https"].contains(scheme),
              let host = parts.host?.lowercased(), !host.isEmpty,
              parts.user == nil, parts.password == nil, parts.query == nil, parts.fragment == nil,
              !parts.path.split(separator: "/").contains(where: { $0 == "." || $0 == ".." }),
              !input.dropFirst(scheme.count + 3).prefix(while: { $0 != "/" }).hasSuffix(":"),
              (1...65535).contains(parts.port ?? 443) else { return nil }
        parts.scheme = scheme
        parts.host = host
        if parts.port == (scheme == "https" ? 443 : 80) { parts.port = nil }
        while parts.path.hasSuffix("/") { parts.path.removeLast() }
        return parts.url
    }

    static func label(_ url: URL) -> String {
        String(url.absoluteString.dropFirst((url.scheme?.count ?? 0) + 3))
    }
}

// Do not follow a server-provided redirect with a login body or a personal token.
final class Row9RedirectPolicy: NSObject, URLSessionTaskDelegate {
    static let shared = Row9RedirectPolicy()

    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
                    completionHandler: @escaping @Sendable (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

struct NearbyServer: Identifiable, Equatable, Sendable {
    let id: String
    let name: String
    let local: URL
    let preferred: URL?

    init?(name: String, txt: [String: String]) {
        guard let id = txt["id"], id.count == 16, id.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }),
              let host = txt["host"], host == "row9-\(id).local",
              let scheme = txt["scheme"], scheme == "http" || scheme == "https",
              let raw = txt["port"], let port = UInt16(raw), port != 0,
              let local = ServerAddress.parse("\(scheme)://\(host):\(port)") else { return nil }
        self.id = id
        self.name = name
        self.local = local
        if let address = txt["url"], address.lowercased().hasPrefix("https://"),
           let url = ServerAddress.parse(address), url != local {
            preferred = url
        } else {
            preferred = nil
        }
    }

    init?(_ result: NWBrowser.Result) {
        guard case let .service(name, _, _, _) = result.endpoint,
              case let .bonjour(record) = result.metadata else { return nil }
        self.init(name: name, txt: record.dictionary)
    }

    // Compare a non-secret instance identifier. Authentication still requires the
    // user's explicit sign-in to the visible address. Discovery is not a trust grant.
    func matchesPreferred(configuration: URLSessionConfiguration = .ephemeral) async -> Bool {
        struct Identity: Decodable { let id: String }
        guard let preferred else { return false }
        configuration.urlCredentialStorage = nil
        configuration.httpCookieStorage = nil
        let session = URLSession(configuration: configuration)
        defer { session.finishTasksAndInvalidate() }
        var request = URLRequest(url: preferred.appending(path: "api/web/discovery"),
                                 cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 4)
        request.httpShouldHandleCookies = false
        do {
            let (data, response) = try await session.data(for: request, delegate: Row9RedirectPolicy.shared)
            guard (response as? HTTPURLResponse)?.statusCode == 200, data.count < 1024 else { return false }
            return try JSONDecoder().decode(Identity.self, from: data).id == id
        } catch {
            return false
        }
    }
}

@MainActor
@Observable
final class ServerDiscovery {
    private(set) var nearby: [NearbyServer] = []
    private(set) var searching = false
    private(set) var problem: String?
    @ObservationIgnored private var generation = UUID()

    func browse() async {
        let current = UUID()
        generation = current
        problem = nil
        nearby = []
        if ProcessInfo.processInfo.environment["NASTOOL_UI_TESTING"] == "1" {
            #if DEBUG
            if ProcessInfo.processInfo.environment["ROW9_TEST_NEARBY"] == "1",
               let demo = NearbyServer(name: "客厅影院", txt: ["host": "row9-0123456789abcdef.local",
                                                          "id": "0123456789abcdef", "scheme": "http", "port": "3000"]) {
                nearby = [demo]
            }
            #endif
            return
        }
        let browser = NWBrowser(for: .bonjourWithTXTRecord(type: "_row9._tcp", domain: "local."), using: .tcp)
        searching = true
        browser.browseResultsChangedHandler = { [weak self] results, _ in
            let servers = results.compactMap(NearbyServer.init).sorted { $0.name.localizedStandardCompare($1.name) == .orderedAscending }
            Task { @MainActor in
                guard let self, self.generation == current else { return }
                var seen = Set<String>()
                self.nearby = servers.filter { seen.insert($0.id).inserted }
                self.searching = false
                self.problem = nil
            }
        }
        browser.stateUpdateHandler = { [weak self] state in
            let message: String?
            switch state {
            case .waiting(.dns(-65570)), .failed(.dns(-65570)):
                message = "请在 iOS 设置中允许 Row 9 访问本地网络，也可以手动输入地址。"
            case .failed, .waiting:
                message = "暂时无法搜索，请检查网络或手动输入地址。"
            case .ready:
                message = nil
            default: return
            }
            Task { @MainActor in
                guard let self, self.generation == current else { return }
                self.problem = message
                if message != nil { self.searching = false }
            }
        }
        browser.start(queue: .main)
        defer {
            browser.cancel()
            if generation == current {
                generation = UUID()
                searching = false
            }
        }
        do {
            try await Task.sleep(for: .seconds(3))
            if generation == current { searching = false }
            try await Task.sleep(for: .seconds(27))
        } catch { return }
    }
}
