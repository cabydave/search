import SwiftUI
import UIKit

struct SettingsView: View {
    @AppStorage(DailyReminder.enabledKey) private var reminderOn = false
    @AppStorage(DailyReminder.minutesKey) private var reminderMinutes = DailyReminder.defaultMinutes
    @State private var showDeniedAlert = false
    @Environment(\.openURL) private var openURL

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Toggle("Ranní upozornění", isOn: $reminderOn)
                    if reminderOn {
                        DatePicker("Čas", selection: reminderTime, displayedComponents: .hourAndMinute)
                    }
                } footer: {
                    Text("Přehled vzniká každé ráno kolem 6:00 pražského času. Upozornění je lokální, aplikace kvůli němu nic neposílá na server.")
                }

                Section {
                    NavigationLink("Jak se vybírají události") { MethodologyView() }
                }

                Section {
                    LabeledContent("Verze", value: appVersion)
                }
            }
            .navigationTitle("Nastavení")
            .onChange(of: reminderOn) { _, isOn in
                Task { await applyReminder(isOn) }
            }
            .onChange(of: reminderMinutes) { _, minutes in
                guard reminderOn else { return }
                Task { await DailyReminder.schedule(minutes: minutes) }
            }
            .alert("Oznámení jsou vypnutá", isPresented: $showDeniedAlert) {
                Button("Otevřít Nastavení") {
                    if let url = URL(string: UIApplication.openNotificationSettingsURLString) {
                        openURL(url)
                    }
                }
                Button("Zrušit", role: .cancel) {}
            } message: {
                Text("Povol oznámení pro Svět dnes v Nastavení iOS.")
            }
        }
    }

    private var reminderTime: Binding<Date> {
        Binding(
            get: {
                Calendar.current.date(bySettingHour: reminderMinutes / 60, minute: reminderMinutes % 60,
                                      second: 0, of: .now) ?? .now
            },
            set: { date in
                let parts = Calendar.current.dateComponents([.hour, .minute], from: date)
                reminderMinutes = (parts.hour ?? 7) * 60 + (parts.minute ?? 0)
            }
        )
    }

    private func applyReminder(_ isOn: Bool) async {
        guard isOn else {
            DailyReminder.cancel()
            return
        }
        if await DailyReminder.requestAuthorization() {
            await DailyReminder.schedule(minutes: reminderMinutes)
        } else {
            reminderOn = false
            showDeniedAlert = true
        }
    }

    private var appVersion: String {
        let info = Bundle.main.infoDictionary
        let version = info?["CFBundleShortVersionString"] as? String ?? "–"
        let build = info?["CFBundleVersion"] as? String ?? "–"
        return "\(version) (\(build))"
    }
}

struct MethodologyView: View {
    var body: some View {
        List {
            Section("Odkud jsou zprávy") {
                Text("Každé ráno se stáhnou zahraniční zpravodajské kanály 27 redakcí z Evropy, Ameriky, Asie, Blízkého východu, Afriky a Austrálie – zprávy za posledních zhruba 30 hodin. Sport, kultura, komentáře a placený obsah se vyřazují.")
            }
            Section("Jak se pozná významná událost") {
                Text("Články o stejné události se seskupí podle podobnosti textu. Významnost určuje, kolik redakcí o události nezávisle píše a z kolika částí světa jsou.")
                Text("Převzaté agenturní texty se stejným titulkem se počítají jako jeden hlas. Další redakce ze stejného regionu mají postupně menší váhu, takže událost, o které píše celý svět, předběhne téma jedné země. Starší zprávy postupně ztrácejí váhu.")
            }
            Section("Shrnutí") {
                Text("České shrnutí píše jazykový model výhradně z titulků a perexů nalezených článků. Když model není k dispozici, zobrazí se původní anglický titulek a perex. U každé události jsou odkazy na všechny zdroje.")
            }
            Section("Co to neumí") {
                Text("Žebříček měří, o čem světová média píšou, ne objektivní důležitost. Málo sledované regiony a pomalé dlouhodobé krize mohou být podhodnocené.")
            }
        }
        .navigationTitle("Jak to funguje")
        .navigationBarTitleDisplayMode(.inline)
    }
}
