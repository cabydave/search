import SwiftUI

/// Liquid Glass na iOS 26, poctivá náhrada na iOS 17–18.
///
/// Pravidlo: sklo patří jen na plovoucí ovládací vrstvu (tlačítka, lišty),
/// nikdy na obsahové dlaždice – tam by se z něj stala dekorace a text by
/// nešel číst. Lištu záložek a toolbar dostává sklo od systému samo.
extension View {
    /// Hlavní výzva k akci – tónované interaktivní sklo.
    @ViewBuilder
    func glassCallToAction<S: Shape>(in shape: S, tint: Color) -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(.regular.tint(tint).interactive(), in: shape)
        } else {
            self.background(tint, in: shape)
        }
    }

    /// Plovoucí tlačítko nad obsahem (např. „Další“ v detailu).
    @ViewBuilder
    func glassButton<S: Shape>(in shape: S) -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(.regular.interactive(), in: shape)
        } else {
            self.background(.regularMaterial, in: shape)
                .overlay(shape.stroke(.primary.opacity(0.08), lineWidth: 1))
                .shadow(color: .black.opacity(0.12), radius: 12, y: 6)
        }
    }

    /// Plovoucí neinteraktivní plocha (štítek nad obsahem).
    @ViewBuilder
    func glassSurface<S: Shape>(in shape: S) -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(.regular, in: shape)
        } else {
            self.background(.regularMaterial, in: shape)
        }
    }
}
