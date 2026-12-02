import csv
import json
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QProgressBar,
)
from backend.evaluation.metrics import BINARY
from frontend.widgets import Page, buttons, fill, label, table, upload


class BenchmarkPage(Page):
    def __init__(self, w):
        super().__init__(w, "Benchmark")
        self.file = None
        self.mapping = BINARY.copy()
        self.columns, self.names = {}, []
        self.source, self.progress = label("Choose a labelled CSV to begin."), label()
        self.layout_box.addWidget(self.source)
        buttons(
            self.layout_box,
            [
                ("Import CSV", self.load),
                ("Map columns", self.map_columns),
                ("Binary evaluation mapping", self.map_binary),
                ("Validate and preview", self.validate),
            ],
        )
        self.preview = table()
        self.layout_box.addWidget(self.preview)
        form = QFormLayout()
        self.layout_box.addLayout(form)
        self.labels = QLineEdit()
        self.labels.setPlaceholderText('Optional JSON, e.g. {"ham":"SAFE","fraud":"SCAM"}')
        form.addRow("Label mapping", self.labels)
        self.start_btn, self.cancel_btn = buttons(
            self.layout_box, [("Start benchmark", self.start), ("Cancel benchmark", self.cancel)]
        )
        self.cancel_btn.setEnabled(False)
        self.bar = QProgressBar()
        self.layout_box.addWidget(self.bar)
        self.layout_box.addWidget(self.progress)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.poll)
        self.polling = False

    def load(self):
        path = self.select_file("Datasets (*.csv)")
        if path:
            try:
                data = upload(path)
                with open(path, encoding="utf-8-sig", newline="") as f:
                    self.names = next(csv.reader(f))
                self.file, self.columns = data, {}
                self.source.setText(data["name"])
                fill(self.preview, [])
                if {"body", "label"} <= set(self.names):
                    self.validate()
                else:
                    self.map_columns()
            except (ValueError, OSError, StopIteration, csv.Error):
                self.show_error("Could not read the CSV header.")

    def map_columns(self):
        if not self.file:
            return self.show_error("Choose a dataset first.")
        dlg = QDialog(self)
        dlg.setWindowTitle("Map dataset columns")
        layout = QFormLayout(dlg)
        boxes = {}
        for key in (
            "body",
            "label",
            "id",
            "sender",
            "reply_to",
            "recipient",
            "subject",
            "headers",
            "urls",
            "attachments",
        ):
            c = QComboBox()
            c.addItems([""] + self.names)
            c.setCurrentText(self.columns.get(key, key))
            layout.addRow(key, c)
            boxes[key] = c
        btn = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btn.accepted.connect(dlg.accept)
        btn.rejected.connect(dlg.reject)
        layout.addRow(btn)
        if dlg.exec():
            self.columns = {k: c.currentText() for k, c in boxes.items() if c.currentText()}
            self.validate()

    def map_binary(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Binary evaluation mapping")
        form = QFormLayout(dialog)
        choices = {}
        for label_name, group in self.mapping.items():
            box = QComboBox()
            box.addItems(["positive", "negative", "abstain"])
            box.setCurrentText(group)
            choices[label_name] = box
            form.addRow(label_name, box)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            selected = {name: box.currentText() for name, box in choices.items()}
            if not {"positive", "negative"} <= set(selected.values()):
                return self.show_error("Assign at least one positive and one negative class.")
            self.mapping = selected

    def spec(self):
        if not self.file:
            raise ValueError("Choose a dataset first.")
        labels = json.loads(self.labels.text() or "{}")
        if not isinstance(labels, dict):
            raise ValueError("Enter a JSON object for label mapping.")
        return dict(**self.file, columns=self.columns, labels=labels)

    def validate(self):
        try:
            data = self.spec()
        except ValueError as exc:
            return self.show_error(exc)
        self.api("POST", "/benchmark/validate", data, self.validated)

    def validated(self, data):
        self.source.setText(
            f"{self.file['name']}   ·   {data['count']} emails\n"
            + "    ".join(f"{k}  {v}" for k, v in data["distribution"].items())
        )
        fill(self.preview, data["preview"])

    def start(self):
        try:
            data = self.spec()
        except ValueError as exc:
            return self.show_error(exc)
        self.start_btn.setEnabled(False)
        request = dict(**data, binary_mapping=self.mapping)

        def after_preview(preview):
            self.validated(preview)
            self.api("POST", "/benchmark/start", request, self.started, self.failed)

        self.api("POST", "/benchmark/validate", data, after_preview, self.failed)

    def failed(self, msg):
        self.start_btn.setEnabled(True)
        self.show_error(msg)

    def started(self, data):
        self.timer.start()
        self.show_status(data)

    def cancel(self):
        self.api("POST", "/benchmark/cancel", None, self.show_status)

    def poll(self):
        if not self.polling:
            self.polling = True
            self.api("GET", "/benchmark/status", None, self.show_status, self.poll_error)

    def poll_error(self, message):
        self.polling = False
        self.timer.stop()
        self.failed(message)

    def show_status(self, s):
        self.polling = False
        running = s["state"] == "running"
        self.cancel_btn.setEnabled(running)
        self.start_btn.setEnabled(not running)
        self.bar.setRange(0, s["total"])
        self.bar.setValue(s["completed"])
        eta = f"{s['eta_s']:.1f} s" if s["eta_s"] is not None else "Unavailable"
        self.progress.setText(
            f"{s['state'].title()}   ·   {s.get('experiment', '')}\n"
            f"{s['completed']} of {s['total']} attempts   ·   {s['remaining']} remaining\n"
            f"Current {s['current_s']:.1f} s   ·   Elapsed {s['elapsed_s']:.1f} s   ·   ETA {eta}"
        )
        if not running:
            self.timer.stop()
            self.window.results.refresh()
