import SwiftUI

/// První vteřina aplikace: svět se nakreslí, pak na jeho okraj dopadne dnešek.
/// Začíná ve stejné barvě jako systémová launch screen, takže nic neblikne.
struct SplashView: View {
    var onFinish: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var ring: CGFloat = 0
    @State private var dot: CGFloat = 0
    @State private var wordmark: Double = 0

    var body: some View {
        ZStack {
            Color("LaunchBackground").ignoresSafeArea()
            VStack(spacing: 28) {
                Mark(progress: ring, dotProgress: dot)
                    .frame(height: 120)
                Wordmark(size: 30)
                    .opacity(wordmark)
            }
            .padding(.bottom, 40)
        }
        .task { await run() }
    }

    private func run() async {
        guard !reduceMotion, !LaunchOptions.skipAnimations else {
            ring = 1; dot = 1; wordmark = 1
            try? await Task.sleep(for: .seconds(0.4))
            onFinish()
            return
        }
        withAnimation(.easeInOut(duration: 0.6)) { ring = 1 }
        try? await Task.sleep(for: .seconds(0.45))
        withAnimation(.spring(response: 0.42, dampingFraction: 0.55)) { dot = 1 }
        withAnimation(.easeOut(duration: 0.4).delay(0.1)) { wordmark = 1 }
        try? await Task.sleep(for: .seconds(0.95))
        onFinish()
    }
}

/// Jediná uvítací obrazovka. O notifikace se žádá tady, protože právě tady
/// je vidět proč – a jde to odmítnout bez následků.
struct WelcomeView: View {
    var onFinish: () -> Void

    @AppStorage(DailyReminder.enabledKey) private var reminderOn = false
    @AppStorage(DailyReminder.minutesKey) private var reminderMinutes = DailyReminder.defaultMinutes

    var body: some View {
        VStack(spacing: 0) {
            ScrollView {
                VStack(spacing: 0) {
                    Mark()
                        .frame(height: 92)
                        .padding(.top, 56)
                    Wordmark(size: 34)
                        .padding(.top, 22)
                    Text("The world's most important news, every morning. In five minutes.", comment: "Welcome screen tagline")
                        .font(.title3)
                        .foregroundStyle(.secondary)
                        .multilineTextAlignment(.center)
                        .padding(.top, 8)

                    VStack(alignment: .leading, spacing: 24) {
                        Feature(symbol: "sunrise.fill",
                                title: String(localized: "Ready by 6 a.m.", comment: "Welcome feature title; Central European morning"),
                                text: String(localized: "Ten stories the whole world is writing about today.", comment: "Welcome feature text"))
                        Feature(symbol: "globe.europe.africa.fill",
                                title: String(localized: "Ranked by the world, not a feed", comment: "Welcome feature title"),
                                text: String(localized: "What counts is how many independent newsrooms on how many continents cover a story.", comment: "Welcome feature text"))
                        Feature(symbol: "link",
                                title: String(localized: "In your language, with sources", comment: "Welcome feature title"),
                                text: String(localized: "A short summary and links to the original articles.", comment: "Welcome feature text"))
                    }
                    .padding(.top, 44)
                }
                .padding(.horizontal, 28)
            }
            .scrollBounceBehavior(.basedOnSize)

            VStack(spacing: 6) {
                Button {
                    Task { await enableReminder() }
                } label: {
                    Text("Turn On Morning Notification", comment: "Welcome screen primary button")
                        .font(.headline)
                        .foregroundStyle(.white)
                        .frame(maxWidth: .infinity, minHeight: 54)
                        .glassCallToAction(in: Capsule(), tint: .accentColor)
                }
                .buttonStyle(PressableCardStyle())

                Button(action: onFinish) {
                    Text("Not Now", comment: "Welcome screen secondary button")
                }
                    .font(.body.weight(.medium))
                    .frame(minHeight: 44)
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 8)
        }
        .background(Color(.systemGroupedBackground).ignoresSafeArea())
    }

    private func enableReminder() async {
        if await DailyReminder.requestAuthorization() {
            reminderOn = true
            await DailyReminder.schedule(minutes: reminderMinutes)
        }
        onFinish()
    }
}

private struct Feature: View {
    let symbol: String
    let title: String
    let text: String

    var body: some View {
        HStack(alignment: .top, spacing: 16) {
            Image(systemName: symbol)
                .font(.title2)
                .foregroundStyle(Color.accentColor)
                .frame(width: 34)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(.headline)
                Text(text)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

/// Přepínače z argumentů spuštění – pro screenshoty a UI testy.
/// `-skipIntro YES`, `-skipAnimations YES`, `-debugTab 1`, `-debugOpenTop YES`.
enum LaunchOptions {
    static var skipIntro: Bool { UserDefaults.standard.bool(forKey: "skipIntro") }
    static var skipAnimations: Bool { UserDefaults.standard.bool(forKey: "skipAnimations") }
    static var tab: Int { UserDefaults.standard.integer(forKey: "debugTab") }
    static var openTopEvent: Bool { UserDefaults.standard.bool(forKey: "debugOpenTop") }
}

#Preview("Welcome") {
    WelcomeView {}
}

#Preview("Splash") {
    SplashView {}
}
