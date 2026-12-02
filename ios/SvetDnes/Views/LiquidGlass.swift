import SwiftUI

/// Liquid Glass na iOS 26, poctivá náhrada na iOS 17–18.
///
/// Pravidlo: sklo patří jen na plovoucí ovládací vrstvu (tlačítka, lišty),
/// nikdy na obsahové karty – tam by se z něj stala dekorace. Nikdy neobalovat
/// sklem kontejner s tlačítky, materiál nad nimi sežere dotyky.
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
