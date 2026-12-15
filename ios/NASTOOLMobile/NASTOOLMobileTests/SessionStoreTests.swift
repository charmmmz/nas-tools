import XCTest
@testable import NASTOOLMobile

@MainActor
final class SessionStoreTests: XCTestCase {
    func testSessionExpiryRemovesSecretsAndIgnoresLateResponses() async throws {
        let store = TestCredentialStore()
        let url = try XCTUnwrap(URL(string: "https://nas.example.com"))
        try store.save(StoredCredentials(serverURL: url, token: "old", apiKey: "shared", username: "admin"))
        let sessions = SessionStore(credentialStore: store) { _, _, _ in
            try Self.makeLoginResponse(token: "new", apiKey: "")
        }
        try sessions.restore()
        let original = sessions.workspaceID
        sessions.expireSession(in: original)
        XCTAssertNil(sessions.apiClient)
        XCTAssertNil(try store.load())
        XCTAssertEqual(sessions.loginHint?.username, "admin")
        XCTAssertEqual(sessions.loginHint?.serverURL, url)
        XCTAssertEqual(sessions.errorMessage, "登录已失效，请重新登录。")

        await sessions.login(serverURL: url, username: "admin", password: "test")
        sessions.expireSession(in: original)
        XCTAssertEqual(try store.load()?.token, "new")
        XCTAssertNil(sessions.loginHint)
        XCTAssertNil(sessions.errorMessage)
    }

    func testRestoreLoadsSavedCredentials() throws {
        let credentials = StoredCredentials(
            serverURL: try XCTUnwrap(URL(string: "https://nas.example.com")),
            token: "jwt-token",
            apiKey: "api-key",
            username: "admin"
        )
        let credentialStore = TestCredentialStore()
        try credentialStore.save(credentials)
        let sessionStore = SessionStore(credentialStore: credentialStore)

        try sessionStore.restore()

        XCTAssertTrue(sessionStore.isAuthenticated)
        XCTAssertEqual(sessionStore.credentials, credentials)
        XCTAssertEqual(sessionStore.apiClient?.baseURL, credentials.serverURL)
    }

    func testRestoredSessionUsesPersonalTokenBeforeSharedAPIKey() throws {
        let credentials = StoredCredentials(
            serverURL: try XCTUnwrap(URL(string: "https://nas.example.com")),
            token: "jwt-token",
            apiKey: "api-key",
            username: "admin"
        )
        let credentialStore = TestCredentialStore()
        try credentialStore.save(credentials)
        let sessionStore = SessionStore(credentialStore: credentialStore)
        try sessionStore.restore()

        let request = try XCTUnwrap(sessionStore.apiClient).makeFormRequest(path: "/api/v1/mobile/home")

        XCTAssertEqual(request.value(forHTTPHeaderField: "Authorization"), "jwt-token")
    }

    func testAPIClientUsesFreshLoginTokenForAuthorization() async throws {
        let credentialStore = TestCredentialStore()
        let sessionStore = SessionStore(
            credentialStore: credentialStore,
            loginHandler: { _, _, _ in
                try Self.makeLoginResponse(token: "jwt-token", apiKey: "api-key")
            }
        )

        await sessionStore.login(
            serverURL: try XCTUnwrap(URL(string: "https://nas.example.com")),
            username: "admin",
            password: "password"
        )

        let request = try XCTUnwrap(sessionStore.apiClient).makeFormRequest(path: "/api/v1/mobile/home")

        XCTAssertEqual(request.value(forHTTPHeaderField: "Authorization"), "jwt-token")
    }

    private static func makeLoginResponse(token: String, apiKey: String) throws -> LoginResponse {
        let data = """
        {
          "code": 0,
          "success": true,
          "message": null,
          "data": {
            "token": "\(token)",
            "apikey": "\(apiKey)",
            "userinfo": {
              "userid": "1",
              "username": "admin",
              "userpris": []
            }
          }
        }
        """.data(using: .utf8)!
        return try JSONDecoder().decode(LoginResponse.self, from: data)
    }

    func testLogoutClearsStoredCredentials() throws {
        let credentials = StoredCredentials(
            serverURL: try XCTUnwrap(URL(string: "https://nas.example.com")),
            token: "jwt-token",
            apiKey: "api-key",
            username: "admin"
        )
        let credentialStore = TestCredentialStore()
        try credentialStore.save(credentials)
        let sessionStore = SessionStore(credentialStore: credentialStore)
        try sessionStore.restore()

        try sessionStore.logout()

        XCTAssertFalse(sessionStore.isAuthenticated)
        XCTAssertNil(sessionStore.credentials)
        XCTAssertNil(try credentialStore.load())
    }
}

private final class TestCredentialStore: CredentialStore {
    private var credentials: StoredCredentials?

    func load() throws -> StoredCredentials? {
        credentials
    }

    func save(_ credentials: StoredCredentials) throws {
        self.credentials = credentials
    }

    func delete() throws {
        credentials = nil
    }
}
