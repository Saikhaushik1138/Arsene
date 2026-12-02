import base64
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QHeaderView,
    QFileDialog,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from backend.config import MAX_FILE

COLORS = {
    "SAFE": "#237657",
    "SUSPICIOUS": "#956814",
    "SPAM": "#bd590d",
    "PHISHING": "#be383c",
    "SCAM": "#88283a",
}


def label(text=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def buttons(layout, actions):
    row = QHBoxLayout()
    layout.addLayout(row)
    result = []
    for title, callback in actions:
        b = QPushButton(title)
        b.clicked.connect(lambda checked=False, fn=callback: fn())
        row.addWidget(b)
        result.append(b)
    row.addStretch()
    return result


def table():
    t = QTableWidget()
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    t.verticalHeader().hide()
    return t


def fill(t, rows, columns=None):
    keys = columns or list(dict.fromkeys(k for row in rows for k in row))
    t.setColumnCount(len(keys))
    t.setRowCount(len(rows))
    t.setHorizontalHeaderLabels([k.replace("_", " ").title() for k in keys])
    for i, row in enumerate(rows):
        for j, k in enumerate(keys):
            v = row.get(k)
            text = "Unavailable" if v is None else (f"{v:.4g}" if isinstance(v, float) else str(v))
            t.setItem(i, j, QTableWidgetItem(text))
    t.resizeColumnsToContents()


def upload(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > MAX_FILE:
        raise ValueError("Choose a file up to 4 MiB.")
    return dict(name=p.name, content=base64.b64encode(p.read_bytes()).decode())


class Chart(FigureCanvasQTAgg):
    def __init__(self):
        self.figure = Figure(figsize=(6, 2.6), layout="constrained")
        super().__init__(self.figure)
        self.setMinimumHeight(220)
        self.paper, self.ink = "#ffffff", "#192e37"

    def bars(self, names, values, title, unit):
        self.figure.clear()
        ax = self.figure.subplots()
        pairs = [(n, v) for n, v in zip(names, values) if v is not None]
        if pairs:
            x, y = zip(*pairs)
            ax.bar(range(len(x)), y, color=[COLORS.get(n, "#347984") for n in x])
            ax.set_xticks(range(len(x)), x, rotation=20 if len(x) > 5 else 0, fontsize=8)
            ax.set_ylabel(unit)
            if unit == "Emails":
                ax.yaxis.set_major_locator(MaxNLocator(integer=True))
            ax.set_title(title, loc="left", fontsize=11)
            ax.spines[["top", "right"]].set_visible(False)
        else:
            ax.text(0.5, 0.5, "No measurements available", ha="center", va="center")
            ax.set_axis_off()
        self.set_colors(self.paper, self.ink)

    def set_colors(self, paper, ink):
        self.paper, self.ink = paper, ink
        self.figure.set_facecolor(paper)
        for axes in self.figure.axes:
            axes.set_facecolor(paper)
            axes.tick_params(colors=ink)
            axes.yaxis.label.set_color(ink)
            axes.spines[:].set_color(ink)
            axes.set_title(axes.get_title(loc="left"), loc="left", color=ink)
            for text in axes.texts:
                text.set_color(ink)
        self.draw_idle()


class Page(QWidget):
    def __init__(self, window, title):
        super().__init__()
        self.window = window
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(24, 20, 24, 22)
        self.layout_box.setSpacing(12)
        heading = label(title)
        heading.setObjectName("heading")
        self.layout_box.addWidget(heading)
        self.api = window.call

    def select_file(self, pattern):
        return QFileDialog.getOpenFileName(self, "Choose a local file", "", pattern)[0]

    def show_error(self, exc):
        self.window.error(str(exc))
