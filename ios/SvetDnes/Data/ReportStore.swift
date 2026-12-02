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

    @ObservationIgnored private var reports: [String: DailyReport] = [:]
    @ObservationIgnored private var lastLatestFetch: Date?
    private let api: ReportAPI
    private let cache: DiskCache

    init(api: ReportAPI = .live, cache: DiskCache = .shared) {
        self.api = api
        self.cache = cache
        // Okamžitě ukázat poslední známý stav, síť doběhne potom.
        if let report: DailyReport = decodeCached("latest.json") {
            latest = report
            reports[report.date] = report
        }
        if let cached: ReportIndex = decodeCached("index.json") {
            index = cached.reports
        }
    }

    var isShowingToday: Bool { latest?.date == ReportDate.today() }

    /// Volá se při každém návratu do aplikace – zbytečně netahá data, když jsou čerstvá.
    func refreshLatestIfStale() async {
        if latestPhase == .loading { return }
        if isShowingToday, let last = lastLatestFetch, Date.now.timeIntervalSince(last) < 15 * 60 { return }
        await refreshLatest()
    }

    func refreshLatest() async {
        latestPhase = .loading
        do {
            let data = try await api.fetch("latest.json")
            let report = try JSON.decoder.decode(DailyReport.self, from: data)
            cache.write(data, to: "latest.json")
            cache.write(data, to: "reports/\(report.date).json")
            latest = report
            reports[report.date] = report
            lastLatestFetch = .now
            latestPhase = .loaded
        } catch {
            latestPhase = .failed(Self.message(for: error))
        }
    }

    func refreshIndex() async {
        if indexPhase == .loading { return }
        indexPhase = .loading
        do {
            let data = try await api.fetch("index.json")
            let decoded = try JSON.decoder.decode(ReportIndex.self, from: data)
            cache.write(data, to: "index.json")
            index = decoded.reports
            indexPhase = .loaded
        } catch {
            indexPhase = .failed(Self.message(for: error))
        }
    }

    /// Archivní reporty se nemění, takže stačí paměť → síť → disková záloha.
    func report(for date: String) async throws -> DailyReport {
        if let report = reports[date] { return report }
        let path = "reports/\(date).json"
        do {
            let data = try await api.fetch(path)
            let report = try JSON.decoder.decode(DailyReport.self, from: data)
            cache.write(data, to: path)
            reports[date] = report
            return report
        } catch {
            if let report: DailyReport = decodeCached(path) {
                reports[date] = report
                return report
            }
            throw error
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
                return "Nejsi připojený k internetu."
            case .timedOut:
                return "Server neodpovídá."
            default:
                return "Přehled se nepodařilo stáhnout."
            }
        }
        if let apiError = error as? APIError, case .notFound = apiError {
            return "Přehled zatím neexistuje."
        }
        if error is DecodingError {
            return "Přehled má neznámý formát. Aktualizuj aplikaci."
        }
        return "Přehled se nepodařilo stáhnout."
    }
}
