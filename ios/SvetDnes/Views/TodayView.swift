import SwiftUI

struct TodayView: View {
    @Environment(ReportStore.self) private var store
    @State private var debugEvent: WorldEvent?

    var body: some View {
        NavigationStack {
            content
                .navigationTitle(Text(verbatim: "Svět dnes"))
                .background(Color(.systemGroupedBackground))
                .navigationDestination(item: $debugEvent) { EventDetailView(event: $0) }
                .onChange(of: store.latest?.date, initial: true) { _, _ in
                    if LaunchOptions.openTopEvent, debugEvent == nil {
                        debugEvent = store.latest?.events.first
                    }
                }
        }
    }

    @ViewBuilder
    private var content: some View {
        if let report = store.latest {
            ReportFeed(report: report, notices: notices)
                .refreshable { await store.refreshLatest() }
        } else if case .failed(let message) = store.latestPhase {
            ContentUnavailableView {
                Label {
                    Text("Briefing unavailable", comment: "Empty state title when today's report can't be shown")
                } icon: {
                    Image(systemName: "wifi.exclamationmark")
                }
            } description: {
                Text(message)
            } actions: {
                Button { Task { await store.refreshLatest() } } label: {
                    Text("Try Again", comment: "Button that retries loading")
                }
                .buttonStyle(.borderedProminent)
            }
        } else {
            ProgressView {
                Text("Loading the briefing…", comment: "Shown while the first report loads")
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private var notices: [String] {
        var result: [String] = []
        if case .failed(let message) = store.latestPhase {
            result.append(message + " " + String(localized: "Showing the saved copy.",
                                                  comment: "Appended to an error when cached data is shown"))
        }
        if !store.isShowingToday {
            result.append(String(localized: "Today's briefing is ready around 6 a.m. Central European Time. Until then, this is the latest one.",
                                 comment: "Notice when the newest report is from a previous day"))
        }
        if store.isMissingTranslation {
            result.append(String(localized: "This briefing isn't available in your language yet. Showing English.",
                                 comment: "Notice when no translation exists for the chosen news language"))
        }
        return result
    }
}

/// Feed jednoho dne – sdílí ho Dnes i Archiv.
struct ReportFeed: View {
    let report: DailyReport
    var notices: [String] = []
    @Namespace private var zoom

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 12) {
                header
                    .padding(.horizontal, 4)
                    .padding(.bottom, 4)

                ForEach(notices, id: \.self) { notice in
                    Label(notice, systemImage: "info.circle")
                        .font(.footnote)
                        .foregroundStyle(.orange)
                        .card(tint: .orange)
                }

                if let top = report.events.first {
                    link(to: top) { HeroCard(event: top) }
                }

                if report.events.count > 1 {
                    Text("More stories", comment: "Section heading above events 2-10")
                        .font(.title3.weight(.bold))
                        .padding(.top, 14)
                        .padding(.horizontal, 4)
                    ForEach(report.events.dropFirst()) { event in
                        link(to: event) { EventCard(event: event) }
                    }
                }

                footer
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

    private var footer: some View {
        VStack(spacing: 4) {
            Text("Sources: \(report.stats.sources) · Articles: \(report.stats.articles)",
                 comment: "Footer of the daily feed; both values are counts")
            Text("Generated at \(ReportDate.time(report.generatedAt))",
                 comment: "Footer of the daily feed; the value is a time of day")
        }
    }
}

private struct HeroCard: View {
    let event: WorldEvent

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("TOP STORY", comment: "Label above the most significant event of the day; shown in capitals")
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
            Text(event.rank, format: .number)
                .font(.title.weight(.bold))
                .fontDesign(.rounded)
                .monospacedDigit()
                .foregroundStyle(event.category.tint)
                .frame(minWidth: 30, alignment: .leading)
                .accessibilityHidden(true)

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

/// Bez čísel uvnitř vět: „📰 10 · 🌐 5“ – žádné skloňování v 30 jazycích.
struct CoverageRow: View {
    let event: WorldEvent

    var body: some View {
        HStack(spacing: 14) {
            MetaChip(text: event.sourceCount.formatted(), symbol: "newspaper")
            MetaChip(text: event.regions.count.formatted(), symbol: "globe")
            MetaChip(text: ReportDate.relative(event.lastSeen), symbol: "clock")
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(event.coverageText)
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
                Text(verbatim: "·").foregroundStyle(.tertiary)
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
        case .konflikt: String(localized: "Conflict", comment: "News category")
        case .politika: String(localized: "Politics", comment: "News category")
        case .ekonomika: String(localized: "Economy", comment: "News category")
        case .katastrofa: String(localized: "Disasters", comment: "News category: accidents and natural disasters")
        case .zdravi: String(localized: "Health", comment: "News category")
        case .veda: String(localized: "Science & Tech", comment: "News category")
        case .klima: String(localized: "Climate", comment: "News category: climate and nature")
        case .pravo: String(localized: "Justice", comment: "News category: courts, crime and law")
        case .spolecnost: String(localized: "Society", comment: "News category")
        case .ostatni: String(localized: "Other", comment: "News category for everything else")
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
