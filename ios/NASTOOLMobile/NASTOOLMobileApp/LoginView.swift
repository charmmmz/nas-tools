import SwiftUI

struct LoginView: View {
    @Environment(SessionStore.self) private var sessionStore

    @State private var serverURL = ""
    @State private var username = ""
    @State private var password = ""
    @State private var validationMessage: String?

    private var canSubmit: Bool {
        !serverURL.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !username.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !password.isEmpty
    }

    private enum Field { case server, account, secret }
    @FocusState private var field: Field?

    var body: some View {
        VStack(spacing: 0) {
            MagazineMasthead()
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    HStack {
                        SectionHeading(title: "连接媒体库", eyebrow: "NAS TOOL", detail: "SIGN IN")
                        OrbitMark()
                    }
                    VStack(spacing: 0) {
                        TextField("服务器地址", text: $serverURL)
                            .accessibilityIdentifier("Server URL")
                            .textInputAutocapitalization(.never)
                            .keyboardType(.URL).autocorrectionDisabled()
                            .focused($field, equals: .server)
                            .submitLabel(.next).onSubmit { field = .account }
                            .padding(17)
                        Divider()
                        TextField("用户名", text: $username)
                            .accessibilityIdentifier("Username")
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                            .textContentType(.username).focused($field, equals: .account)
                            .submitLabel(.next).onSubmit { field = .secret }
                            .padding(17)
                        Divider()
                        SecureField("密码", text: $password)
                            .accessibilityIdentifier("Password")
                            .textContentType(.password).focused($field, equals: .secret)
                            .submitLabel(.go).onSubmit(signIn)
                            .padding(17)
                    }
                    .background(Cinema.surface, in: RoundedRectangle(cornerRadius: 15))
                    .overlay { RoundedRectangle(cornerRadius: 15).stroke(Cinema.line) }
                    if let message = validationMessage ?? sessionStore.errorMessage {
                        Text(message).font(.subheadline).foregroundStyle(Cinema.accent)
                    }
                    Button(action: signIn) {
                        HStack {
                            if sessionStore.isLoading { ProgressView().tint(Cinema.paper) }
                            else { Text("登录"); Image(systemName: "arrow.right") }
                        }
                        .font(.headline).frame(maxWidth: .infinity, minHeight: 52)
                        .foregroundStyle(Cinema.paper)
                        .background(Cinema.ink, in: RoundedRectangle(cornerRadius: 12))
                    }
                    .accessibilityIdentifier("Sign In")
                    .disabled(!canSubmit || sessionStore.isLoading)
                    .opacity(canSubmit ? 1 : 0.52)
                }
                .frame(maxWidth: 440).padding(.horizontal, 24).padding(.top, 54)
            }
            .scrollDismissesKeyboard(.interactively)
        }
        .background(Cinema.paper.ignoresSafeArea())
    }

    private func signIn() {
        guard canSubmit, !sessionStore.isLoading else { return }
        validationMessage = nil
        field = nil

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

#Preview {
    LoginView()
        .environment(SessionStore(credentialStore: VolatileCredentialStore()))
}
