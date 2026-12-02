import SwiftUI

enum Design {
    static let cardRadius: CGFloat = 22
    static let screenPadding: CGFloat = 16
    static let cardPadding: CGFloat = 18
}

extension View {
    /// Obsahová karta v duchu Apple News / Počasí: plná plocha na šedém pozadí, ne sklo.
    func card(tint: Color? = nil) -> some View {
        modifier(CardModifier(tint: tint))
    }

    /// Zoom přechod karta → detail (iOS 18+), starší systémy mají standardní push.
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

private struct CardModifier: ViewModifier {
    let tint: Color?

    func body(content: Content) -> some View {
        content
            .padding(Design.cardPadding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background {
                let shape = RoundedRectangle(cornerRadius: Design.cardRadius, style: .continuous)
                ZStack {
                    shape.fill(Color(.secondarySystemGroupedBackground))
                    if let tint {
                        shape.fill(
                            LinearGradient(colors: [tint.opacity(0.22), tint.opacity(0.04)],
                                           startPoint: .topLeading, endPoint: .bottomTrailing)
                        )
                    }
                }
            }
            .contentShape(RoundedRectangle(cornerRadius: Design.cardRadius, style: .continuous))
    }
}

/// Jemné promáčknutí karty pod prstem, s pružinou; respektuje Omezit pohyb.
struct PressableCardStyle: ButtonStyle {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed && !reduceMotion ? 0.97 : 1)
            .opacity(configuration.isPressed && reduceMotion ? 0.7 : 1)
            .animation(.spring(response: 0.3, dampingFraction: 0.7), value: configuration.isPressed)
    }
}

/// Malý štítek s ikonou: „11 zdrojů“, „4 regiony“.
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
