import SwiftUI

@main
struct SvetDnesApp: App {
    @State private var store = ReportStore()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(store)
                .fontDesign(.rounded)
        }
    }
}

/// Splash → uvítání (jen poprvé) → aplikace.
struct RootView: View {
    @AppStorage("hasSeenIntro") private var hasSeenIntro = false
    @State private var phase = Phase.splash

    private enum Phase { case splash, welcome, main }

    var body: some View {
        ZStack {
            switch phase {
            case .splash:
                SplashView { advance() }
                    .transition(.opacity)
            case .welcome:
                WelcomeView {
                    hasSeenIntro = true
                    withAnimation(.easeInOut(duration: 0.35)) { phase = .main }
                }
                .transition(.opacity)
            case .main:
                MainTabs()
                    .transition(.opacity)
            }
        }
    }

    private func advance() {
        let next: Phase = (hasSeenIntro || LaunchOptions.skipIntro) ? .main : .welcome
        withAnimation(.easeInOut(duration: 0.35)) { phase = next }
    }
}

struct MainTabs: View {
    @Environment(ReportStore.self) private var store
    @Environment(\.scenePhase) private var scenePhase
    @State private var tab = LaunchOptions.tab

    var body: some View {
        TabView(selection: $tab) {
            TodayView()
                .tabItem { Label { Text("Today", comment: "Tab bar item") } icon: { Image(systemName: "square.grid.2x2") } }
                .tag(0)
            ArchiveView()
                .tabItem { Label { Text("Archive", comment: "Tab bar item") } icon: { Image(systemName: "calendar") } }
                .tag(1)
            SettingsView()
                .tabItem { Label { Text("Settings", comment: "Tab bar item") } icon: { Image(systemName: "gearshape") } }
                .tag(2)
        }
        .onChange(of: scenePhase, initial: true) { _, phase in
            guard phase == .active else { return }
            Task { await store.refreshLatestIfStale() }
        }
    }
}
