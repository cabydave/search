import SwiftUI

/// Značka aplikace: kruh je svět, tečka na jeho okraji je dnešek – ranní
/// slunce nad obzorem, ve chvíli, kdy vzniká přehled. Tečku od kruhu odděluje
/// záměrná mezera, takže sedí *na* světě, ne v něm.
///
/// Stejná geometrie na mřížce 1024 žije v `Tools/MakeIcon.swift`, takže ikona
/// na ploše, splash a uvítací obrazovka jsou jeden tvar, ne tři podobné.
enum MarkGeometry {
    static let center = CGPoint(x: 512, y: 548)
    static let radius: CGFloat = 300
    static let thickness: CGFloat = 92
    /// Tečka sedí na kruhu 45° vpravo nahoře (y roste dolů).
    static let dotAngle: Double = -45
    static let dotRadius: CGFloat = 88
    static let gap: CGFloat = 30

    /// Úhel od tečky ke středu zakulaceného konce čáry tak, aby mezi okrajem
    /// tečky a koncem čáry zůstala přesně `gap` (tětiva = poloměr tečky +
    /// mezera + polovina tloušťky čáry).
    static var halfCutDegrees: Double {
        let chord = dotRadius + gap + thickness / 2
        return 2 * asin(min(1, chord / (2 * radius))) * 180 / .pi
    }

    static var dotCenter: CGPoint {
        let a = dotAngle * .pi / 180
        return CGPoint(x: center.x + radius * cos(a), y: center.y + radius * sin(a))
    }

    /// Vlastní hranice značky včetně tloušťky čáry a tečky.
    static var bounds: CGRect {
        let ring = CGRect(x: center.x - radius - thickness / 2, y: center.y - radius - thickness / 2,
                          width: 2 * radius + thickness, height: 2 * radius + thickness)
        let dot = CGRect(x: dotCenter.x - dotRadius, y: dotCenter.y - dotRadius,
                         width: 2 * dotRadius, height: 2 * dotRadius)
        return ring.union(dot)
    }

    static func transform(in rect: CGRect) -> (scale: CGFloat, offset: CGSize) {
        let b = bounds
        let scale = min(rect.width / b.width, rect.height / b.height)
        return (scale, CGSize(width: rect.midX - (b.minX + b.width / 2) * scale,
                              height: rect.midY - (b.minY + b.height / 2) * scale))
    }
}

/// Kruh bez tečky, kreslený od tečky po směru hodinových ručiček, aby ho šlo
/// postupně „dotáhnout“ a výřez kolem tečky zůstal na začátku i na konci.
private struct MarkRing: Shape {
    func path(in rect: CGRect) -> Path {
        let (scale, offset) = MarkGeometry.transform(in: rect)
        let c = CGPoint(x: MarkGeometry.center.x * scale + offset.width,
                        y: MarkGeometry.center.y * scale + offset.height)
        let r = MarkGeometry.radius * scale
        let half = MarkGeometry.halfCutDegrees
        var path = Path()
        path.addArc(center: c, radius: r,
                    startAngle: .degrees(MarkGeometry.dotAngle + half),
                    endAngle: .degrees(MarkGeometry.dotAngle + 360 - half),
                    clockwise: false)
        return path
    }
}

struct Mark: View {
    var progress: CGFloat = 1
    var dotProgress: CGFloat = 1
    var ringColor: Color = .primary
    var dotColor: Color = .accentColor

    var body: some View {
        GeometryReader { geometry in
            let rect = CGRect(origin: .zero, size: geometry.size)
            let (scale, offset) = MarkGeometry.transform(in: rect)
            let dot = MarkGeometry.dotCenter
            let radius = MarkGeometry.dotRadius * scale

            ZStack {
                MarkRing()
                    .trim(from: 0, to: progress)
                    .stroke(ringColor, style: StrokeStyle(lineWidth: MarkGeometry.thickness * scale, lineCap: .round))
                Circle()
                    .fill(dotColor)
                    .frame(width: radius * 2, height: radius * 2)
                    .scaleEffect(dotProgress)
                    .position(x: dot.x * scale + offset.width, y: dot.y * scale + offset.height)
            }
        }
        .aspectRatio(MarkGeometry.bounds.width / MarkGeometry.bounds.height, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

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
