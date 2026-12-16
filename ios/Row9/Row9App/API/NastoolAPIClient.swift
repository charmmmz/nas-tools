import Foundation
import OSLog

private let mobileDownloadDebugLogger = Logger(
    subsystem: Bundle.main.bundleIdentifier ?? "com.charm.row9",
    category: "MobileDownloadDebug"
)

final class NastoolAPIClient: @unchecked Sendable {
    let baseURL: URL

    private let session: URLSession
    private let token: String?
    private let fallbackToken: String?
    private let decoder: JSONDecoder
    private let onSessionExpired: @MainActor @Sendable () -> Void

    init(
        baseURL: URL,
        session: URLSession = .shared,
        token: String? = nil,
        fallbackToken: String? = nil,
        decoder: JSONDecoder = JSONDecoder(),
        onSessionExpired: @escaping @MainActor @Sendable () -> Void = {}
    ) {
        self.baseURL = baseURL
        self.session = session
        self.token = token
        self.fallbackToken = fallbackToken
        self.decoder = decoder
        self.onSessionExpired = onSessionExpired
    }

    func withToken(_ token: String) -> NastoolAPIClient {
        NastoolAPIClient(baseURL: baseURL, session: session, token: token, fallbackToken: fallbackToken, decoder: decoder)
    }

    // This surface is always personal. Never retry a failed session with the server API key.
    func companion<Value: Decodable>(
        _ path: String, query: [String: String] = [:], body: [String: any Sendable]? = nil
    ) async throws -> Value {
        try await personal(path: "/api/v1/mobile/companion/" + path, query: query, body: body)
    }

    func searchFilms(
        _ term: String, library: Bool, page: Int, filters: [String: String] = [:]
    ) async throws -> CompanionPage {
        var query = ["q": term, "scope": library ? "library" : "online", "source": "tmdb", "page": String(page)]
        if library {
            for key in ["lossless_surround", "resolution", "effect", "subtitles"] { query[key] = filters[key] }
        }
        return try await personal(path: "/api/v1/search/films", query: query, body: nil)
    }

    private func personal<Value: Decodable>(
        path: String, query: [String: String], body: [String: any Sendable]?
    ) async throws -> Value {
        let endpoint = try endpointURL(path: path)
        guard var parts = URLComponents(url: endpoint, resolvingAgainstBaseURL: false) else {
            throw NastoolAPIError.invalidBaseURL
        }
        if !query.isEmpty {
            parts.queryItems = query.map { URLQueryItem(name: $0.key, value: $0.value) }
        }
        guard let url = parts.url else { throw NastoolAPIError.invalidBaseURL }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData)
        request.setValue(token, forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.httpShouldHandleCookies = false
        if let body {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        return try await perform(request: request, acceptSuccessfulCommandBodyOnHTTPError: false)
    }

    func makeFormRequest(path: String, fields: [String: String?] = [:], includeAuth: Bool = true) throws -> URLRequest {
        try makeFormRequest(path: path, fields: fields, includeAuth: includeAuth, authorization: token)
    }

    private func makeFormRequest(
        path: String,
        fields: [String: String?],
        includeAuth: Bool,
        authorization: String?
    ) throws -> URLRequest {
        var request = URLRequest(
            url: try endpointURL(path: path),
            cachePolicy: .reloadIgnoringLocalCacheData
        )
        request.httpMethod = "POST"
        request.httpShouldHandleCookies = false
        request.setValue("application/x-www-form-urlencoded; charset=utf-8", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue("no-cache", forHTTPHeaderField: "Cache-Control")
        if includeAuth, let authorization, !authorization.isEmpty {
            request.setValue(authorization, forHTTPHeaderField: "Authorization")
        }
        request.httpBody = formEncoded(fields: fields)
        return request
    }

    func makeWebSocketRequest(path: String, includeAuth: Bool = true) throws -> URLRequest {
        let httpURL = try endpointURL(path: path)
        guard var components = URLComponents(url: httpURL, resolvingAgainstBaseURL: false) else {
            throw NastoolAPIError.invalidBaseURL
        }

        switch components.scheme?.lowercased() {
        case "https":
            components.scheme = "wss"
        case "http":
            components.scheme = "ws"
        default:
            throw NastoolAPIError.invalidBaseURL
        }

        guard let url = components.url else {
            throw NastoolAPIError.invalidBaseURL
        }

        var request = URLRequest(url: url)
        if includeAuth, let token, !token.isEmpty {
            request.setValue(token, forHTTPHeaderField: "Authorization")
        }
        return request
    }

    func postForm<Response: Decodable>(
        path: String,
        fields: [String: String?] = [:],
        includeAuth: Bool = true,
        acceptSuccessfulCommandBodyOnHTTPError: Bool = false
    ) async throws -> Response {
        let request = try makeFormRequest(path: path, fields: fields, includeAuth: includeAuth, authorization: token)
        do {
            return try await perform(
                request: request,
                acceptSuccessfulCommandBodyOnHTTPError: acceptSuccessfulCommandBodyOnHTTPError
            )
        } catch let error as NastoolAPIError {
            // Do not retry a personal operation as the server-wide API key.
            let personal = path.hasPrefix("/api/v1/mobile/for-you")
                || path.hasPrefix("/api/v1/mobile/home/featured")
                || path.hasPrefix("/api/v1/mobile/playback/")
                || path.hasPrefix("/api/v1/mobile/device/") || path == "/api/v1/mobile/settings"
                || path.hasPrefix("/api/v1/search/")
                || path == "/api/v1/subscribe/movie/date" || path == "/api/v1/subscribe/tv/date"
                || path == "/api/v1/download/search" || path == "/api/v1/mobile/viewing"
            guard includeAuth, !personal, case .authorizationFailure = error, let fallbackAuthorization else {
                throw error
            }
            let fallbackRequest = try makeFormRequest(
                path: path,
                fields: fields,
                includeAuth: includeAuth,
                authorization: fallbackAuthorization
            )
            return try await perform(
                request: fallbackRequest,
                acceptSuccessfulCommandBodyOnHTTPError: acceptSuccessfulCommandBodyOnHTTPError
            )
        }
    }

    private func perform<Response: Decodable>(
        request: URLRequest,
        acceptSuccessfulCommandBodyOnHTTPError: Bool = false
    ) async throws -> Response {
        let (data, response) = try await session.data(for: request, delegate: Row9RedirectPolicy.shared)
        guard let httpResponse = response as? HTTPURLResponse else {
            throw NastoolAPIError.invalidResponse
        }
        logDownloadSearchResponseIfNeeded(
            request: request,
            statusCode: httpResponse.statusCode,
            data: data
        )
        let personal = request.url?.path.contains("/mobile/companion/") == true
        guard (200..<300).contains(httpResponse.statusCode) else {
            if personal, httpResponse.statusCode == 401 {
                await onSessionExpired()
                throw NastoolAPIError.authorizationFailure("登录已失效，请重新登录。")
            }
            // A failed response after dispatch is inconclusive. Check the reference before any retry.
            if httpResponse.statusCode >= 500,
               request.url?.path.hasSuffix("/downloads/confirm/submit") == true {
                throw NastoolAPIError.httpStatus(httpResponse.statusCode)
            }
            if personal,
               let problem = try? JSONDecoder().decode([String: String].self, from: data),
               let message = problem["msg"] {
                throw NastoolAPIError.serverMessage(message)
            }
            if acceptSuccessfulCommandBodyOnHTTPError {
                do {
                    let command = try decoder.decode(NastoolCommandResponse.self, from: data)
                    debugLogDownloadCommandDecode(command, statusCode: httpResponse.statusCode)
                    if command.isSuccess, let response = command as? Response {
                        return response
                    }
                } catch {
                    debugLogDownloadCommandDecodeFailure(error, statusCode: httpResponse.statusCode)
                }
            }
            throw NastoolAPIError.httpStatus(httpResponse.statusCode)
        }
        if let status = try? decoder.decode(NastoolEnvelopeStatus.self, from: data),
           status.isFailure {
            if status.isAuthorizationFailure {
                // Older servers return HTTP 200 and a 403 envelope for an unknown session.
                if personal && (status.code == 401 || status.error == "invalid_session" ||
                                status.message == "安全认证未通过，请检查Token") {
                    await onSessionExpired()
                }
                throw NastoolAPIError.authorizationFailure(status.displayMessage)
            }
            throw NastoolAPIError.serverMessage(status.displayMessage)
        }
        return try decoder.decode(Response.self, from: data)
    }

    private func logDownloadSearchResponseIfNeeded(request: URLRequest, statusCode: Int, data: Data) {
        guard request.url?.path == "/api/v1/download/search" else {
            return
        }
        let requestBody = request.httpBody.flatMap { String(data: $0, encoding: .utf8) } ?? "<empty>"
        let responseBody = String(data: data.prefix(2048), encoding: .utf8) ?? "<non-utf8 \(data.count) bytes>"
        mobileDownloadDebugLog("[MobileDownloadDebug] request path=\(request.url?.path ?? "-") body=\(requestBody)")
        mobileDownloadDebugLog("[MobileDownloadDebug] response status=\(statusCode) bytes=\(data.count) body=\(responseBody)")
    }

    private func debugLogDownloadCommandDecode(_ command: NastoolCommandResponse, statusCode: Int) {
        mobileDownloadDebugLog(
            "[MobileDownloadDebug] decoded command on HTTP \(statusCode): " +
            "success=\(String(describing: command.success)) " +
            "code=\(String(describing: command.code)) " +
            "retcode=\(String(describing: command.retcode)) " +
            "message=\(String(describing: command.message)) " +
            "msg=\(String(describing: command.msg)) " +
            "retmsg=\(String(describing: command.retmsg)) " +
            "isSuccess=\(command.isSuccess)"
        )
    }

    private func debugLogDownloadCommandDecodeFailure(_ error: Error, statusCode: Int) {
        mobileDownloadDebugLog("[MobileDownloadDebug] command decode failed on HTTP \(statusCode): \(error.localizedDescription)")
    }

    private func mobileDownloadDebugLog(_ message: String) {
        print(message)
        mobileDownloadDebugLogger.info("\(message, privacy: .public)")
    }

    func revokeSession() async throws {
        var request = try makeFormRequest(path: "/api/v1/system/logout")
        request.httpShouldHandleCookies = false
        request.timeoutInterval = 10
        let _: NastoolCommandResponse = try await perform(request: request)
    }

    func login(username: String, password: String) async throws -> LoginResponse {
        try await postForm(
            path: "/api/v1/user/login",
            fields: [
                "username": username,
                "password": password
            ],
            includeAuth: false
        )
    }

    func fetchDownloading() async throws -> NastoolResultResponse<[DownloadTask]> {
        try await postForm(path: "/api/v1/download/now")
    }

    func fetchDownloadHistory(page: Int = 1) async throws -> DownloadHistoryResponse {
        try await postForm(path: "/api/v1/download/history", fields: ["page": String(page)])
    }

    func downloadSnapshots() -> AsyncThrowingStream<[DownloadTask], Error> {
        AsyncThrowingStream { continuation in
            let request: URLRequest
            do {
                request = try makeWebSocketRequest(path: "/api/v1/mobile/downloads/ws")
            } catch {
                continuation.finish(throwing: error)
                return
            }

            let socket = session.webSocketTask(with: request)
            let receiveTask = Task { [decoder] in
                do {
                    while !Task.isCancelled {
                        let message = try await socket.receive()
                        let data: Data
                        switch message {
                        case .data(let messageData):
                            data = messageData
                        case .string(let messageString):
                            data = Data(messageString.utf8)
                        @unknown default:
                            continue
                        }

                        let envelope = try decoder.decode(WebSocketEventEnvelope.self, from: data)
                        guard envelope.type == "downloads.snapshot" else {
                            continue
                        }
                        let event = try decoder.decode(DownloadSnapshotEvent.self, from: data)
                        continuation.yield(event.data.result)
                    }
                    continuation.finish()
                } catch {
                    if Task.isCancelled {
                        continuation.finish()
                    } else {
                        continuation.finish(throwing: error)
                    }
                }
            }

            socket.resume()
            continuation.onTermination = { @Sendable _ in
                receiveTask.cancel()
                socket.cancel(with: .goingAway, reason: nil)
            }
        }
    }

    func fetchDownloadInfo(ids: [String]) async throws -> DownloadInfoResponse {
        try await postForm(path: "/api/v1/download/info", fields: ["ids": ids.joined(separator: ",")])
    }

    func startDownload(id: String) async throws -> NastoolCommandResponse {
        try await postForm(path: "/api/v1/download/start", fields: ["id": id])
    }

    func stopDownload(id: String) async throws -> NastoolCommandResponse {
        try await postForm(path: "/api/v1/download/stop", fields: ["id": id])
    }

    func removeDownload(id: String) async throws -> NastoolCommandResponse {
        try await postForm(path: "/api/v1/download/remove", fields: ["id": id])
    }

    func fetchMediaCandidates(keyword: String, source: String? = "tmdb") async throws -> NastoolResultResponse<[MediaCandidate]> {
        try await postForm(
            path: "/api/v1/media/search",
            fields: [
                "keyword": keyword,
                "searchtype": source
            ]
        )
    }

    func fetchHomeFeed(
        group: HomeFeedGroup,
        filter: HomeFeedFilter,
        region: String?,
        language: String?,
        page: Int
    ) async throws -> HomeFeedResponse {
        try await postForm(
            path: "/api/v1/mobile/home",
            fields: [
                "group": group.rawValue,
                "filter": filter.rawValue,
                "page": String(page),
                "region": region,
                "language": language
            ]
        )
    }

    func fetchLibraryFeaturedMovie(offset: Int) async throws -> LibraryFeaturedMovieResponse {
        try await postForm(
            path: "/api/v1/mobile/home/featured",
            fields: ["offset": String(max(0, offset))]
        )
    }

    func addLibraryFeaturedMovieToContinue(
        itemID: String
    ) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/mobile/home/featured/continue",
            fields: ["item_id": itemID]
        )
    }

    func fetchForYou(limit: Int = 10) async throws -> ForYouResponse {
        try await postForm(
            path: "/api/v1/mobile/for-you",
            fields: ["limit": String(min(20, max(4, limit)))]
        )
    }

    func fetchAuthenticatedImage(from url: URL) async throws -> Data {
        let sendsAuthorization = isSameOriginAsBaseURL(url)
        do {
            return try await performImageRequest(
                url: url,
                authorization: sendsAuthorization ? token : nil
            )
        } catch let error as NastoolAPIError {
            guard sendsAuthorization,
                  case .authorizationFailure = error,
                  let fallbackAuthorization else {
                throw error
            }
            return try await performImageRequest(
                url: url,
                authorization: fallbackAuthorization
            )
        }
    }

    func hideForYouItem(
        itemKey: String,
        section: String
    ) async throws -> ForYouFeedbackResponse {
        try await postForm(
            path: "/api/v1/mobile/for-you/hide",
            fields: [
                "item_key": itemKey,
                "section": section
            ]
        )
    }

    func undoForYouFeedback(
        token: String
    ) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/mobile/for-you/undo",
            fields: ["undo_token": token]
        )
    }

    func addForYouItemToContinue(
        itemID: String
    ) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/mobile/for-you/continue",
            fields: ["item_id": itemID]
        )
    }

    func fetchHomeMediaDetail(tmdbID: String, mediaType: String) async throws -> HomeMediaDetailResponse {
        try await postForm(
            path: "/api/v1/media/detail",
            fields: [
                "tmdbid": tmdbID,
                "type": mediaType
            ]
        )
    }

    func searchKeyword(
        _ keyword: String,
        quickMode: Bool = true,
        tmdbID: String? = nil,
        mediaType: String? = nil,
        searchID: String? = nil
    ) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/search/keyword",
            fields: [
                "async": "1",
                "search_word": keyword,
                "unident": quickMode ? "1" : nil,
                "tmdbid": tmdbID,
                "media_type": mediaType,
                "search_id": searchID
            ]
        )
    }

    func fetchSearchResults(searchID: String? = nil) async throws -> SearchResultsResponse {
        try await postForm(
            path: "/api/v1/search/result",
            fields: [
                "ordered": "1",
                "search_id": searchID
            ]
        )
    }

    func fetchSearchHistory() async throws -> SearchHistoryResponse {
        try await postForm(
            path: "/api/v1/search/history",
            fields: [:]
        )
    }

    func deleteSearchHistory(searchID: String) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/search/history/delete",
            fields: [
                "search_id": searchID
            ]
        )
    }

    func fetchMobileSettings() async throws -> MobileSettingsResponse {
        try await postForm(
            path: "/api/v1/mobile/settings",
            fields: ["device_id": await MobilePushRegistrar.stableDeviceID()]
        )
    }

    func registerDevice(
        deviceID: String,
        deviceToken: String,
        bundleID: String,
        environment: String,
        appVersion: String
    ) async throws -> MobilePushRegistrationResponse {
        try await postForm(
            path: "/api/v1/mobile/device/register",
            fields: [
                "device_id": deviceID,
                "device_token": deviceToken,
                "bundle_id": bundleID,
                "environment": environment,
                "app_version": appVersion
            ]
        )
    }

    func registerLiveActivity(
        deviceID: String,
        downloadID: String,
        activityID: String,
        pushToken: String,
        environment: String,
        title: String,
        state: String,
        progress: Double,
        speed: String
    ) async throws -> MobileLiveActivityRegistrationResponse {
        try await postForm(
            path: "/api/v1/mobile/live-activity/register",
            fields: [
                "device_id": deviceID,
                "download_id": downloadID,
                "activity_id": activityID,
                "push_token": pushToken,
                "environment": environment,
                "title": title,
                "state": state,
                "progress": String(progress),
                "speed": speed
            ]
        )
    }

    func endLiveActivity(deviceID: String, activityID: String, reason: String? = nil) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/mobile/live-activity/end",
            fields: [
                "device_id": deviceID,
                "activity_id": activityID,
                "reason": reason
            ]
        )
    }

    func fetchCurrentPlayback() async throws -> MobilePlaybackResponse {
        try await postForm(
            path: "/api/v1/mobile/playback/now",
            fields: [:]
        )
    }

    func testConfig(command: String) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/config/test",
            fields: [
                "command": command
            ]
        )
    }

    func setDefaultDownloadSetting(id: String) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/mobile/settings/default-download",
            fields: [
                "id": id
            ]
        )
    }

    func setMessageClientEnabled(id: String, type: String, enabled: Bool) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/message/client/status",
            fields: [
                "flag": "enable",
                "cid": id,
                "checked": enabled ? "1" : "0",
                "type": type
            ]
        )
    }

    func setMobilePushPreference(_ preference: MobilePushPreference, enabled: Bool) async throws -> NastoolCommandResponse {
        if preference == .device {
            return try await postForm(
                path: "/api/v1/mobile/device/push",
                fields: ["device_id": await MobilePushRegistrar.stableDeviceID(), "allowed": enabled ? "1" : "0"]
            )
        }
        return try await postForm(
            path: "/api/v1/mobile/settings/push",
            fields: [
                preference.formField: enabled ? "1" : "0"
            ]
        )
    }

    func downloadSearchResult(
        id: String,
        searchID: String? = nil,
        directory: String? = nil,
        setting: String? = nil
    ) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/download/search",
            fields: [
                "id": id,
                "search_id": searchID,
                "dir": directory,
                "setting": setting
            ],
            acceptSuccessfulCommandBodyOnHTTPError: true
        )
    }

    func fetchMovieSubscriptions() async throws -> NastoolResultResponse<[String: SubscriptionItem]> {
        try await postForm(path: "/api/v1/subscribe/movie/list")
    }

    func fetchTVSubscriptions() async throws -> NastoolResultResponse<[String: SubscriptionItem]> {
        try await postForm(path: "/api/v1/subscribe/tv/list")
    }

    func addSubscription(_ request: AddSubscriptionRequest) async throws -> NastoolCommandResponse {
        try await postForm(path: "/api/v1/subscribe/add", fields: request.formFields)
    }

    func removeSubscription(id: String, mediaType: AddSubscriptionRequest.MediaType) async throws -> NastoolCommandResponse {
        try await postForm(
            path: "/api/v1/subscribe/delete",
            fields: [
                "rssid": id,
                "type": mediaType.rawValue
            ]
        )
    }

    private func endpointURL(path: String) throws -> URL {
        guard var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false) else {
            throw NastoolAPIError.invalidBaseURL
        }

        let basePath = components.path.trimmingSlashes
        let endpointPath = path.trimmingSlashes
        if basePath.isEmpty {
            components.path = "/" + endpointPath
        } else {
            components.path = "/" + [basePath, endpointPath].joined(separator: "/")
        }

        guard let url = components.url else {
            throw NastoolAPIError.invalidBaseURL
        }
        return url
    }

    private func performImageRequest(
        url: URL,
        authorization: String?
    ) async throws -> Data {
        var request = URLRequest(
            url: url,
            cachePolicy: .useProtocolCachePolicy
        )
        request.httpMethod = "GET"
        request.setValue("image/*", forHTTPHeaderField: "Accept")
        if let authorization, !authorization.isEmpty {
            request.setValue(authorization, forHTTPHeaderField: "Authorization")
        }

        let (data, response) = try await session.data(for: request)
        guard let httpResponse = response as? HTTPURLResponse else {
            throw NastoolAPIError.invalidResponse
        }
        if [401, 403].contains(httpResponse.statusCode) {
            throw NastoolAPIError.authorizationFailure("登录已失效")
        }
        guard (200..<300).contains(httpResponse.statusCode) else {
            throw NastoolAPIError.httpStatus(httpResponse.statusCode)
        }
        if let status = try? decoder.decode(
            NastoolEnvelopeStatus.self,
            from: data
        ), status.isAuthorizationFailure {
            throw NastoolAPIError.authorizationFailure(status.displayMessage)
        }
        guard httpResponse.mimeType?.lowercased().hasPrefix("image/") == true else {
            throw NastoolAPIError.invalidResponse
        }
        guard !data.isEmpty else {
            throw NastoolAPIError.invalidResponse
        }
        return data
    }

    private func isSameOriginAsBaseURL(_ url: URL) -> Bool {
        url.scheme?.lowercased() == baseURL.scheme?.lowercased()
            && url.host?.lowercased() == baseURL.host?.lowercased()
            && url.port == baseURL.port
    }

    private func formEncoded(fields: [String: String?]) -> Data {
        let body = fields
            .compactMap { key, value -> (String, String)? in
                guard let value else {
                    return nil
                }
                return (key, value)
            }
            .sorted { lhs, rhs in lhs.0 < rhs.0 }
            .map { key, value in
                "\(percentEncode(key))=\(percentEncode(value))"
            }
            .joined(separator: "&")

        return Data(body.utf8)
    }

    private func percentEncode(_ value: String) -> String {
        var allowed = CharacterSet.urlQueryAllowed
        allowed.remove(charactersIn: ":#[]@!$&'()*+,;=")
        return value.addingPercentEncoding(withAllowedCharacters: allowed) ?? value
    }

    private var fallbackAuthorization: String? {
        let primary = token?.trimmingCharacters(in: .whitespacesAndNewlines)
        let fallback = fallbackToken?.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let fallback, !fallback.isEmpty, fallback != primary else {
            return nil
        }
        return fallback
    }
}

private struct WebSocketEventEnvelope: Decodable {
    let type: String
}

private struct NastoolEnvelopeStatus: Decodable {
    let code: Int?
    let error: String?
    let success: Bool?
    let message: String?
    let msg: String?
    let retmsg: String?

    var isFailure: Bool {
        isAuthorizationFailure || code.map { $0 != 0 } == true || success == false
    }

    var isAuthorizationFailure: Bool {
        code == 401 || code == 403
    }

    var displayMessage: String {
        message ?? msg ?? retmsg ?? "Authorization failed."
    }
}

private extension String {
    var trimmingSlashes: String {
        trimmingCharacters(in: CharacterSet(charactersIn: "/"))
    }
}
