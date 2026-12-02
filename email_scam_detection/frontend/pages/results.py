from pathlib import Path
from uuid import uuid4
from PySide6.QtWidgets import QComboBox, QFileDialog, QTabWidget
from backend.config import LABELS
from backend.evaluation.export import tables, write_csv
from frontend.widgets import Page, buttons, label, Chart, table, fill


class Results(Page):
    def __init__(self, w):
        super().__init__(w, "Evaluation metrics")
        self.data = []
        self.summary = label("No benchmark results available.")
        self.layout_box.addWidget(self.summary)
        self.experiment, self.metric = QComboBox(), QComboBox()
        self.layout_box.addWidget(self.experiment)
        self.metric.addItems(
            [
                "Binary " + k
                for k in ("accuracy", "precision", "recall", "f1", "fpr", "fnr", "tpr", "tnr", "mcc")
            ]
            + ["Mean detection time", "Per-class F1"]
        )
        self.layout_box.addWidget(self.metric)
        self.chart = Chart()
        self.layout_box.addWidget(self.chart)
        tabs = QTabWidget()
        self.scores, self.matrix, self.predictions, self.info = table(), table(), table(), table()
        for title, t in [
            ("Classification metrics", self.scores),
            ("Confusion matrix", self.matrix),
            ("Email predictions", self.predictions),
            ("Experiment", self.info),
        ]:
            tabs.addTab(t, title)
        self.layout_box.addWidget(tabs)
        _, self.export_btn = buttons(
            self.layout_box, [("Refresh", self.refresh), ("Export CSV files", self.export)]
        )
        self.metric.currentIndexChanged.connect(self.draw)
        self.experiment.currentIndexChanged.connect(self.draw)
        self.show_data([])

    def refresh(self):
        self.api("GET", "/benchmark/results", None, self.show_data)

    def show_data(self, data):
        self.data = data
        self.experiment.blockSignals(True)
        self.experiment.clear()
        for entry in data:
            m = entry["metadata"]
            self.experiment.addItem(f"Qwen with rule evidence / {m['prompt']} / {m['profile']}")
        self.experiment.setVisible(len(data) > 1)
        self.experiment.blockSignals(False)
        self.export_btn.setEnabled(bool(data))
        self.draw()

    def draw(self, *args):
        i = self.experiment.currentIndex()
        if i < 0:
            self.chart.hide()
            self.summary.setText("No benchmark results available.")
            for t in (self.scores, self.matrix, self.predictions, self.info):
                fill(t, [])
            return
        self.chart.show()
        entry = self.data[i]
        s = entry["summary"]
        scores = []
        for name in ("accuracy", "precision", "recall", "f1"):
            score = s["binary"][name]
            value = "—" if score is None else f"{score:.1%}"
            scores.append(f"{name.upper() if name == 'f1' else name.title()}  {value}")
        self.summary.setText(
            "Binary metrics    " + "     ".join(scores) + "\n"
            f"{s['valid']} valid predictions   ·   {s['failed']} failed   ·   "
            f"{s['abstained']} binary abstentions   ·   {entry['metadata']['unprocessed']} unprocessed"
        )
        fill(
            self.matrix,
            [
                {"actual / predicted": name, **dict(zip(LABELS, row))}
                for name, row in zip(LABELS, s["matrix"])
            ],
        )
        fill(self.predictions, entry["predictions"],
             ["email_id", "actual", "predicted", "risk_score", "analysis_ms", "status", "error"])
        fill(self.scores, tables([entry])["classification_metrics"], ["scope", "metric", "value"])
        fill(self.info, [dict(field=k, value=v) for k, v in {**entry["metadata"], **s["timing"]}.items()])
        metric = self.metric.currentText()
        if metric == "Per-class F1":
            self.chart.bars(LABELS, [s["per_class"][c]["f1"] for c in LABELS], metric, "F1")
        else:
            names = [self.experiment.itemText(j) for j in range(len(self.data))]
            is_time = metric == "Mean detection time"
            vals = [
                e["summary"]["timing"].get("mean_ms")
                if is_time
                else e["summary"]["binary"][metric.split()[1]]
                for e in self.data
            ]
            self.chart.bars(names, vals, metric, "Milliseconds" if is_time else "Score")

    def export(self):
        path = QFileDialog.getExistingDirectory(self, "Choose a destination for benchmark CSV files")
        if path:
            try:
                directory = Path(path) / ("benchmark-" + uuid4().hex[:8])
                directory.mkdir()
                for name, rows in tables(self.data).items():
                    write_csv(directory / (name + ".csv"), rows)
                self.window.notice("Exported to " + str(directory))
            except OSError as exc:
                self.show_error(exc)
