import SwiftUI

struct TodayView: View {
    @Environment(ReportStore.self) private var store

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("Svět dnes")
                .background(Color(.systemGroupedBackground))
        }
    }

    @ViewBuilder
    private var content: some View {
        if let report = store.latest {
            ReportFeed(report: report, notice: notice(for: report))
                .refreshable { await store.refreshLatest() }
        } else if case .failed(let message) = store.latestPhase {
            ContentUnavailableView {
                Label("Přehled není k dispozici", systemImage: "wifi.exclamationmark")
            } description: {
                Text(message)
            } actions: {
                Button("Zkusit znovu") { Task { await store.refreshLatest() } }
                    .buttonStyle(.borderedProminent)
            }
        } else {
            ProgressView("Načítám přehled…")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func notice(for report: DailyReport) -> String? {
        if case .failed(let message) = store.latestPhase {
            return "\(message) Zobrazuji uloženou verzi."
        }
        if !store.isShowingToday {
            return "Dnešní přehled vzniká každé ráno kolem 6:00. Zatím zobrazuji poslední hotový."
        }
        return nil
    }
}

/// Feed jednoho dne – sdílí ho Dnes i Archiv.
struct ReportFeed: View {
    let report: DailyReport
    var notice: String? = nil
    @Namespace private var zoom

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 12) {
                header
                    .padding(.horizontal, 4)
                    .padding(.bottom, 4)

                if let notice {
                    Label(notice, systemImage: "clock.arrow.circlepath")
                        .font(.footnote)
                        .foregroundStyle(.orange)
                        .card(tint: .orange)
                }

                if let top = report.events.first {
                    link(to: top) { HeroCard(event: top) }
                }

                if report.events.count > 1 {
                    Text("Další události")
                        .font(.title3.weight(.bold))
                        .padding(.top, 14)
                        .padding(.horizontal, 4)
                    ForEach(report.events.dropFirst()) { event in
                        link(to: event) { EventCard(event: event) }
                    }
                }

                Text(footer)
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity)
                    .multilineTextAlignment(.center)
                    .padding(.vertical, 20)
            }
            .padding(.horizontal, Design.screenPadding)
        }
        .background(Color(.systemGroupedBackground))
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(ReportDate.long(report.date).uppercased())
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.secondary)
                .kerning(0.4)
            if let overview = report.overview {
                Text(overview)
                    .font(.title3)
                    .foregroundStyle(.primary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func link<CardContent: View>(to event: WorldEvent,
                                         @ViewBuilder label: () -> CardContent) -> some View {
        NavigationLink {
            EventDetailView(event: event)
                .zoomTransition(id: event.id, in: zoom)
        } label: {
            label()
                .zoomSource(id: event.id, in: zoom)
        }
        .buttonStyle(PressableCardStyle())
    }

    private var footer: String {
        "Podle \(Czech.count(report.stats.sources, "zdroje", "zdrojů", "zdrojů")) a "
            + "\(Czech.count(report.stats.articles, "článku", "článků", "článků")) · "
            + "vygenerováno \(ReportDate.time(report.generatedAt))"
    }
}

private struct HeroCard: View {
    let event: WorldEvent

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("HLAVNÍ UDÁLOST DNE")
                    .font(.caption.weight(.bold))
                    .kerning(0.5)
                    .foregroundStyle(event.category.tint)
                Spacer()
                Image(systemName: event.category.symbol)
                    .font(.title2)
                    .foregroundStyle(event.category.tint)
                    .accessibilityHidden(true)
            }
            Text(event.title)
                .font(.title2.weight(.bold))
                .foregroundStyle(.primary)
                .fixedSize(horizontal: false, vertical: true)
            Text(event.summary)
                .font(.body)
                .foregroundStyle(.secondary)
                .lineLimit(5)
            CoverageRow(event: event)
                .padding(.top, 2)
        }
        .multilineTextAlignment(.leading)
        .card(tint: event.category.tint)
        .accessibilityElement(children: .combine)
    }
}

private struct EventCard: View {
    let event: WorldEvent

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 14) {
            Text("\(event.rank)")
                .font(.title.weight(.bold))
                .fontDesign(.rounded)
                .monospacedDigit()
                .foregroundStyle(event.category.tint)
                .frame(minWidth: 30, alignment: .leading)
                .accessibilityLabel("\(event.rank). místo")

            VStack(alignment: .leading, spacing: 6) {
                CategoryLabel(category: event.category, location: event.location)
                Text(event.title)
                    .font(.headline)
                    .foregroundStyle(.primary)
                    .fixedSize(horizontal: false, vertical: true)
                Text(event.summary)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
                CoverageRow(event: event)
                    .padding(.top, 2)
            }
        }
        .multilineTextAlignment(.leading)
        .card()
        .accessibilityElement(children: .combine)
    }
}

struct CoverageRow: View {
    let event: WorldEvent

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 14) { chips }
            VStack(alignment: .leading, spacing: 4) { chips }
        }
    }

    @ViewBuilder
    private var chips: some View {
        MetaChip(text: Czech.count(event.sourceCount, "zdroj", "zdroje", "zdrojů"), symbol: "newspaper")
        MetaChip(text: Czech.count(event.regions.count, "region", "regiony", "regionů"), symbol: "globe")
        MetaChip(text: ReportDate.relative(event.lastSeen), symbol: "clock")
    }
}

struct CategoryLabel: View {
    let category: EventCategory
    var location: String? = nil

    var body: some View {
        HStack(spacing: 6) {
            Text(category.title.uppercased())
                .foregroundStyle(category.tint)
                .kerning(0.3)
            if let location {
                Text("·").foregroundStyle(.tertiary)
                Text(location).foregroundStyle(.secondary)
            }
        }
        .font(.caption.weight(.bold))
        .lineLimit(1)
    }
}

extension EventCategory {
    var title: String {
        switch self {
        case .konflikt: "Konflikty"
        case .politika: "Politika"
        case .ekonomika: "Ekonomika"
        case .katastrofa: "Neštěstí"
        case .zdravi: "Zdraví"
        case .veda: "Věda a technologie"
        case .klima: "Klima a příroda"
        case .pravo: "Právo"
        case .spolecnost: "Společnost"
        case .ostatni: "Ostatní"
        }
    }

    var symbol: String {
        switch self {
        case .konflikt: "shield.lefthalf.filled"
        case .politika: "building.columns.fill"
        case .ekonomika: "chart.line.uptrend.xyaxis"
        case .katastrofa: "exclamationmark.triangle.fill"
        case .zdravi: "cross.case.fill"
        case .veda: "atom"
        case .klima: "leaf.fill"
        case .pravo: "scalemass.fill"
        case .spolecnost: "person.3.fill"
        case .ostatni: "circle.grid.2x2.fill"
        }
    }

    var tint: Color {
        switch self {
        case .konflikt: .red
        case .politika: .indigo
        case .ekonomika: .green
        case .katastrofa: .orange
        case .zdravi: .pink
        case .veda: .teal
        case .klima: .mint
        case .pravo: .brown
        case .spolecnost: .purple
        case .ostatni: .gray
        }
    }
}

// MARK: - Design system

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
