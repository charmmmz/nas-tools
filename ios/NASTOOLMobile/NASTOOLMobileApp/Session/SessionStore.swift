import Foundation
import Observation

protocol CredentialStore: AnyObject {
    func load() throws -> StoredCredentials?
    func save(_ credentials: StoredCredentials) throws
    func delete() throws
}

struct StoredCredentials: Codable, Equatable, Sendable {
    let serverURL: URL
    let token: String
    let apiKey: String
    let username: String
}

@MainActor
@Observable
final class SessionStore {
    private let credentialStore: CredentialStore
    private let loginHandler: (URL, String, String) async throws -> LoginResponse

    private(set) var credentials: StoredCredentials?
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
        try? credentialStore.delete()
        self.credentials = nil
        errorMessage = "登录已失效，请重新登录。"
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
        credentials = try credentialStore.load()
    }

    func login(serverURL: URL, username: String, password: String) async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            let response = try await loginHandler(serverURL, username, password)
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
            try credentialStore.save(credentials)
            loginHint = nil
            self.credentials = credentials
            refreshWorkspace()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func logout() throws {
        try credentialStore.delete()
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
