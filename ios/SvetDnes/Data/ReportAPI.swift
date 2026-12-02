import Foundation

enum APIError: Error {
    case badResponse
    case notFound
    case http(Int)
}

/// Statické JSON API na GitHub Pages. Žádná autentizace, žádný vlastní server.
struct ReportAPI {
    let baseURL: URL
    var session: URLSession = .shared

    static let live = ReportAPI(baseURL: AppConfig.reportBaseURL)

    func fetch(_ path: String) async throws -> Data {
        var request = URLRequest(url: baseURL.appending(path: path))
        // GitHub Pages posílá max-age=600; chceme vždy čerstvý stav, offline řeší DiskCache.
        request.cachePolicy = .reloadIgnoringLocalCacheData
        request.timeoutInterval = 20
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else { throw APIError.badResponse }
        switch http.statusCode {
        case 200..<300: return data
        case 404: throw APIError.notFound
        default: throw APIError.http(http.statusCode)
        }
    }
}

/// Poslední stažené verze pro offline režim. Caches může systém promazat – nevadí, jde jen o zálohu.
struct DiskCache {
    let directory: URL

    static let shared = DiskCache(
        directory: FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appending(path: "reports", directoryHint: .isDirectory)
    )

    func read(_ path: String) -> Data? {
        try? Data(contentsOf: fileURL(path))
    }

    func write(_ data: Data, to path: String) {
        try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try? data.write(to: fileURL(path), options: .atomic)
    }

    private func fileURL(_ path: String) -> URL {
        directory.appending(path: path.replacingOccurrences(of: "/", with: "_"))
    }
}
