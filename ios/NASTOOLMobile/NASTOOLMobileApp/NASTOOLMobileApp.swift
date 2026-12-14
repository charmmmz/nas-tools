import SwiftUI

@main
struct NASTOOLMobileApp: App {
    @State private var sessionStore = SessionStoreFactory.make()
    @UIApplicationDelegateAdaptor(MobilePushAppDelegate.self) private var appDelegate

    var body: some Scene {
        WindowGroup {
            AppRootView()
                .environment(sessionStore)
                .task {
                    try? sessionStore.restore()
                    await configurePushRegistration()
                }
                .onChange(of: sessionStore.isAuthenticated) { _, _ in
                    Task {
                        await configurePushRegistration()
                    }
                }
        }
        .commands { WorkspaceCommands() }
    }

    @MainActor
    private func configurePushRegistration() async {
        guard let apiClient = sessionStore.apiClient else {
            return
        }
        appDelegate.apiProvider = { sessionStore.apiClient }
        await MobilePushRegistrar(api: apiClient).requestAuthorizationAndRegisterForRemoteNotifications()
    }
}
