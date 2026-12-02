import SwiftUI
import UniformTypeIdentifiers

private let wine = Color(red: 0.23, green: 0.065, blue: 0.12)
private let brass = Color(red: 0.84, green: 0.72, blue: 0.49)
private let paper = Color(red: 0.98, green: 0.96, blue: 0.92)
private let ink = Color(red: 0.16, green: 0.11, blue: 0.12)

private func detector(_ request: [String: Any]) throws -> [String: Any] {
    let worker = Process()
    worker.executableURL = Bundle.main.resourceURL!.appendingPathComponent("detector/detector")
    let input = Pipe(), output = Pipe()
    worker.standardInput = input
    worker.standardOutput = output
    let data = try JSONSerialization.data(withJSONObject: request)
    try worker.run()
    try input.fileHandleForWriting.write(contentsOf: data)
    try input.fileHandleForWriting.close()
    let response = output.fileHandleForReading.readDataToEndOfFile()
    worker.waitUntilExit()
    let result = (try JSONSerialization.jsonObject(with: response)) as? [String: Any] ?? [:]
    if worker.terminationStatus != 0 || result["error"] != nil {
        throw NSError(domain: "Arsene", code: 1, userInfo: [NSLocalizedDescriptionKey: result["error"] as? String ?? "Analysis failed."])
    }
    return result
}

private final class FormState: ObservableObject {
    @Published var evaluationFile: EvaluationFile?
    @Published var sender = ""
    @Published var subject = ""
    @Published var bodyText = ""
    @Published var metadata: [String: Any] = [:]
    @Published var result: [String: Any] = [:]
    @Published var busy = false
    @Published var failure = ""
}

private struct EvaluationFile: Identifiable {
    let id = UUID()
    let url: URL
}

@MainActor
private final class EvaluationState: ObservableObject {
    @Published var completed = 0
    @Published var total = 0
    @Published var running = true
    @Published var stopping = false
    @Published var report: [String: Any] = [:]
    @Published var error = ""
    private var control: FileHandle?

    func cancel() {
        guard running, !stopping else { return }
        stopping = true
        try? control?.close()
        control = nil
    }

    func run(_ url: URL) async {
        let worker = Process()
        worker.executableURL = Bundle.main.resourceURL!.appendingPathComponent("detector/detector")
        worker.arguments = ["--evaluate", url.path]
        let input = Pipe(), output = Pipe()
        worker.standardInput = input
        worker.standardOutput = output
        defer {
            try? control?.close()
            control = nil
            running = false
        }
        do {
            try worker.run()
            control = input.fileHandleForWriting
            if stopping { try? control?.close(); control = nil }
            for try await line in output.fileHandleForReading.bytes.lines {
                guard let event = try JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any] else {
                    throw CocoaError(.fileReadCorruptFile)
                }
                if let message = event["error"] as? String { error = message }
                switch event["event"] as? String {
                case "progress":
                    completed = event["completed"] as? Int ?? 0
                    total = event["total"] as? Int ?? 0
                case "result": report = event
                default: break
                }
            }
            if report.isEmpty && error.isEmpty { error = "The evaluation worker closed before returning metrics." }
        } catch let failure {
            error = failure.localizedDescription
        }
    }
}

private struct EvaluationSheet: View {
    let file: EvaluationFile
    @StateObject private var evaluation = EvaluationState()
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Dataset evaluation").font(.system(size: 30, design: .serif))
            Text(file.url.lastPathComponent).font(.headline).lineLimit(1)
            if evaluation.running {
                if evaluation.total > 0 {
                    ProgressView(value: Double(evaluation.completed), total: Double(evaluation.total))
                    Text("\(evaluation.completed) of \(evaluation.total) emails evaluated")
                } else {
                    ProgressView("Reading labeled emails…")
                }
                if evaluation.stopping { Text("Stopping after the current email…").font(.callout) }
            }
            if !evaluation.error.isEmpty {
                Text(evaluation.error).foregroundStyle(wine).textSelection(.enabled)
            }
            if let summary = evaluation.report["summary"] as? [String: Any],
               let scores = summary["binary"] as? [String: Any] {
                let attempted = evaluation.report["attempted"] as? Int ?? 0
                let failed = summary["failed"] as? Int ?? 0
                let abstained = summary["abstained"] as? Int ?? 0
                let status = evaluation.report["cancelled"] as? Bool == true ? "Stopped" : "Completed"
                Text("\(status) · \(attempted) of \(evaluation.total) attempted · \(failed) failed · \(abstained) abstained")
                    .font(.subheadline)
                HStack(spacing: 22) {
                    percentage("Accuracy", scores["accuracy"])
                    percentage("Precision", scores["precision"])
                    percentage("Recall", scores["recall"])
                    percentage("F1", scores["f1"])
                    percentage("Coverage", summary["coverage"])
                }
                Text("Spam, scam and phishing count as positive. Safe counts as negative. A suspicious label on either side abstains. Coverage is the share of attempted emails that received a binary score. A dash marks an undefined metric.")
                    .font(.caption).foregroundStyle(.secondary)
                if let reason = evaluation.report["first_error"] as? String {
                    Text("First failure · " + reason).font(.callout)
                }
            }
            HStack {
                Spacer()
                if evaluation.running {
                    Button("Stop evaluation") { evaluation.cancel() }.disabled(evaluation.stopping)
                } else {
                    Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
                }
            }
        }
        .padding(28).frame(width: 550, alignment: .leading)
        .foregroundStyle(ink).background(paper)
        .interactiveDismissDisabled(evaluation.running)
        .task { await evaluation.run(file.url) }
        .onDisappear { evaluation.cancel() }
    }

    private func percentage(_ label: String, _ value: Any?) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label).font(.caption)
            Text((value as? Double).map { String(format: "%.1f%%", 100 * $0) } ?? "—")
                .font(.headline).monospacedDigit()
        }
    }
}

struct Workspace: View {
    @StateObject private var state = FormState()
    func run(_ request: [String: Any], imported: Bool) {
        state.busy = true
        state.failure = ""
        state.result = [:]
        DispatchQueue.global(qos: .userInitiated).async {
            let response = Result { try detector(request) }
            DispatchQueue.main.async {
                switch response {
                case .success(let value):
                    if imported {
                        state.metadata = value
                        state.sender = value["sender"] as? String ?? ""
                        state.subject = value["subject"] as? String ?? ""
                        state.bodyText = value["body"] as? String ?? ""
                    } else {
                        state.result = value
                    }
                case .failure(let error): state.failure = error.localizedDescription
                }
                state.busy = false
            }
        }
    }

    func chooseDataset() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.commaSeparatedText]
        panel.prompt = "Evaluate"
        panel.message = "Choose a UTF-8 CSV with body and label columns. Labels are SAFE, SPAM, SCAM, PHISHING or SUSPICIOUS."
        if panel.runModal() == .OK, let url = panel.url { state.evaluationFile = EvaluationFile(url: url) }
    }

    func importEmail() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = ["eml", "msg", "txt"].compactMap { UTType(filenameExtension: $0) }
        if panel.runModal() == .OK, let url = panel.url { run(["path": url.path], imported: true) }
    }

    var body: some View {
        HStack(spacing: 0) {
            VStack(alignment: .leading, spacing: 12) {
                Text("Arsene").font(.system(size: 44, weight: .medium, design: .serif))
                Rectangle().fill(LinearGradient(colors: [brass, .white.opacity(0.85), brass], startPoint: .leading, endPoint: .trailing)).frame(height: 2)
                Text("Spam mail analyzer").font(.headline)
                Button("Evaluate CSV…", action: chooseDataset)
                    .disabled(state.busy)
                Spacer()
                Text("Qwen3 · 4B Instruct").font(.caption)
            }.padding(24).frame(width: 205).foregroundStyle(brass).background(wine)
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        Text("Analyze an email").font(.system(size: 32, design: .serif))
                        Spacer()
                        Button("Import file…", action: importEmail)
                    }
                    TextField("Sender", text: $state.sender).textFieldStyle(.roundedBorder)
                    TextField("Subject", text: $state.subject).textFieldStyle(.roundedBorder)
                    Text("Message").font(.headline)
                    TextEditor(text: $state.bodyText).font(.body).padding(6).frame(minHeight: 150)
                        .background(.white).overlay(RoundedRectangle(cornerRadius: 4).stroke(brass))
                    HStack {
                        Button {
                            var email = state.metadata
                            email["sender"] = state.sender
                            email["subject"] = state.subject
                            email["body"] = state.bodyText
                            run(["email": email], imported: false)
                        } label: {
                            Text("Analyze email").bold().padding(.horizontal, 16).padding(.vertical, 8)
                                .background(wine).foregroundStyle(.white).cornerRadius(5)
                        }.buttonStyle(.plain).disabled(!hasInput).opacity(hasInput ? 1 : 0.55)
                        if state.busy {
                            ProgressView().controlSize(.small)
                            Text("Working…").font(.callout)
                        }
                        Spacer()
                        Button("Clear") { state.sender = ""; state.subject = ""; state.bodyText = ""; state.metadata = [:]; state.result = [:]; state.failure = "" }
                    }
                    if !state.failure.isEmpty { Text(state.failure).foregroundStyle(wine).textSelection(.enabled) }
                    if let classification = state.result["classification"] as? String {
                        Divider()
                        HStack(alignment: .firstTextBaseline) {
                            Text(classification.capitalized).font(.system(size: 27, weight: .medium, design: .serif))
                            Spacer()
                            if let score = state.result["risk_score"] as? Int {
                                Text("Risk score  \(score)/100").font(.headline).monospacedDigit()
                            }
                        }
                        if let explanation = state.result["explanation"] as? String {
                            Text(explanation).textSelection(.enabled)
                        }
                        HStack(spacing: 28) {
                            if let count = state.result["matched_rule_count"] as? Int {
                                metric("Matched rules", String(count))
                            }
                            if let urls = state.result["suspicious_urls"] as? [String] {
                                metric("Flagged URLs", String(urls.count))
                            }
                            if let milliseconds = state.result["end_to_end_ms"] as? Double {
                                metric("Analysis time", String(format: "%.1f s", milliseconds / 1000))
                            }
                        }.padding(.vertical, 4)
                        let indicators = state.result["indicators"] as? [[String: String]] ?? []
                        if !indicators.isEmpty {
                            DisclosureGroup("Rule evidence") {
                                VStack(alignment: .leading, spacing: 4) {
                                    ForEach(indicators.compactMap { $0["description"] }, id: \.self) { detail in
                                        Text(detail).textSelection(.enabled)
                                    }
                                }.frame(maxWidth: .infinity, alignment: .leading)
                            }
                        }
                        ForEach(state.result["warnings"] as? [String] ?? [], id: \.self) { warning in
                            Text(warning).font(.callout)
                        }
                    }
                }.padding(28).frame(maxWidth: .infinity, alignment: .leading).disabled(state.busy)
            }.background(paper)
        }.foregroundStyle(ink).preferredColorScheme(.light)
        .sheet(item: $state.evaluationFile) { file in EvaluationSheet(file: file) }
        .onChange(of: state.sender) { _ in state.result = [:] }
        .onChange(of: state.subject) { _ in state.result = [:] }
        .onChange(of: state.bodyText) { _ in state.result = [:] }
        .frame(minWidth: 720, minHeight: 500)
    }
    private func metric(_ title: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.headline).monospacedDigit()
        }
    }

    var hasInput: Bool {
        !state.metadata.isEmpty || ![state.sender, state.subject, state.bodyText].allSatisfy { $0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
    }
}

@main
struct ArseneApp: App {
    var body: some Scene {
        WindowGroup("Arsene") { Workspace() }.defaultSize(width: 920, height: 640)
    }
}
