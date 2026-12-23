import SafariServices
import SwiftUI

struct EventDetailView: View {
    let event: WorldEvent
    /// Zbytek vydání za touto událostí – plovoucí tlačítko „Další“.
    var upNext: [WorldEvent] = []
    @State private var openedURL: IdentifiableURL?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Design.gap) {
                hero
                if !event.summary.isEmpty {
                    Text(event.summary)
                        .font(.body)
                        .lineSpacing(3)
                        .fixedSize(horizontal: false, vertical: true)
                        .tile(radius: Design.smallRadius)
                }
                if let why = event.whyItMatters {
                    callout(why)
                }
                stats
                sources
                    .padding(.top, 8)
                Group {
                    if event.aiSummary {
                        Text("Summarised by AI from the headlines and standfirsts of the articles below. Check the originals for details.",
                             comment: "Disclaimer under an AI-written summary")
                    } else {
                        Text("No summary is available for this story. Read the original articles above.",
                             comment: "Note shown when an event has only a headline and source links")
                    }
                }
                .font(.footnote)
                .foregroundStyle(.secondary)
                .padding(.horizontal, 4)
                .padding(.top, 4)
            }
            .padding(.horizontal, Design.screenPadding)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .background(Palette.canvas)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if let link = event.articles.first?.link {
                ToolbarItem(placement: .topBarTrailing) {
                    ShareLink(item: link, subject: Text(event.title), message: Text(event.summary.isEmpty ? event.title : event.summary))
                }
            }
        }
        .safeAreaInset(edge: .bottom) {
            if let next = upNext.first {
                nextButton(next)
            }
        }
        .sheet(item: $openedURL) { item in
            SafariView(url: item.url)
                .ignoresSafeArea()
        }
    }

    private var hero: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .center) {
                Pill(text: event.category.title, style: .lime)
                Spacer()
                RankNumber(rank: event.rank, font: .largeTitle)
                    .foregroundStyle(Palette.lime)
            }
            Text(event.title)
                .font(.title.weight(.bold))
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
            if let location = event.location {
                Label(location, systemImage: "mappin.and.ellipse")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
        }
        .tile(.ink, padding: 20)
    }

    private func callout(_ text: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label {
                Text("Why it matters", comment: "Heading of the box explaining an event's significance")
            } icon: {
                Image(systemName: "lightbulb.fill")
            }
            .font(.subheadline.weight(.semibold))
            Text(text)
                .font(.body)
                .fixedSize(horizontal: false, vertical: true)
        }
        .tile(.lime, radius: Design.smallRadius)
    }

    /// Popisky jsou podstatná jména bez čísla ve větě, takže žádné skloňování.
    private var stats: some View {
        HStack(spacing: Design.gap) {
            StatTile(value: event.sourceCount.formatted(),
                     label: String(localized: "Sources", comment: "Stat tile label under a count of news sources"))
            StatTile(value: event.regions.count.formatted(),
                     label: String(localized: "Regions", comment: "Stat tile label under a count of world regions"))
            StatTile(value: ReportDate.time(event.lastSeen),
                     label: String(localized: "Latest report", comment: "Stat tile label under the time of the newest article"))
        }
    }

    private var sources: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text("Sources", comment: "Heading of the list of original articles")
                    .font(.title3.weight(.bold))
                Spacer()
                Text(event.regions.map(\.title).joined(separator: " · "))
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
            .padding(.horizontal, 4)

            VStack(spacing: 0) {
                ForEach(Array(event.articles.enumerated()), id: \.element.id) { index, article in
                    if index > 0 {
                        Divider().padding(.leading, Design.tilePadding)
                    }
                    ArticleRow(article: article) {
                        if let url = article.link, ["http", "https"].contains(url.scheme?.lowercased() ?? "") {
                            openedURL = IdentifiableURL(url: url)
                        }
                    }
                }
            }
            .background(Palette.tile, in: RoundedRectangle(cornerRadius: Design.smallRadius, style: .continuous))
        }
    }

    /// Plovoucí skleněné tlačítko na další událost – jediné sklo nad obsahem.
    private func nextButton(_ next: WorldEvent) -> some View {
        NavigationLink {
            EventDetailView(event: next, upNext: Array(upNext.dropFirst()))
        } label: {
            HStack(spacing: 10) {
                Text("Next", comment: "Floating button that opens the next event of the briefing")
                    .font(.subheadline.weight(.semibold))
                Text(verbatim: "\(String(format: "%02d", next.rank)) · \(next.category.title)")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                Image(systemName: "arrow.right")
                    .font(.subheadline.weight(.semibold))
                    .accessibilityHidden(true)
            }
            .foregroundStyle(.primary)
            .padding(.horizontal, 22)
            .frame(minHeight: 50)
            .glassButton(in: Capsule())
        }
        .buttonStyle(PressableCardStyle())
        .padding(.bottom, 8)
        .accessibilityLabel(Text(verbatim: "\(String(localized: "Next", comment: "Floating button that opens the next event of the briefing")): \(next.title)"))
    }
}

private struct ArticleRow: View {
    let article: SourceArticle
    let open: () -> Void

    var body: some View {
        Button(action: open) {
            HStack(alignment: .top, spacing: 12) {
                VStack(alignment: .leading, spacing: 4) {
                    HStack(spacing: 6) {
                        Text(article.source)
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(.secondary)
                        if let published = article.publishedAt {
                            Text(verbatim: "· \(ReportDate.relative(published))")
                                .font(.caption)
                                .foregroundStyle(.tertiary)
                        }
                    }
                    Text(article.title)
                        .font(.subheadline)
                        .foregroundStyle(.primary)
                        .multilineTextAlignment(.leading)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                Image(systemName: "arrow.up.right")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.tertiary)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, Design.tilePadding)
            .padding(.vertical, 14)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(article.link == nil)
        .accessibilityHint(Text("Opens the article", comment: "VoiceOver hint on a source article row"))
    }
}

struct IdentifiableURL: Identifiable {
    let url: URL
    var id: String { url.absoluteString }
}

struct SafariView: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(context: Context) -> SFSafariViewController {
        SFSafariViewController(url: url)
    }

    func updateUIViewController(_ controller: SFSafariViewController, context: Context) {}
}

extension WorldEvent {
    /// Pro VoiceOver: čísla za dvojtečkou, žádné skloňování.
    var coverageText: String {
        String(localized: "Sources: \(sourceCount), regions: \(regions.count), latest \(ReportDate.relative(lastSeen))",
               comment: "VoiceOver description of an event's coverage; counts and a relative time")
    }
}
