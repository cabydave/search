import SwiftUI

/// Značka: tři přihrádky seřazené podle váhy. Nahoře, největší a v limetce,
/// ta nejdůležitější – přesně to, co aplikace každé ráno dělá se světem.
///
/// Stejná geometrie na mřížce 1024 žije v `Tools/MakeIcon.swift`, takže ikona
/// na ploše, splash a uvítací obrazovka jsou jeden tvar, ne tři podobné.
enum MarkGeometry {
    /// x, y, šířka, výška na mřížce 1024; konce jsou půlkruhy.
    static let bars: [CGRect] = [
        CGRect(x: 205, y: 239, width: 614, height: 171),
        CGRect(x: 205, y: 461, width: 444, height: 137),
        CGRect(x: 205, y: 649, width: 290, height: 137),
    ]

    static var bounds: CGRect { bars.dropFirst().reduce(bars[0]) { $0.union($1) } }
}

struct Mark: View {
    /// 0…1 – přihrádky se vysunou zleva jedna po druhé (splash).
    var progress: CGFloat = 1
    var topColor: Color = Palette.lime
    var restColor: Color = .accentColor

    var body: some View {
        GeometryReader { geometry in
            let b = MarkGeometry.bounds
            let scale = min(geometry.size.width / b.width, geometry.size.height / b.height)
            ZStack(alignment: .topLeading) {
                ForEach(Array(MarkGeometry.bars.enumerated()), id: \.offset) { index, bar in
                    let grow = min(1, max(0, (progress - 0.2 * CGFloat(index)) / 0.6))
                    let height = bar.height * scale
                    Capsule()
                        .fill(index == 0 ? topColor : restColor)
                        .frame(width: height + (bar.width * scale - height) * grow, height: height)
                        .opacity(grow > 0 ? 1 : 0)
                        .offset(x: (bar.minX - b.minX) * scale, y: (bar.minY - b.minY) * scale)
                }
            }
            .frame(width: b.width * scale, height: b.height * scale, alignment: .topLeading)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .aspectRatio(MarkGeometry.bounds.width / MarkGeometry.bounds.height, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// Pracovní název – nahradí ho finální jméno aplikace.
struct Wordmark: View {
    var size: CGFloat = 28

    var body: some View {
        Text(verbatim: "Svět dnes")
            .font(.system(size: size, weight: .bold, design: .rounded))
            .accessibilityAddTraits(.isHeader)
    }
}

#Preview {
    VStack(spacing: 24) {
        Mark().frame(height: 120)
        Wordmark()
    }
}
