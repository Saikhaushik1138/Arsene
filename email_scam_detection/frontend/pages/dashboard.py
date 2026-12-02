from PySide6.QtWidgets import QFrame, QGridLayout, QVBoxLayout

from backend.config import LABELS
from frontend.widgets import Chart, Page, label


class Dashboard(Page):
    def __init__(self, window):
        super().__init__(window, "Session dashboard")
        grid = QGridLayout()
        grid.setSpacing(10)
        self.layout_box.addLayout(grid)
        self.values = {}
        keys = ("Analysed", *LABELS)
        for index, key in enumerate(keys):
            card = QFrame()
            card.setObjectName("metricCard")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(16, 12, 16, 12)
            caption = label(key.title())
            caption.setObjectName("metricCaption")
            value = label("0")
            value.setObjectName("metricValue")
            self.values[key] = value
            layout.addWidget(caption)
            layout.addWidget(value)
            grid.addWidget(card, index // 3, index % 3)
        self.chart = Chart()
        self.layout_box.addWidget(self.chart)
        self.connection = label()
        self.connection.setObjectName("card")
        self.layout_box.addWidget(self.connection)
        self.layout_box.addStretch()

    def update_session(self, counts, duration, connected, model):
        total = sum(counts.values())
        self.values["Analysed"].setText(str(total))
        for name in LABELS:
            self.values[name].setText(str(counts[name]))
        average = f"{duration / total:.2f} ms" if total else "Unavailable"
        self.connection.setText(
            f"Backend   {'Connected' if connected else 'Unavailable'}     ·     Analyzer   Qwen with rule evidence\n"
            f"Selected model   {model.get('selected') or 'None'}     ·     "
            f"Active model available   {'Yes' if model.get('available') else 'No'}\n"
            f"Average detection time   {average}"
        )
        self.chart.bars(
            LABELS, list(counts.values()) if total else [], "Classification distribution", "Emails"
        )
