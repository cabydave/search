import SafariServices
import SwiftUI

struct EventDetailView: View {
    let event: WorldEvent
    @State private var openedURL: IdentifiableURL?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                header
                if let why = event.whyItMatters {
                    callout(why)
                }
                stats
                sources
                Group {
                    if event.aiSummary {
                        Text("Summarised by AI from the headlines and standfirsts of the articles below. Check the originals for details.",
                             comment: "Disclaimer under an AI-written summary")
                    } else {
                        Text("This summary is taken from one of the original articles.",
                             comment: "Disclaimer when no AI summary was available")
                    }
                }
                .font(.footnote)
                .foregroundStyle(.secondary)
                .padding(.horizontal, 4)
            }
            .padding(.horizontal, Design.screenPadding)
            .padding(.bottom, 32)
        }
        .background(Color(.systemGroupedBackground))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if let link = event.articles.first?.link {
                ToolbarItem(placement: .topBarTrailing) {
                    ShareLink(item: link, subject: Text(event.title), message: Text(event.summary))
                }
            }
        }
        .sheet(item: $openedURL) { item in
            SafariView(url: item.url)
                .ignoresSafeArea()
        }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 12) {
            CategoryLabel(category: event.category, location: event.location)
            Text(event.title)
                .font(.largeTitle.weight(.bold))
                .fixedSize(horizontal: false, vertical: true)
            Text(event.summary)
                .font(.title3)
                .lineSpacing(3)
                .foregroundStyle(.primary.opacity(0.9))
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(.horizontal, 4)
        .padding(.top, 8)
    }

    private func callout(_ text: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label {
                Text("Why it matters", comment: "Heading of the box explaining an event's significance")
            } icon: {
                Image(systemName: "lightbulb.fill")
            }
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(event.category.tint)
            Text(text)
                .font(.body)
                .fixedSize(horizontal: false, vertical: true)
        }
        .card(tint: event.category.tint)
    }

    /// Popisky jsou podstatná jména bez čísla ve větě, takže žádné skloňování.
    private var stats: some View {
        HStack(spacing: 10) {
            StatTile(value: event.sourceCount.formatted(),
                     label: String(localized: "Sources", comment: "Stat tile label under a count of news sources"))
            StatTile(value: event.regions.count.formatted(),
                     label: String(localized: "Regions", comment: "Stat tile label under a count of world regions"))
            StatTile(value: ReportDate.time(event.lastSeen),
                     label: String(localized: "Latest report", comment: "Stat tile label under the time of the newest article"))
        }
        .accessibilityElement(children: .combine)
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
                        Divider().padding(.leading, Design.cardPadding)
                    }
                    ArticleRow(article: article) {
                        if let url = article.link, ["http", "https"].contains(url.scheme?.lowercased() ?? "") {
                            openedURL = IdentifiableURL(url: url)
                        }
                    }
                }
            }
            .background(Color(.secondarySystemGroupedBackground),
                        in: RoundedRectangle(cornerRadius: Design.cardRadius, style: .continuous))
        }
    }
}

private struct StatTile: View {
    let value: String
    let label: String

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value)
                .font(.title2.weight(.bold))
                .fontDesign(.rounded)
                .monospacedDigit()
                .lineLimit(1)
                .minimumScaleFactor(0.7)
            Text(label)
                .font(.caption)
                .foregroundStyle(.secondary)
                .lineLimit(1)
                .minimumScaleFactor(0.8)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(.secondarySystemGroupedBackground),
                    in: RoundedRectangle(cornerRadius: 18, style: .continuous))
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
            .padding(.horizontal, Design.cardPadding)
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
