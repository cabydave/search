import Foundation

/// Jazyk zpráv. Výchozí je jazyk aplikace – ten, který iOS vybral podle
/// systému nebo podle nastavení jazyka aplikace v Nastavení iOS. V aplikaci
/// ho jde přepsat jen pro zprávy; rozhraní se řídí iOS, jako u aplikací Applu.
enum AppLanguage {
    /// Musí odpovídat `LANGUAGES` v pipeline (+ angličtina jako základ).
    static let supported = [
        "en", "cs", "sk", "pl", "hu", "ro", "de", "fr", "es", "pt-BR", "it", "nl", "sv", "da", "nb",
        "fi", "ru", "uk", "tr", "el", "ja", "ko", "zh-Hans", "zh-Hant", "ar", "he", "hi", "id", "th", "vi",
    ]

    /// Klíč v UserDefaults; prázdný řetězec = automaticky.
    static let overrideKey = "newsLanguage"

    static var system: String {
        Bundle.main.preferredLocalizations.lazy.compactMap(match).first ?? "en"
    }

    static var current: String {
        let chosen = UserDefaults.standard.string(forKey: overrideKey) ?? ""
        return supported.contains(chosen) ? chosen : system
    }

    /// „pt“ → „pt-BR“, „zh-Hans-CN“ → „zh-Hans“, „nb-NO“ → „nb“.
    static func match(_ code: String) -> String? {
        if supported.contains(code) { return code }
        let lower = code.lowercased()
        if let prefixed = supported.first(where: { lower.hasPrefix($0.lowercased()) }) { return prefixed }
        let language = Locale(identifier: code).language.languageCode?.identifier ?? String(lower.prefix(2))
        if language == "no" { return "nb" }
        return supported.first { $0.lowercased().hasPrefix(language) }
    }

    /// Název jazyka v něm samém – „Čeština“, „Deutsch“, „日本語“.
    static func nativeName(_ code: String) -> String {
        Locale(identifier: code).localizedString(forIdentifier: code)?.capitalizedFirst ?? code
    }
}
