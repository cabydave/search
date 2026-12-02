import UserNotifications

/// Lokální opakované upozornění. Bez push serveru – report vzniká ráno
/// v pevný čas, takže stačí připomínka v čase, kdy už je hotový.
enum DailyReminder {
    static let enabledKey = "reminderEnabled"
    static let minutesKey = "reminderMinutes"
    static let defaultMinutes = 7 * 60

    private static let identifier = "daily-report"

    static func requestAuthorization() async -> Bool {
        let center = UNUserNotificationCenter.current()
        switch await center.notificationSettings().authorizationStatus {
        case .authorized, .provisional, .ephemeral:
            return true
        case .denied:
            return false
        case .notDetermined:
            return (try? await center.requestAuthorization(options: [.alert, .sound])) ?? false
        @unknown default:
            return false
        }
    }

    static func schedule(minutes: Int) async {
        let content = UNMutableNotificationContent()
        content.title = "Svět dnes"
        content.body = String(localized: "Your morning briefing of the world's most significant news is ready.",
                              comment: "Body of the daily notification")
        content.sound = .default

        var components = DateComponents()
        components.hour = minutes / 60
        components.minute = minutes % 60
        let trigger = UNCalendarNotificationTrigger(dateMatching: components, repeats: true)

        let center = UNUserNotificationCenter.current()
        center.removePendingNotificationRequests(withIdentifiers: [identifier])
        try? await center.add(UNNotificationRequest(identifier: identifier, content: content, trigger: trigger))
    }

    static func cancel() {
        UNUserNotificationCenter.current().removePendingNotificationRequests(withIdentifiers: [identifier])
    }
}
