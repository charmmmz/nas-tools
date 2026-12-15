import Foundation
import Observation

protocol CredentialStore: AnyObject {
    func read() throws -> SessionArchive
    func write(_ archive: SessionArchive) throws
    func delete() throws
}

struct StoredCredentials: Codable, Equatable, Sendable {
    let serverURL: URL
    let token: String
    let apiKey: String
    let username: String
}

struct SavedServer: Codable, Equatable, Identifiable, Sendable {
    let url: URL
    let name: String
    let username: String
    var id: URL { url }
    fileprivate var credentials: StoredCredentials?
    var remembered: Bool { credentials != nil }

    init(credentials: StoredCredentials, name: String? = nil, remember: Bool = true) {
        url = credentials.serverURL
        self.name = name ?? url.host ?? url.absoluteString
        username = credentials.username
        self.credentials = remember ? credentials : nil
    }
}

// One Keychain write keeps the active pointer and its server-bound tokens consistent.
struct SessionArchive: Codable, Equatable, Sendable {
    var servers: [SavedServer] = []
    var activeURL: URL?

    var active: StoredCredentials? {
        servers.first { $0.url == activeURL }?.credentials
    }

    static func decode(_ data: Data) throws -> Self {
        let decoder = JSONDecoder()
        if let legacy = try? decoder.decode(StoredCredentials.self, from: data) {
            return Self(servers: [SavedServer(credentials: legacy)], activeURL: legacy.serverURL)
        }
        let archive = try decoder.decode(Self.self, from: data)
        guard archive.servers.allSatisfy({ server in
            guard let credentials = server.credentials else { return true }
            return credentials.serverURL == server.url && credentials.username == server.username
        }) else { throw KeychainStoreError.invalidData }
        return archive
    }
}

@MainActor
@Observable
final class SessionStore {
    private let credentialStore: CredentialStore
    private let loginHandler: (URL, String, String) async throws -> LoginResponse

    private(set) var credentials: StoredCredentials?
    private var archive = SessionArchive()
    var servers: [SavedServer] { archive.servers }
    private var restored = false
    private(set) var loginHint: (serverURL: URL, username: String)?
    private(set) var workspaceID = UUID()

    func refreshWorkspace() {
        workspaceID = UUID()
    }
    private(set) var isLoading = false
    var errorMessage: String?

    var isAuthenticated: Bool {
        credentials != nil
    }

    var apiClient: NastoolAPIClient? {
        guard let credentials else {
            return nil
        }
        let authorization = authorizationTokens(for: credentials)
        return NastoolAPIClient(
            baseURL: credentials.serverURL,
            token: authorization.primary,
            fallbackToken: authorization.fallback,
            onSessionExpired: { [weak self, workspaceID] in
                self?.expireSession(in: workspaceID)
            }
        )
    }

    func expireSession(in workspace: UUID) {
        guard workspace == workspaceID, let credentials else { return }
        loginHint = (credentials.serverURL, credentials.username)
        var next = archive
        next.activeURL = nil
        if let index = next.servers.firstIndex(where: { $0.url == credentials.serverURL }) {
            next.servers[index].credentials = nil
        }
        do {
            try persist(next)
            errorMessage = "登录已失效，请重新登录。"
        } catch {
            archive = next
            errorMessage = "登录已失效，未能更新钥匙串。请解锁设备后重试。"
        }
        self.credentials = nil
        refreshWorkspace()
    }

    init(
        credentialStore: CredentialStore = KeychainStore(),
        loginHandler: @escaping (URL, String, String) async throws -> LoginResponse = { serverURL, username, password in
            try await NastoolAPIClient(baseURL: serverURL).login(username: username, password: password)
        }
    ) {
        self.credentialStore = credentialStore
        self.loginHandler = loginHandler
    }

    func restore() throws {
        guard !restored else { return }
        archive = try credentialStore.read()
        credentials = archive.active
        restored = true
    }

    private func persist(_ next: SessionArchive) throws {
        if next.servers.isEmpty {
            try credentialStore.delete()
        } else {
            try credentialStore.write(next)
        }
        archive = next
        restored = true
    }

    func login(serverURL: URL, username: String, password: String,
               name: String? = nil, remember: Bool = true) async {
        guard !isLoading else { return }
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            try restore()
            let workspace = workspaceID
            let response = try await loginHandler(serverURL, username, password)
            guard workspaceID == workspace, !Task.isCancelled else { return }
            guard response.code == 0, response.success else {
                errorMessage = response.message ?? "Login failed."
                return
            }

            let credentials = StoredCredentials(
                serverURL: serverURL,
                token: response.data.token,
                apiKey: response.data.apiKey,
                username: response.data.user.username
            )
            var next = archive
            next.servers.removeAll { $0.url == serverURL }
            next.servers.insert(SavedServer(credentials: credentials, name: name, remember: remember), at: 0)
            next.activeURL = remember ? serverURL : nil
            try persist(next)
            loginHint = nil
            self.credentials = credentials
            refreshWorkspace()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func reconnect(_ url: URL) throws {
        guard !isLoading, credentials == nil,
              let index = servers.firstIndex(where: { $0.url == url }),
              let saved = servers[index].credentials, saved.serverURL == url else { return }
        var next = archive
        let server = next.servers.remove(at: index)
        next.servers.insert(server, at: 0)
        next.activeURL = url
        try persist(next)
        credentials = saved
        loginHint = nil
        errorMessage = nil
        refreshWorkspace()
    }

    func removeSavedLogin(_ url: URL, forget: Bool) throws {
        guard let index = servers.firstIndex(where: { $0.url == url }), credentials?.serverURL != url else { return }
        var next = archive
        let old = servers[index].credentials
        if forget { next.servers.remove(at: index) }
        else { next.servers[index].credentials = nil }
        try persist(next)
        if loginHint?.serverURL == url { loginHint = nil }
        if let old, !old.token.isEmpty {
            let client = NastoolAPIClient(baseURL: old.serverURL, token: old.token)
            Task { try? await client.revokeSession() }
        }
    }

    func disconnect() throws {
        try endSession(clearToken: false)
    }

    func logout() throws {
        try endSession(clearToken: true)
    }

    private func endSession(clearToken: Bool) throws {
        var next = archive
        next.activeURL = nil
        if clearToken, let index = servers.firstIndex(where: { $0.url == credentials?.serverURL }) {
            next.servers[index].credentials = nil
        }
        try persist(next)
        credentials = nil
        loginHint = nil
        errorMessage = nil
        refreshWorkspace()
    }

    private func authorizationTokens(for credentials: StoredCredentials) -> (primary: String, fallback: String?) {
        let token = credentials.token.trimmingCharacters(in: .whitespacesAndNewlines)
        let apiKey = credentials.apiKey.trimmingCharacters(in: .whitespacesAndNewlines)

        let primary = token.isEmpty ? apiKey : token
        return (primary, usableFallback(apiKey, primary: primary))
    }

    private func usableFallback(_ fallback: String, primary: String) -> String? {
        guard !fallback.isEmpty, fallback != primary else {
            return nil
        }
        return fallback
    }
}
