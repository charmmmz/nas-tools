import SwiftUI

struct LoginView: View {
    @Environment(SessionStore.self) private var sessionStore
    @Environment(\.verticalSizeClass) private var verticalSizeClass
    @Environment(\.scenePhase) private var scenePhase

    @State private var serverURL = ""
    @State private var username = ""
    @State private var password = ""
    @State private var validationMessage: String?
    @State private var showsPassword = false
    @State private var showsTicket = false
    private enum Field { case server, account, secret, visibleSecret }
    @FocusState private var field: Field?

    private var canSubmit: Bool {
        !serverURL.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !username.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !password.isEmpty
    }

    var body: some View {
        GeometryReader { proxy in
            let wide = proxy.size.width >= (verticalSizeClass == .compact ? 680 : 940)
            let layout = wide ? AnyLayout(HStackLayout(spacing: 0)) : AnyLayout(VStackLayout(spacing: 0))
            ScrollView {
                layout {
                    LoginArtwork(wide: wide) {
                        field = nil
                        showsPassword = false
                        showsTicket = true
                    }
                    .frame(
                        width: wide ? proxy.size.width * 0.48 : nil,
                        height: wide ? max(proxy.size.height, proxy.size.width * 0.42) : nil
                    )
                    form
                        .frame(maxWidth: 424)
                        .padding(.horizontal, wide ? 36 : 26)
                        .padding(.top, wide ? 72 : 26)
                        .padding(.bottom, 32)
                        .frame(maxWidth: .infinity)
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .overlay(alignment: .topTrailing) {
                if wide { LoginAppearanceButton().padding(20) }
            }
        }
        .ignoresSafeArea(.container, edges: .bottom)
        .background(Cinema.paper.ignoresSafeArea())
        .sheet(isPresented: $showsTicket) { ProjectionistTicket() }
        .onAppear {
            if let hint = sessionStore.loginHint, serverURL.isEmpty, username.isEmpty {
                serverURL = hint.serverURL.absoluteString
                username = hint.username
            }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase != .active { showsPassword = false }
        }
    }

    private var form: some View {
        VStack(alignment: .leading, spacing: 24) {
            Text("连接媒体库")
                .font(Cinema.heading(30))
                .accessibilityAddTraits(.isHeader)

            VStack(spacing: 0) {
                LoginRow(title: "服务器地址", symbol: "server.rack", active: field == .server) {
                    TextField("服务器地址", text: $serverURL, prompt: Text(verbatim: "https://nas.example"))
                        .accessibilityIdentifier("Server URL")
                        .textInputAutocapitalization(.never)
                        .keyboardType(.URL).autocorrectionDisabled()
                        .focused($field, equals: .server)
                        .submitLabel(.next).onSubmit { field = .account }
                }
                LoginRow(title: username.isEmpty ? nil : "用户名", symbol: "person", active: field == .account) {
                    TextField("用户名", text: $username)
                        .accessibilityIdentifier("Username")
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                        .textContentType(.username).focused($field, equals: .account)
                        .submitLabel(.next).onSubmit { field = showsPassword ? .visibleSecret : .secret }
                }
                passwordRow
            }
            if let message = validationMessage ?? sessionStore.errorMessage {
                Text(message).font(.subheadline).foregroundStyle(Cinema.accent)
            }
            Button(action: signIn) {
                HStack {
                    if sessionStore.isLoading { ProgressView().tint(Cinema.paper) }
                    else { Text("登录"); Image(systemName: "arrow.right") }
                }
                .font(.headline).frame(maxWidth: .infinity, minHeight: 54)
                .foregroundStyle(Cinema.paper)
                .background(Cinema.ink, in: Capsule())
            }
            .accessibilityIdentifier("Sign In")
            .disabled(!canSubmit || sessionStore.isLoading)
            .opacity(canSubmit ? 1 : 0.65)
            .padding(.top, 8)
        }
        .foregroundStyle(Cinema.ink)
    }

    private var passwordRow: some View {
        let editing = field == .secret || field == .visibleSecret
        return LoginRow(title: password.isEmpty ? nil : "密码", symbol: "lock", active: editing) {
            // Keep the secure field mounted so AutoFill doesn't interpret revealing it as submission.
            ZStack {
                SecureField("密码", text: $password)
                    .textContentType(.password)
                    .focused($field, equals: .secret)
                    .accessibilityIdentifier("Password")
                    .opacity(showsPassword ? 0 : 1)
                TextField("密码", text: $password)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                    .focused($field, equals: .visibleSecret)
                    .accessibilityIdentifier("Password")
                    .opacity(showsPassword ? 1 : 0)
            }
            .submitLabel(.go).onSubmit(signIn)
            .padding(.trailing, 44)
        }
        .overlay(alignment: .trailing) {
            Button {
                showsPassword.toggle()
                if editing { field = showsPassword ? .visibleSecret : .secret }
            } label: {
                Image(systemName: showsPassword ? "eye.slash" : "eye")
                    .foregroundStyle(Cinema.quiet)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(showsPassword ? "隐藏密码" : "显示密码")
        }
    }

    private func signIn() {
        guard canSubmit, !sessionStore.isLoading else { return }
        validationMessage = nil
        field = nil
        showsPassword = false

        guard let url = normalizedServerURL() else {
            validationMessage = "请输入有效的服务器地址。"
            return
        }

        Task {
            await sessionStore.login(
                serverURL: url,
                username: username.trimmingCharacters(in: .whitespacesAndNewlines),
                password: password
            )
        }
    }

    private func normalizedServerURL() -> URL? {
        var value = serverURL.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty else {
            return nil
        }

        let lowercased = value.lowercased()
        if !lowercased.hasPrefix("http://") && !lowercased.hasPrefix("https://") {
            value = "https://\(value)"
        }

        guard let url = URL(string: value), url.host != nil else {
            return nil
        }
        return url
    }
}

private struct LoginRow<Content: View>: View {
    let title: LocalizedStringKey?
    let symbol: String
    let active: Bool
    @ViewBuilder let content: Content

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: symbol)
                .foregroundStyle(active ? Cinema.accent : Cinema.quiet)
                .frame(width: 20)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                if let title {
                    Text(title)
                        .font(.caption.weight(.medium))
                        .foregroundStyle(Cinema.quiet)
                        .accessibilityHidden(true)
                }
                content
            }
        }
        .frame(minHeight: 72)
        .overlay(alignment: .bottom) {
            Rectangle().fill(active ? Cinema.accent : Cinema.line).frame(height: 1)
        }
    }
}

private struct LoginAppearanceButton: View {
    var body: some View {
        AppearanceButton()
            .buttonStyle(.bordered)
            .buttonBorderShape(.circle)
            .controlSize(.large)
            .tint(Cinema.ink)
    }
}

private struct LoginArtwork: View {
    let wide: Bool
    let showTicket: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Button(action: showTicket) { CinemaWordmark(height: wide ? 42 : 36) }
                    .buttonStyle(.plain)
                    .accessibilityHint("查看 99 的电影票")
                Spacer()
                if !wide { LoginAppearanceButton() }
            }
            .padding(.leading, wide ? 32 : 22)
            .padding(.trailing, 16)
            .padding(.top, wide ? 26 : 8)
            .padding(.bottom, 6)

            Button(action: showTicket) {
                if wide {
                    GeometryReader { space in
                        // The cat and sun occupy the middle 60% of the 5:3 illustration.
                        let width = max(space.size.width, min(space.size.height, space.size.width) * 5 / 3)
                        Image("Row9Horizon")
                            .resizable()
                            .frame(width: width, height: width * 3 / 5)
                            .position(x: space.size.width / 2, y: space.size.height - width * 3 / 10)
                    }
                    .clipped()
                    .contentShape(Rectangle())
                } else {
                    Image("Row9Horizon").resizable().scaledToFit()
                }
            }
            .buttonStyle(.plain)
            .accessibilityLabel("放映员 99 的电影票")
            .accessibilityIdentifier("Row9.Ticket")
        }
    }
}

private struct ProjectionistTicket: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                HStack {
                    CinemaWordmark(height: 30)
                    Spacer()
                    Text("ADMIT ONE").font(.caption.monospaced())
                    Button { dismiss() } label: {
                        Image(systemName: "xmark").frame(width: 44, height: 44)
                    }
                    .accessibilityLabel("关闭")
                }
                Divider()
                Image("Row9Portrait")
                    .resizable().scaledToFit()
                    .frame(maxWidth: 212)
                    .background { Circle().fill(Cinema.vermilion).padding(14) }
                    .accessibilityHidden(true)
                Text("放映员 99").font(Cinema.heading(24))
                Rectangle().stroke(style: StrokeStyle(lineWidth: 1, dash: [4, 4]))
                    .frame(height: 1).foregroundStyle(Cinema.quiet)
                HStack {
                    seatNumber("排号 · ROW")
                    Divider()
                    seatNumber("座位 · SEAT")
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("第 9 排，第 9 座")
            }
            .padding(22)
        }
        .foregroundStyle(Cinema.ink)
        .background(Cinema.paper)
        .presentationDetents([.height(505), .large])
    }

    private func seatNumber(_ label: LocalizedStringKey) -> some View {
        VStack(spacing: 4) {
            Text(label).font(.caption.monospaced())
            Text("09").font(.system(.largeTitle, design: .serif, weight: .bold))
                .foregroundStyle(Cinema.accent)
        }
        .frame(maxWidth: .infinity)
    }
}

#Preview {
    LoginView()
        .environment(SessionStore(credentialStore: VolatileCredentialStore()))
}
