import SwiftUI

@main
struct SvetDnesApp: App {
    @State private var store = ReportStore()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(store)
        }
    }
}

struct RootView: View {
    @Environment(ReportStore.self) private var store
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        TabView {
            TodayView()
                .tabItem { Label("Dnes", systemImage: "globe.europe.africa") }
            ArchiveView()
                .tabItem { Label("Archiv", systemImage: "calendar") }
            SettingsView()
                .tabItem { Label("Nastavení", systemImage: "gearshape") }
        }
        .onChange(of: scenePhase, initial: true) { _, phase in
            guard phase == .active else { return }
            Task { await store.refreshLatestIfStale() }
        }
    }
}
