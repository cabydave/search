import SwiftUI

struct ArchiveView: View {
    @Environment(ReportStore.self) private var store

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("Archiv")
                .navigationDestination(for: ReportIndex.Entry.self) { ArchiveReportView(date: $0.date) }
                .task { await store.refreshIndex() }
        }
    }

    @ViewBuilder
    private var content: some View {
        if !store.index.isEmpty {
            List(store.index) { entry in
                NavigationLink(value: entry) {
                    ArchiveRow(entry: entry)
                }
            }
            .listStyle(.insetGrouped)
            .refreshable { await store.refreshIndex() }
        } else {
            switch store.indexPhase {
            case .failed(let message):
                ContentUnavailableView {
                    Label("Archiv není k dispozici", systemImage: "calendar.badge.exclamationmark")
                } description: {
                    Text(message)
                } actions: {
                    Button("Zkusit znovu") { Task { await store.refreshIndex() } }
                }
            case .loaded:
                ContentUnavailableView("Archiv je zatím prázdný", systemImage: "calendar")
            case .idle, .loading:
                ProgressView()
            }
        }
    }
}

private struct ArchiveRow: View {
    let entry: ReportIndex.Entry

    var body: some View {
        let parts = ReportDate.parts(entry.date)
        HStack(spacing: 14) {
            VStack(spacing: 0) {
                Text(parts?.month ?? "")
                    .font(.caption2.weight(.bold))
                    .foregroundStyle(.red)
                Text(parts?.day ?? entry.date)
                    .font(.title2.weight(.semibold))
                    .fontDesign(.rounded)
                    .monospacedDigit()
            }
            .frame(width: 48, height: 52)
            .background(Color(.tertiarySystemGroupedBackground),
                        in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 3) {
                Text(parts?.weekday ?? ReportDate.long(entry.date))
                    .font(.subheadline.weight(.semibold))
                if let top = entry.topTitle {
                    Text(top)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                }
            }
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text("\(ReportDate.long(entry.date)). \(entry.topTitle ?? "")"))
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
                    Label("Přehled nelze načíst", systemImage: "exclamationmark.triangle")
                } description: {
                    Text(errorMessage)
                } actions: {
                    Button("Zkusit znovu") { Task { await load() } }
                }
            } else {
                ProgressView()
            }
        }
        .navigationTitle(ReportDate.short(date))
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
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
