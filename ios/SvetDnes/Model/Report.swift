import Foundation

/// Denní report – zrcadlí `api/reports/YYYY-MM-DD.json` (schemaVersion 1).
struct DailyReport: Codable, Hashable, Identifiable {
    let schemaVersion: Int
    let date: String
    let generatedAt: Date
    let summarizer: String
    let overview: String?
    let stats: ReportStats
    let events: [WorldEvent]

    var id: String { date }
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
    let title: String
    let summary: String
    let whyItMatters: String?
    let location: String?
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
        case .europe: "Evropa"
        case .americas: "Amerika"
        case .asia: "Asie"
        case .mideast: "Blízký východ"
        case .africa: "Afrika"
        case .oceania: "Oceánie"
        case .other: "Jiné"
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
