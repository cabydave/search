import Foundation

/// Reporty jsou datované podle pražského času (tak je generuje pipeline),
/// formát a jazyk dat se řídí jazykem aplikace.
enum ReportDate {
    static let timeZone = TimeZone(identifier: "Europe/Prague")!

    private static let parser: DateFormatter = {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = timeZone
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    private static func formatter(_ template: String) -> DateFormatter {
        let f = DateFormatter()
        f.locale = .autoupdatingCurrent
        f.timeZone = timeZone
        f.setLocalizedDateFormatFromTemplate(template)
        return f
    }

    private static let longFormatter = formatter("EEEEdMMMM")
    private static let shortFormatter = formatter("dMMMMyyyy")
    private static let dayFormatter = formatter("d")
    private static let monthFormatter = formatter("LLL")
    private static let weekdayFormatter = formatter("EEEE")

    private static let relativeFormatter: RelativeDateTimeFormatter = {
        let f = RelativeDateTimeFormatter()
        f.locale = .autoupdatingCurrent
        f.unitsStyle = .short
        return f
    }()

    static func today(now: Date = .now) -> String { parser.string(from: now) }

    /// „Středa 2. prosince“ / „Wednesday, December 2“
    static func long(_ date: String) -> String {
        guard let d = parser.date(from: date) else { return date }
        return longFormatter.string(from: d).capitalizedFirst
    }

    /// „2. prosince 2026“ / „December 2, 2026“
    static func short(_ date: String) -> String {
        guard let d = parser.date(from: date) else { return date }
        return shortFormatter.string(from: d)
    }

    /// Části data pro kalendářový štítek v archivu.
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
        date.formatted(date: .omitted, time: .shortened)
    }

    static func dateTime(_ date: Date) -> String {
        date.formatted(date: .abbreviated, time: .shortened)
    }
}

extension String {
    var capitalizedFirst: String { prefix(1).uppercased() + dropFirst() }
}
