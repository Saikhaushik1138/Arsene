from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QStackedWidget,
    QScrollArea,
    QPushButton,
    QMessageBox,
    QStyle,
)
from backend.config import LABELS
from frontend.widgets import Page, label, fill, table
from frontend.worker import Dispatcher
from frontend.pages.dashboard import Dashboard
from frontend.pages.analysis import AnalysisPage
from frontend.pages.configuration import Models, Settings, PromptPage
from frontend.pages.benchmark import BenchmarkPage
from frontend.pages.results import Results


class Window(QMainWindow):
    def __init__(self, client, name):
        super().__init__()
        self.client, self.dispatcher = client, Dispatcher(self)
        self.settings, self.model = {}, {}
        self.counts = dict.fromkeys(LABELS, 0)
        self.duration = 0
        self.connected, self.restarting = True, False
        self.setWindowTitle(name)
        self.resize(1080, 780)
        shell = QWidget()
        self.setCentralWidget(shell)
        row = QHBoxLayout(shell)
        side = QVBoxLayout()
        row.addLayout(side)
        self.toggle = QPushButton("☰")
        self.toggle.setAccessibleName("Collapse or expand navigation")
        self.toggle.clicked.connect(self.collapse)
        side.addWidget(self.toggle)
        self.nav = QListWidget()
        self.nav.setFixedWidth(165)
        side.addWidget(self.nav)
        self.stack = QStackedWidget()
        row.addWidget(self.stack, 1)
        self.dashboard = Dashboard(self)
        self.analysis = AnalysisPage(self)
        self.manager, self.prompt, self.preferences = Models(self), PromptPage(self), Settings(self)
        rules = Page(self, "Detection rules")
        self.rule_table = table()
        rules.layout_box.addWidget(self.rule_table)
        self.benchmark, self.results = BenchmarkPage(self), Results(self)
        about = Page(self, "About")
        about.layout_box.addWidget(
            label(
                name + " uses local rules and Qwen to assess email for spam and fraud. "
                "Rule weights and risk scores are heuristic. A Safe result does not guarantee trustworthiness. "
                "Session results are kept in memory until you export or close the application."
            )
        )
        about.layout_box.addStretch()
        self.titles = [
            "Dashboard",
            "Email Analysis",
            "Model Manager",
            "System Prompt",
            "Detection Rules",
            "Benchmark",
            "Results",
            "Settings",
            "About",
        ]
        icons = [
            "SP_ComputerIcon",
            "SP_FileIcon",
            "SP_DriveHDIcon",
            "SP_FileDialogDetailedView",
            "SP_DialogApplyButton",
            "SP_MediaPlay",
            "SP_FileDialogListView",
            "SP_FileDialogContentsView",
            "SP_MessageBoxInformation",
        ]
        pages = [
            self.dashboard,
            self.analysis,
            self.manager,
            self.prompt,
            rules,
            self.benchmark,
            self.results,
            self.preferences,
            about,
        ]
        for title, icon, page in zip(self.titles, icons, pages):
            item = QListWidgetItem(self.style().standardIcon(getattr(QStyle.StandardPixmap, icon)), title)
            item.setToolTip(title)
            self.nav.addItem(item)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.stack.addWidget(scroll)
        self.nav.currentRowChanged.connect(self.navigate)
        self.nav.setCurrentRow(1)
        self.read_settings()
        self.model_status()
        self.prompt.refresh()
        self.call(
            "GET",
            "/rules",
            None,
            lambda rows: fill(
                self.rule_table, rows, ["id", "name", "description", "category", "weight", "enabled"]
            ),
        )

    def navigate(self, i):
        self.stack.setCurrentIndex(i)
        if i == 2:
            self.manager.refresh()
        elif i == 6:
            self.results.refresh()
        elif i == 0:
            self.model_status()

    def collapse(self):
        compact = self.nav.width() > 60
        self.nav.setFixedWidth(45 if compact else 165)
        for i, title in enumerate(self.titles):
            self.nav.item(i).setText("" if compact else title)

    def call(self, method, path, payload=None, success=None, failure=None):
        def ok(data):
            self.connected = True
            if success:
                success(data)

        def bad(msg):
            if "backend is unavailable" in msg:
                self.connected = False
                self.update_dashboard()
            (failure or self.error)(msg)

        self.dispatcher.submit(lambda: self.client.request(method, path, payload), ok, bad)

    def read_settings(self):
        self.call("GET", "/settings", None, self.apply_settings)

    def save_settings(self, changes, done=None):
        keys = ("theme", "default_mode", "hardware", "directories")
        values = {k: self.settings[k] for k in keys}

        def saved(s):
            self.apply_settings(s)
            self.notice("Settings saved")
            if done:
                done()

        self.call("PUT", "/settings", {**values, **changes}, saved)

    def apply_settings(self, s):
        self.settings = s
        self.preferences.display(s)
        dark = s["theme"] == "Dark"
        base, card, ink, line = (
            ("#17222a", "#202f38", "#eef5f5", "#435862")
            if dark
            else ("#f1f5f5", "#ffffff", "#192e37", "#c1cfd1")
        )
        self.setStyleSheet(f"""
            QWidget {{background:{base};color:{ink};font-family:'Helvetica Neue';font-size:13px}}
            QLabel#heading {{font-size:26px;font-weight:600;padding-bottom:5px}}
            QFrame#metricCard {{background:{card};border:1px solid {line};border-radius:9px}}
            QLabel#metricValue {{background:transparent;font-size:29px;font-weight:600}}
            QLabel#metricCaption {{background:transparent;font-size:13px}}
            QListWidget,QPlainTextEdit,QLineEdit,QComboBox,QTableWidget,QLabel#card {{
                background:{card};alternate-background-color:{base};border:1px solid {line};border-radius:6px;padding:5px}}
            QListWidget::item {{padding:9px 2px}} QListWidget::item:selected {{background:#245f6b;color:white}}
            QPushButton {{background:{card};border:1px solid {line};padding:6px 9px;border-radius:5px}}
            QPushButton:disabled {{color:#859497}} QPushButton:hover {{border-color:#34919b}}
            QScrollArea {{border:0}} QLabel#card {{padding:15px;font-size:15px}}
        """)

        for chart in (self.dashboard.chart, self.results.chart):
            chart.set_colors(card, ink)

    def model_status(self):
        def loaded(r):
            self.model = r
            self.manager.status.setText(
                f"Selected for restart   {r['selected'] or 'None'}\n"
                f"Active   {r['active'] or 'None'}   ·   Hardware   {r['hardware']}"
            )
            self.update_dashboard()

        self.call("GET", "/models/status", None, loaded)

    def record(self, r):
        self.counts[r["classification"]] += 1
        self.duration += r["analysis_time_ms"]
        self.update_dashboard()

    def update_dashboard(self):
        if not hasattr(self, "analysis"):
            return
        self.dashboard.update_session(self.counts, self.duration, self.connected, self.model)

    def notice(self, message):
        self.statusBar().showMessage(message, 7000)

    def error(self, message):
        box = QMessageBox(self)
        box.setWindowTitle("Local application")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(message)
        box.exec()

    def restart(self):
        self.restarting = True
        self.close()
