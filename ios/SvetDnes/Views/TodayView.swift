import SwiftUI

struct TodayView: View {
    @Environment(ReportStore.self) private var store
    @State private var debugEvent: WorldEvent?

    var body: some View {
        NavigationStack {
            content
                .navigationTitle(Text("Today", comment: "Tab bar item"))
                .background(Palette.canvas)
                .navigationDestination(item: $debugEvent) { event in
                    EventDetailView(event: event, upNext: (store.latest?.events ?? []).after(event))
                }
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

extension Array where Element == WorldEvent {
    /// Události za danou – fronta pro tlačítko „Další“ v detailu.
    func after(_ event: WorldEvent) -> [WorldEvent] {
        guard let index = firstIndex(where: { $0.id == event.id }) else { return [] }
        return Array(self[index...].dropFirst())
    }
}

/// Bento jednoho dne – sdílí ho Dnes i Archiv. Největší dlaždice = nejvýznamnější
/// událost, čísla a metriky místo fotek.
struct ReportFeed: View {
    let report: DailyReport
    var notices: [String] = []
    @State private var filter: EventCategory?
    @Namespace private var zoom

    private var events: [WorldEvent] {
        guard let filter else { return report.events }
        return report.events.filter { $0.category == filter }
    }

    /// Jen kategorie, které v tomhle vydání opravdu jsou, v pořadí prvního výskytu.
    private var categories: [EventCategory] {
        var seen = Set<EventCategory>()
        return report.events.map(\.category).filter { seen.insert($0).inserted }
    }

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: Design.gap) {
                header
                    .padding(.horizontal, 4)
                    .padding(.bottom, 4)

                if categories.count > 1 {
                    filterBar
                }

                ForEach(notices, id: \.self) { notice in
                    Label {
                        Text(notice)
                    } icon: {
                        Image(systemName: "info.circle.fill").foregroundStyle(.orange)
                    }
                    .font(.footnote)
                    .tile(padding: 14, radius: Design.smallRadius)
                }

                if let top = events.first {
                    link(to: top) { HeroTile(event: top) }
                }

                if filter == nil {
                    HStack(spacing: Design.gap) {
                        StatTile(value: report.events.count.formatted(),
                                 label: String(localized: "Stories", comment: "Stat tile label under the number of events in today's briefing"),
                                 style: .lime)
                        StatTile(value: report.stats.sources.formatted(),
                                 label: String(localized: "Sources", comment: "Stat tile label under a count of news sources"))
                    }
                }

                ForEach(events.dropFirst()) { event in
                    link(to: event) { EventTile(event: event) }
                }

                footer
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity)
                    .multilineTextAlignment(.center)
                    .padding(.vertical, 20)
            }
            .padding(.horizontal, Design.screenPadding)
            .animation(.snappy, value: filter)
        }
        .background(Palette.canvas)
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
            if report.events.contains(where: \.aiSummary) {
                // Označení obsahu od AI přímo u textu, ne až v detailu.
                Label {
                    Text("Summarised and translated by AI", comment: "Label under the daily overview marking AI-generated text")
                } icon: {
                    Image(systemName: "sparkles")
                }
                .font(.caption.weight(.medium))
                .foregroundStyle(.secondary)
            }
        }
    }

    private var filterBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                filterButton(nil, title: String(localized: "All", comment: "Filter pill showing events of every category"))
                ForEach(categories, id: \.self) { category in
                    filterButton(category, title: category.title)
                }
            }
            .padding(.horizontal, Design.screenPadding)
        }
        .padding(.horizontal, -Design.screenPadding)
    }

    private func filterButton(_ category: EventCategory?, title: String) -> some View {
        let selected = filter == category
        return Button {
            filter = category
        } label: {
            Pill(text: title, style: selected ? .ink : .plain)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    private func link<TileContent: View>(to event: WorldEvent,
                                         @ViewBuilder label: () -> TileContent) -> some View {
        NavigationLink {
            EventDetailView(event: event, upNext: events.after(event))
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

private struct HeroTile: View {
    let event: WorldEvent

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .center) {
                Pill(text: event.category.title, style: .lime)
                Spacer()
                RankNumber(rank: event.rank, font: .largeTitle)
                    .foregroundStyle(Palette.lime)
            }
            Text("TOP STORY", comment: "Label above the most significant event of the day; shown in capitals")
                .font(.caption.weight(.bold))
                .kerning(0.5)
                .foregroundStyle(.secondary)
            Text(event.title)
                .font(.title2.weight(.bold))
                .fixedSize(horizontal: false, vertical: true)
            if !event.summary.isEmpty {
                Text(event.summary)
                    .font(.body)
                    .foregroundStyle(.secondary)
                    .lineLimit(4)
                    .fixedSize(horizontal: false, vertical: true)
            }
            CoverageRow(event: event)
                .padding(.top, 2)
        }
        .multilineTextAlignment(.leading)
        .tile(.ink, padding: 20)
        .accessibilityElement(children: .combine)
    }
}

private struct EventTile: View {
    let event: WorldEvent

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 14) {
            RankNumber(rank: event.rank)
                .frame(minWidth: 34, alignment: .leading)

            VStack(alignment: .leading, spacing: 6) {
                CategoryLabel(category: event.category, location: event.location)
                Text(event.title)
                    .font(.headline)
                    .fixedSize(horizontal: false, vertical: true)
                if !event.summary.isEmpty {
                    Text(event.summary)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                        .fixedSize(horizontal: false, vertical: true)
                }
                CoverageRow(event: event)
                    .padding(.top, 2)
            }
        }
        .multilineTextAlignment(.leading)
        .tile(radius: Design.smallRadius)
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
                .kerning(0.3)
            if let location {
                Text(verbatim: "·").foregroundStyle(.tertiary)
                Text(location)
            }
        }
        .font(.caption.weight(.bold))
        .foregroundStyle(.secondary)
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
}
