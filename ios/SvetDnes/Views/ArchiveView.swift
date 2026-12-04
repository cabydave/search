import SwiftUI

struct ArchiveView: View {
    @Environment(ReportStore.self) private var store

    var body: some View {
        NavigationStack {
            content
                .navigationTitle(Text("Archive", comment: "Title of the archive tab"))
                .background(Palette.canvas)
                .navigationDestination(for: ReportIndex.Entry.self) { ArchiveReportView(date: $0.date) }
                .task { await store.refreshIndex() }
        }
    }

    @ViewBuilder
    private var content: some View {
        if !store.index.isEmpty {
            ScrollView {
                LazyVStack(spacing: Design.gap) {
                    ForEach(store.index) { entry in
                        NavigationLink(value: entry) {
                            ArchiveTile(entry: entry)
                        }
                        .buttonStyle(PressableCardStyle())
                    }
                }
                .padding(.horizontal, Design.screenPadding)
                .padding(.vertical, 8)
            }
            .refreshable { await store.refreshIndex() }
        } else {
            switch store.indexPhase {
            case .failed(let message):
                ContentUnavailableView {
                    Label {
                        Text("Archive unavailable", comment: "Empty state title when the archive can't load")
                    } icon: {
                        Image(systemName: "calendar.badge.exclamationmark")
                    }
                } description: {
                    Text(message)
                } actions: {
                    Button { Task { await store.refreshIndex() } } label: {
                        Text("Try Again", comment: "Button that retries loading")
                    }
                }
            case .loaded:
                ContentUnavailableView {
                    Label {
                        Text("The archive is empty", comment: "Empty state when there are no past reports")
                    } icon: {
                        Image(systemName: "calendar")
                    }
                }
            case .idle, .loading:
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
    }
}

/// Den v archivu: kalendářní dlaždička vlevo, hlavní událost dne vpravo.
private struct ArchiveTile: View {
    let entry: ReportIndex.Entry

    var body: some View {
        let parts = ReportDate.parts(entry.date)
        HStack(spacing: 14) {
            VStack(spacing: 0) {
                Text(parts?.month ?? "")
                    .font(.caption2.weight(.bold))
                    .foregroundStyle(Palette.lime)
                Text(parts?.day ?? entry.date)
                    .font(.title2.weight(.semibold))
                    .monospacedDigit()
                    .foregroundStyle(Palette.onInk)
            }
            .frame(width: 54, height: 58)
            .background(Palette.ink, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
            .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 3) {
                Text(parts?.weekday ?? ReportDate.long(entry.date))
                    .font(.subheadline.weight(.semibold))
                if let top = entry.topTitle {
                    Text(top)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                        .multilineTextAlignment(.leading)
                }
            }
            Spacer(minLength: 0)
            Image(systemName: "chevron.right")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.tertiary)
                .accessibilityHidden(true)
        }
        .tile(padding: 12, radius: Design.smallRadius)
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text(verbatim: "\(ReportDate.long(entry.date)). \(entry.topTitle ?? "")"))
    }
}

struct ArchiveReportView: View {
    let date: String
    @Environment(ReportStore.self) private var store
    @State private var report: DailyReport?
    @State private var errorMessage: String?

    var body: some View {
        Group {
            if let report {
                ReportFeed(report: report)
            } else if let errorMessage {
                ContentUnavailableView {
                    Label {
                        Text("Couldn't load this briefing", comment: "Error title for a past report")
                    } icon: {
                        Image(systemName: "exclamationmark.triangle")
                    }
                } description: {
                    Text(errorMessage)
                } actions: {
                    Button { Task { await load() } } label: {
                        Text("Try Again", comment: "Button that retries loading")
                    }
                }
            } else {
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .background(Palette.canvas)
        .navigationTitle(Text(verbatim: ReportDate.short(date)))
        .navigationBarTitleDisplayMode(.inline)
        .task(id: store.language) { await load() }
    }

    private func load() async {
        errorMessage = nil
        do {
            report = try await store.report(for: date)
        } catch {
            errorMessage = ReportStore.message(for: error)
        }
    }
}
