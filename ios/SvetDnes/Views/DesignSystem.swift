import SwiftUI
import UIKit

/// Bento: šedý podklad, bílé dlaždice, uhlové zvýraznění, jedna limetková.
/// Sklo (LiquidGlass.swift) jen na plovoucí vrstvě nad dlaždicemi.
enum Design {
    static let tileRadius: CGFloat = 24
    static let smallRadius: CGFloat = 20
    static let screenPadding: CGFloat = 16
    static let tilePadding: CGFloat = 18
    static let gap: CGFloat = 10
}

enum Palette {
    static let canvas = Color(light: 0xF2F2F0, dark: 0x0C0C0B)
    static let tile = Color(light: 0xFFFFFF, dark: 0x1A1A19)
    /// Zvýrazněná dlaždice. Ve tmě o stupeň světlejší než běžná, ne inverzní.
    static let ink = Color(light: 0x1E1E1E, dark: 0x2B2B29)
    static let onInk = Color(light: 0xFFFFFF, dark: 0xF2F2F0)
    static let lime = Color(light: 0x9FCC5E, dark: 0xA6D466)
    /// Na limetce vždy tmavý text – bílá na ní nemá kontrast.
    static let onLime = Color(hex: 0x1E1E1E)
    static let pill = Color(light: 0xE4E4E0, dark: 0x262624)
}

extension Color {
    init(hex: UInt32) {
        self.init(.sRGB,
                  red: Double((hex >> 16) & 0xFF) / 255,
                  green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255)
    }

    init(light: UInt32, dark: UInt32) {
        self.init(UIColor { traits in
            let hex = traits.userInterfaceStyle == .dark ? dark : light
            return UIColor(red: CGFloat((hex >> 16) & 0xFF) / 255,
                           green: CGFloat((hex >> 8) & 0xFF) / 255,
                           blue: CGFloat(hex & 0xFF) / 255, alpha: 1)
        })
    }
}

enum TileStyle {
    case plain, ink, lime

    var fill: Color {
        switch self {
        case .plain: Palette.tile
        case .ink: Palette.ink
        case .lime: Palette.lime
        }
    }

    var foreground: Color {
        switch self {
        case .plain: .primary
        case .ink: Palette.onInk
        case .lime: Palette.onLime
        }
    }
}

extension View {
    /// Plná obsahová dlaždice. `.secondary` uvnitř se odvozuje od barvy dlaždice.
    func tile(_ style: TileStyle = .plain,
              padding: CGFloat = Design.tilePadding,
              radius: CGFloat = Design.tileRadius) -> some View {
        self
            .padding(padding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .foregroundStyle(style.foreground)
            .background(style.fill, in: RoundedRectangle(cornerRadius: radius, style: .continuous))
            .contentShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
    }

    /// Zoom přechod dlaždice → detail (iOS 18+), starší systémy mají standardní push.
    @ViewBuilder
    func zoomSource(id: String, in namespace: Namespace.ID) -> some View {
        if #available(iOS 18.0, *) {
            matchedTransitionSource(id: id, in: namespace)
        } else {
            self
        }
    }

    @ViewBuilder
    func zoomTransition(id: String, in namespace: Namespace.ID) -> some View {
        if #available(iOS 18.0, *) {
            navigationTransition(.zoom(sourceID: id, in: namespace))
        } else {
            self
        }
    }
}

/// Jemné promáčknutí dlaždice pod prstem, s pružinou; respektuje Omezit pohyb.
struct PressableCardStyle: ButtonStyle {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed && !reduceMotion ? 0.97 : 1)
            .opacity(configuration.isPressed && reduceMotion ? 0.7 : 1)
            .animation(.spring(response: 0.3, dampingFraction: 0.7), value: configuration.isPressed)
    }
}

/// Štítek: kategorie, filtr.
struct Pill: View {
    let text: String
    var style: TileStyle = .plain

    var body: some View {
        Text(text)
            .font(.caption.weight(.semibold))
            .lineLimit(1)
            .padding(.horizontal, 12)
            .padding(.vertical, 7)
            .foregroundStyle(style.foreground)
            .background(style == .plain ? Palette.pill : style.fill, in: Capsule())
    }
}

/// Velké číslo s popiskem pod ním. Popisek je podstatné jméno bez čísla ve větě.
struct StatTile: View {
    let value: String
    let label: String
    var style: TileStyle = .ink

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value)
                .font(.title.weight(.semibold))
                .monospacedDigit()
                .lineLimit(1)
                .minimumScaleFactor(0.6)
                .foregroundStyle(style == .ink ? Palette.lime : style.foreground)
            Text(label)
                .font(.caption)
                .lineLimit(1)
                .minimumScaleFactor(0.8)
        }
        .tile(style, padding: 14, radius: Design.smallRadius)
        .accessibilityElement(children: .combine)
    }
}

/// Pořadí jako „01“ – čísla dělají hierarchii místo fotek.
struct RankNumber: View {
    let rank: Int
    var font: Font = .title2

    var body: some View {
        Text(verbatim: String(format: "%02d", rank))
            .font(font.weight(.bold))
            .monospacedDigit()
            .accessibilityHidden(true)
    }
}

/// Malý údaj s ikonou: „11“ zdrojů, „4“ regiony.
struct MetaChip: View {
    let text: String
    let symbol: String

    var body: some View {
        Label(text, systemImage: symbol)
            .font(.caption.weight(.medium))
            .foregroundStyle(.secondary)
            .labelStyle(.titleAndIcon)
    }
}
