import Foundation
import Observation

@MainActor
@Observable
final class ReportStore {
    enum Phase: Equatable {
        case idle, loading, loaded
        case failed(String)
    }

    private(set) var latest: DailyReport?
    private(set) var latestPhase: Phase = .idle
    private(set) var index: [ReportIndex.Entry] = []
    private(set) var indexPhase: Phase = .idle
    /// Jazyk, ve kterém aplikace zprávy chce (ne nutně ve kterém je dostala).
    private(set) var language = AppLanguage.current

    @ObservationIgnored private var bases: [String: DailyReport] = [:]
    @ObservationIgnored private var translations: [String: ReportTranslation] = [:]
    @ObservationIgnored private var lastLatestFetch: Date?
    private let api: ReportAPI
    private let cache: DiskCache

    init(api: ReportAPI = .live, cache: DiskCache = .shared) {
        self.api = api
        self.cache = cache
        restoreFromCache()
    }

    var isShowingToday: Bool { latest?.date == ReportDate.today() }

    /// Uživatel chce zprávy v jiném jazyce, než dostal.
    var isMissingTranslation: Bool {
        guard let latest, language != "en" else { return false }
        return latest.contentLanguage != language
    }

    // MARK: - Jazyk

    func languageDidChange() async {
        let new = AppLanguage.current
        guard new != language else { return }
        language = new
        translations.removeAll()
        restoreFromCache()
        await refreshLatest()
        await refreshIndex()
    }

    // MARK: - Dnešek

    func refreshLatestIfStale() async {
        if AppLanguage.current != language { return await languageDidChange() }
        if latestPhase == .loading { return }
        if isShowingToday, let last = lastLatestFetch, Date.now.timeIntervalSince(last) < 15 * 60 { return }
        await refreshLatest()
    }

    func refreshLatest() async {
        latestPhase = .loading
        do {
            let data = try await api.fetch("latest.json")
            let base = try JSON.decoder.decode(DailyReport.self, from: data)
            cache.write(data, to: "latest.json")
            cache.write(data, to: "reports/\(base.date).json")
            bases[base.date] = base
            let translation = await fetchTranslation(latestFor: base)
            latest = base.applying(translation)
            lastLatestFetch = .now
            latestPhase = .loaded
        } catch {
            latestPhase = .failed(Self.message(for: error))
        }
    }

    // MARK: - Archiv

    func refreshIndex() async {
        if indexPhase == .loading { return }
        indexPhase = .loading
        do {
            let (data, path) = try await fetchLocalizedIndex()
            let decoded = try JSON.decoder.decode(ReportIndex.self, from: data)
            cache.write(data, to: path)
            index = decoded.reports
            indexPhase = .loaded
        } catch {
            indexPhase = .failed(Self.message(for: error))
        }
    }

    /// Archivní reporty se nemění: paměť → síť → disková záloha.
    func report(for date: String) async throws -> DailyReport {
        let base: DailyReport
        if let cached = bases[date] {
            base = cached
        } else {
            let path = "reports/\(date).json"
            do {
                let data = try await api.fetch(path)
                base = try JSON.decoder.decode(DailyReport.self, from: data)
                cache.write(data, to: path)
            } catch {
                guard let cached: DailyReport = decodeCached(path) else { throw error }
                base = cached
            }
            bases[date] = base
        }
        return base.applying(await fetchTranslation(date: date))
    }

    // MARK: - Překlady

    private func fetchTranslation(latestFor base: DailyReport) async -> ReportTranslation? {
        guard language != "en" else { return nil }
        let key = "\(base.date).\(language)"
        if let hit = translations[key] { return hit }
        if let data = try? await api.fetch("latest.\(language).json"),
           let translation = try? JSON.decoder.decode(ReportTranslation.self, from: data),
           translation.date == base.date {
            cache.write(data, to: "reports/\(key).json")
            translations[key] = translation
            return translation
        }
        return await fetchTranslation(date: base.date)
    }

    private func fetchTranslation(date: String) async -> ReportTranslation? {
        guard language != "en" else { return nil }
        let key = "\(date).\(language)"
        if let hit = translations[key] { return hit }
        let path = "reports/\(key).json"
        if let data = try? await api.fetch(path),
           let translation = try? JSON.decoder.decode(ReportTranslation.self, from: data) {
            cache.write(data, to: path)
            translations[key] = translation
            return translation
        }
        if let cached: ReportTranslation = decodeCached(path) {
            translations[key] = cached
            return cached
        }
        return nil
    }

    private func fetchLocalizedIndex() async throws -> (Data, String) {
        if language != "en", let data = try? await api.fetch("index.\(language).json") {
            return (data, "index.\(language).json")
        }
        return (try await api.fetch("index.json"), "index.json")
    }

    // MARK: - Cache

    private func restoreFromCache() {
        if let base: DailyReport = decodeCached("latest.json") {
            bases[base.date] = base
            let translation: ReportTranslation? = language == "en"
                ? nil : decodeCached("reports/\(base.date).\(language).json")
            latest = base.applying(translation)
        }
        if language != "en", let cached: ReportIndex = decodeCached("index.\(language).json") {
            index = cached.reports
        } else if let cached: ReportIndex = decodeCached("index.json") {
            index = cached.reports
        }
    }

    private func decodeCached<T: Decodable>(_ path: String) -> T? {
        guard let data = cache.read(path) else { return nil }
        return try? JSON.decoder.decode(T.self, from: data)
    }

    static func message(for error: Error) -> String {
        if let urlError = error as? URLError {
            switch urlError.code {
            case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed:
                return String(localized: "You're offline.", comment: "Error when there is no internet connection")
            case .timedOut:
                return String(localized: "The server isn't responding.", comment: "Error when a request times out")
            default:
                return String(localized: "The briefing couldn't be downloaded.", comment: "Generic download error")
            }
        }
        if let apiError = error as? APIError, case .notFound = apiError {
            return String(localized: "There's no briefing yet.", comment: "Error when the report does not exist yet")
        }
        if error is DecodingError {
            return String(localized: "The briefing is in a newer format. Update the app.",
                          comment: "Error when the report cannot be decoded")
        }
        return String(localized: "The briefing couldn't be downloaded.", comment: "Generic download error")
    }
}
