import SwiftUI
import UIKit

struct SettingsView: View {
    @Environment(ReportStore.self) private var store
    @AppStorage(DailyReminder.enabledKey) private var reminderOn = false
    @AppStorage(DailyReminder.minutesKey) private var reminderMinutes = DailyReminder.defaultMinutes
    @AppStorage(AppLanguage.overrideKey) private var newsLanguage = ""
    @State private var showDeniedAlert = false
    @Environment(\.openURL) private var openURL

    var body: some View {
        NavigationStack {
            Form {
                languageSection

                Section {
                    Toggle(isOn: $reminderOn) {
                        Text("Morning Notification", comment: "Settings toggle for the daily reminder")
                    }
                    .tint(Palette.lime)
                    if reminderOn {
                        DatePicker(selection: reminderTime, displayedComponents: .hourAndMinute) {
                            Text("Time", comment: "Settings row: time of the daily reminder")
                        }
                    }
                } footer: {
                    Text("The briefing is ready around 6 a.m. Central European Time. The notification is local.",
                         comment: "Settings footer under the reminder")
                }

                Section {
                    NavigationLink {
                        MethodologyView()
                    } label: {
                        Text("How Stories Are Chosen", comment: "Settings row opening the methodology page")
                    }
                }

                Section {
                    Link(destination: AppConfig.privacyURL) {
                        Text("Privacy Policy", comment: "Settings row opening the privacy policy web page")
                    }
                    LabeledContent {
                        Text(verbatim: appVersion)
                    } label: {
                        Text("Version", comment: "Settings row showing the app version")
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(Palette.canvas)
            .navigationTitle(Text("Settings", comment: "Title of the settings tab"))
            .onChange(of: reminderOn) { _, isOn in
                Task { await applyReminder(isOn) }
            }
            .onChange(of: reminderMinutes) { _, minutes in
                guard reminderOn else { return }
                Task { await DailyReminder.schedule(minutes: minutes) }
            }
            .onChange(of: newsLanguage) { _, _ in
                Task { await store.languageDidChange() }
            }
            .alert(Text("Notifications Are Off", comment: "Alert title when notification permission is denied"),
                   isPresented: $showDeniedAlert) {
                Button {
                    open(UIApplication.openNotificationSettingsURLString)
                } label: {
                    Text("Open Settings", comment: "Button that opens iOS Settings")
                }
                Button(role: .cancel) {} label: {
                    Text("Cancel", comment: "Dismiss button")
                }
            } message: {
                Text("Allow notifications for Dayten in iOS Settings.",
                     comment: "Alert message when notification permission is denied")
            }
        }
    }

    private var languageSection: some View {
        Section {
            Picker(selection: $newsLanguage) {
                Text("Automatic (\(AppLanguage.nativeName(AppLanguage.system)))",
                     comment: "News language option that follows the app language; the value is a language name")
                    .tag("")
                ForEach(AppLanguage.supported, id: \.self) { code in
                    Text(verbatim: AppLanguage.nativeName(code)).tag(code)
                }
            } label: {
                Text("News Language", comment: "Settings row choosing the language of the news")
            }
            .pickerStyle(.navigationLink)

            Button {
                open(UIApplication.openSettingsURLString)
            } label: {
                LabeledContent {
                    Text(verbatim: AppLanguage.nativeName(AppLanguage.system))
                } label: {
                    Text("App Language", comment: "Settings row that opens the iOS language setting for the app")
                        .foregroundStyle(Color.primary)
                }
            }
        } header: {
            Text("Language", comment: "Settings section header")
        } footer: {
            Text("News follows the app language unless you choose another one. The app language itself is set in iOS Settings.",
                 comment: "Settings footer explaining the two language settings")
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

    private func open(_ string: String) {
        if let url = URL(string: string) { openURL(url) }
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
            Section {
                Text("Every morning, the news of 27 newsrooms on six continents from the last 30 hours. Sport, culture, opinion and sponsored content are left out.",
                     comment: "Methodology: where the news comes from")
            } header: {
                Text("Where the News Comes From", comment: "Methodology section header")
            }
            Section {
                Text("Articles about the same event are grouped together. What counts is how many newsrooms cover it independently, and from how many parts of the world.",
                     comment: "Methodology: how significance is measured, part 1")
                Text("Copies of one agency story count once, so a story covered across continents beats one country's top story.",
                     comment: "Methodology: how significance is measured, part 2")
            } header: {
                Text("What Makes a Story Significant", comment: "Methodology section header")
            }
            Section {
                Text("AI writes and translates the summaries only from the headlines and standfirsts it was given. Every story links to all of its sources.",
                     comment: "Methodology: how summaries are written")
            } header: {
                Text("Summaries", comment: "Methodology section header")
            }
            Section {
                Text("The ranking shows what the world's newsrooms write about, not objective importance. Less covered regions can be underrated.",
                     comment: "Methodology: limitations")
            } header: {
                Text("Limits", comment: "Methodology section header")
            }
        }
        .scrollContentBackground(.hidden)
        .background(Palette.canvas)
        .navigationTitle(Text("How It Works", comment: "Title of the methodology page"))
        .navigationBarTitleDisplayMode(.inline)
    }
}
