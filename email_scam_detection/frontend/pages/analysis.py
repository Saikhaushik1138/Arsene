from email import policy
from email.parser import HeaderParser
from PySide6.QtWidgets import (
    QLineEdit,
    QPlainTextEdit,
    QFormLayout,
    QInputDialog,
    QFileDialog,
    QProgressBar,
)
from backend.evaluation.export import write_csv
from frontend.widgets import Page, label, buttons, upload, COLORS


class AnalysisPage(Page):
    def __init__(self, w):
        super().__init__(w, "Spam mail analyzer")
        self.setAcceptDrops(True)
        self.extra, self.result = {}, None
        self.fields = {k: QLineEdit() for k in ("sender", "reply_to", "recipient", "subject")}
        self.body, self.headers = QPlainTextEdit(), QPlainTextEdit()
        self.headers.setMaximumHeight(85)
        self.body.setMinimumHeight(130)
        form = QFormLayout()
        self.layout_box.addLayout(form)
        for k, widget in self.fields.items():
            form.addRow(k.replace("_", " ").title(), widget)
        form.addRow("Body", self.body)
        form.addRow("Raw headers", self.headers)
        self.import_btn, self.run_btn, self.clear_btn, self.export_btn = buttons(
            self.layout_box,
            [
                ("Import email", self.choose),
                ("Analyse email", self.analyze),
                ("Clear", self.clear),
                ("Export result", self.export),
            ],
        )
        self.verdict = label()
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.layout_box.addWidget(self.verdict)
        self.layout_box.addWidget(self.meter)
        self.layout_box.addWidget(self.output)
        self.layout_box.addWidget(
            label("A Safe classification does not guarantee that an email is trustworthy.")
        )
        for widget in [*self.fields.values(), self.body, self.headers]:
            widget.setAcceptDrops(False)
            widget.textChanged.connect(self.clear_result)
        self.output.setAcceptDrops(False)
        self.clear()

    def clear(self):
        for widget in [*self.fields.values(), self.body, self.headers]:
            widget.clear()
        self.extra = {}
        self.clear_result()

    def clear_result(self, *args):
        self.result = None
        self.verdict.setText("No analysis yet")
        self.verdict.setStyleSheet("")
        self.output.clear()
        self.meter.hide()
        self.export_btn.setEnabled(False)

    def dragEnterEvent(self, event):
        if len(event.mimeData().urls()) == 1 and event.mimeData().urls()[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.import_btn.isEnabled():
            self.import_file(event.mimeData().urls()[0].toLocalFile())

    def choose(self):
        path = self.select_file("Email files (*.txt *.eml *.msg *.csv)")
        if path:
            self.import_file(path)

    def import_file(self, path):
        try:
            data = upload(path)
        except (OSError, ValueError) as exc:
            return self.show_error(exc)

        self.setEnabled(False)

        def failed(message):
            self.setEnabled(True)
            self.show_error(message)

        def show(reply):
            self.setEnabled(True)
            self.populate(reply["email"])

        def parsed(reply):
            if reply["count"] > 1:
                row, ok = QInputDialog.getInt(self, "CSV email", "Row number", 1, 1, reply["count"])
                if not ok:
                    self.setEnabled(True)
                    return
                if row > 1:
                    self.api(
                        "POST",
                        "/analysis/file",
                        {**data, "row": row - 1},
                        show,
                        failed,
                    )
                    return
            show(reply)

        self.api("POST", "/analysis/file", data, parsed, failed)

    def populate(self, email):
        self.clear()
        for k, widget in self.fields.items():
            widget.setText(email[k])
        self.body.setPlainText(email["body"])
        self.headers.setPlainText(
            "\n".join(f"{k}: {v.replace(chr(10), chr(10) + ' ')}" for k, v in email["headers"].items())
        )
        self.extra = {k: email[k] for k in ("attachments", "urls", "links")}

    def analyze(self):
        raw = self.headers.toPlainText()
        hdr = HeaderParser(policy=policy.default).parsestr(raw + "\n\n")
        if hdr.defects:
            return self.show_error("Use one Header-Name: value per line.")
        email = {k: w.text() for k, w in self.fields.items()}
        email.update(
            **self.extra,
            body=self.body.toPlainText(),
            headers={k: "\n".join(map(str, hdr.get_all(k))) for k in hdr},
        )
        self.clear_result()
        self.verdict.setText("Analysing email with Qwen and rule evidence…")
        self.setEnabled(False)

        def failed(message):
            self.setEnabled(True)
            self.verdict.setText("Analysis failed")
            self.show_error(message)

        self.api(
            "POST",
            "/analysis/email",
            dict(email=email),
            self.show_result,
            failed,
        )

    def show_result(self, r):
        self.setEnabled(True)
        self.result = r
        c = r["classification"]
        self.verdict.setText(
            f"{c}   ·   {r['matched_rule_count']} rule matches   ·   {r['analysis_time_ms']:.0f} ms"
        )
        self.verdict.setStyleSheet(
            "background:" + COLORS[c] + "; color:white; padding:9px; border-radius:5px"
        )
        self.meter.show()
        self.meter.setValue(r["risk_score"])
        self.meter.setFormat("Risk score   %v / 100")
        parts = [r["explanation"], "Model  " + (r["model"] or "None")]
        for key in (
            "indicators",
            "suspicious_urls",
            "sender_anomalies",
            "header_anomalies",
            "attachment_warnings",
            "warnings",
        ):
            items = [i["description"] if isinstance(i, dict) else i for i in r[key]]
            parts.append(key.replace("_", " ").title() + "\n" + ("\n".join(items) or "None"))
        self.output.setPlainText("\n\n".join(parts))
        self.export_btn.setEnabled(True)
        self.window.record(r)

    def export(self):
        path = QFileDialog.getSaveFileName(self, "Export analysis", "analysis.csv", "CSV (*.csv)")[0]
        if path:
            try:
                write_csv(path, [self.result])
            except OSError as exc:
                self.show_error(exc)
