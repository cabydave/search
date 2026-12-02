import Foundation

/// Reporty jsou datované podle pražského času (tak je generuje pipeline).
enum ReportDate {
    static let timeZone = TimeZone(identifier: "Europe/Prague")!
    static let locale = Locale(identifier: "cs_CZ")

    private static let parser: DateFormatter = {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = timeZone
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    private static let longFormatter: DateFormatter = {
        let f = DateFormatter()
        f.locale = locale
        f.timeZone = timeZone
        f.setLocalizedDateFormatFromTemplate("EEEEdMMMM")
        return f
    }()

    private static let shortFormatter: DateFormatter = {
        let f = DateFormatter()
        f.locale = locale
        f.timeZone = timeZone
        f.setLocalizedDateFormatFromTemplate("dMMMMyyyy")
        return f
    }()

    private static let relativeFormatter: RelativeDateTimeFormatter = {
        let f = RelativeDateTimeFormatter()
        f.locale = locale
        f.unitsStyle = .short
        return f
    }()

    static func today(now: Date = .now) -> String { parser.string(from: now) }

    /// „Středa 2. prosince“
    static func long(_ date: String) -> String {
        guard let d = parser.date(from: date) else { return date }
        return longFormatter.string(from: d).capitalizedFirst
    }

    /// „2. prosince 2026“
    static func short(_ date: String) -> String {
        guard let d = parser.date(from: date) else { return date }
        return shortFormatter.string(from: d)
    }

    private static func formatter(_ template: String) -> DateFormatter {
        let f = DateFormatter()
        f.locale = locale
        f.timeZone = timeZone
        f.setLocalizedDateFormatFromTemplate(template)
        return f
    }

    private static let dayFormatter = formatter("d")
    private static let monthFormatter = formatter("LLL")
    private static let weekdayFormatter = formatter("EEEE")

    /// Části data pro kalendářový štítek v archivu: („2“, „PRO“, „Středa“).
    static func parts(_ date: String) -> (day: String, month: String, weekday: String)? {
        guard let d = parser.date(from: date) else { return nil }
        return (dayFormatter.string(from: d).trimmingCharacters(in: CharacterSet(charactersIn: ".")),
                monthFormatter.string(from: d).replacingOccurrences(of: ".", with: "").uppercased(),
                weekdayFormatter.string(from: d).capitalizedFirst)
    }

    static func relative(_ date: Date, now: Date = .now) -> String {
        relativeFormatter.localizedString(for: date, relativeTo: now)
    }

    static func time(_ date: Date) -> String {
        date.formatted(Date.FormatStyle(date: .omitted, time: .shortened).locale(locale))
    }

    static func dateTime(_ date: Date) -> String {
        date.formatted(Date.FormatStyle(date: .abbreviated, time: .shortened).locale(locale))
    }
}

enum Czech {
    /// 1 zdroj, 2–4 zdroje, 5+ zdrojů
    static func count(_ n: Int, _ one: String, _ few: String, _ many: String) -> String {
        "\(n) \(word(n, one, few, many))"
    }

    static func word(_ n: Int, _ one: String, _ few: String, _ many: String) -> String {
        n == 1 ? one : (2...4).contains(n) ? few : many
    }
}

extension String {
    var capitalizedFirst: String { prefix(1).uppercased() + dropFirst() }
}
