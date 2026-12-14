import XCTest
@testable import NASTOOLMobile

@MainActor
final class SessionStoreTests: XCTestCase {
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
