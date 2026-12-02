import Foundation

/// Denní report – zrcadlí `api/reports/YYYY-MM-DD.json` (schemaVersion 1).
/// Texty jsou anglicky; ostatní jazyky přicházejí jako `ReportTranslation`.
struct DailyReport: Codable, Hashable, Identifiable {
    let schemaVersion: Int
    let date: String
    let generatedAt: Date
    let summarizer: String
    var overview: String?
    let stats: ReportStats
    let languages: [String]?
    var events: [WorldEvent]

    /// Jazyk, ve kterém jsou texty právě zobrazené. Neposílá se, určí ho `applying`.
    var contentLanguage: String = "en"

    var id: String { date }

    private enum CodingKeys: String, CodingKey {
        case schemaVersion, date, generatedAt, summarizer, overview, stats, languages, events
    }

    /// Přeložené texty přes anglický základ. Událost bez překladu zůstane
    /// anglicky; překlad jiného dne se ignoruje.
    func applying(_ translation: ReportTranslation?) -> DailyReport {
        guard let translation, translation.date == date else { return self }
        var copy = self
        var translated = 0
        copy.events = events.map { event in
            guard let text = translation.events[event.id] else { return event }
            translated += 1
            var event = event
            event.title = text.title
            event.summary = text.summary
            event.whyItMatters = text.whyItMatters
            event.location = text.location
            return event
        }
        guard translated > 0 else { return self }
        copy.overview = translation.overview
        copy.contentLanguage = translation.language
        return copy
    }
}

struct ReportStats: Codable, Hashable {
    let sources: Int
    let articles: Int
    let clusters: Int
}

struct WorldEvent: Codable, Hashable, Identifiable {
    let id: String
    let rank: Int
    let score: Double
    let category: EventCategory
    var title: String
    var summary: String
    var whyItMatters: String?
    var location: String?
    let sourceCount: Int
    let regions: [Region]
    let firstSeen: Date
    let lastSeen: Date
    let aiSummary: Bool
    let articles: [SourceArticle]
}

struct SourceArticle: Codable, Hashable, Identifiable {
    let source: String
    let title: String
    /// Záměrně String: jedna rozbitá URL od vydavatele nesmí shodit dekódování celého reportu.
    let url: String
    let publishedAt: Date?

    var id: String { url }
    var link: URL? { URL(string: url) }
}

/// `api/reports/YYYY-MM-DD.<lang>.json` – jen texty, klíčované id události.
struct ReportTranslation: Codable, Hashable {
    let language: String
    let date: String
    let overview: String?
    let events: [String: EventText]

    struct EventText: Codable, Hashable {
        let title: String
        let summary: String
        let whyItMatters: String?
        let location: String?
    }
}

enum EventCategory: String, Codable, CaseIterable {
    case konflikt, politika, ekonomika, katastrofa, zdravi, veda, klima, pravo, spolecnost, ostatni

    init(from decoder: Decoder) throws {
        let raw = try decoder.singleValueContainer().decode(String.self)
        self = EventCategory(rawValue: raw) ?? .ostatni
    }
}

enum Region: String, Codable {
    case europe, americas, asia, mideast, africa, oceania, other

    init(from decoder: Decoder) throws {
        let raw = try decoder.singleValueContainer().decode(String.self)
        self = Region(rawValue: raw) ?? .other
    }

    var title: String {
        switch self {
        case .europe: String(localized: "Europe", comment: "World region")
        case .americas: String(localized: "Americas", comment: "World region")
        case .asia: String(localized: "Asia", comment: "World region")
        case .mideast: String(localized: "Middle East", comment: "World region")
        case .africa: String(localized: "Africa", comment: "World region")
        case .oceania: String(localized: "Oceania", comment: "World region")
        case .other: String(localized: "Other", comment: "World region that is none of the named ones")
        }
    }
}

struct ReportIndex: Codable {
    let schemaVersion: Int
    let reports: [Entry]

    struct Entry: Codable, Hashable, Identifiable {
        let date: String
        let generatedAt: Date
        let eventCount: Int
        let topTitle: String?

        var id: String { date }
    }
}

enum JSON {
    static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }()
}
