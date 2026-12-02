from pathlib import Path
from PySide6.QtWidgets import QPlainTextEdit, QFileDialog, QComboBox, QFormLayout
from frontend.widgets import Page, buttons, label, table, fill


class PromptPage(Page):
    def __init__(self, w):
        super().__init__(w, "System prompt")
        self.editor, self.count = QPlainTextEdit(), label()
        self.layout_box.addWidget(self.editor)
        self.layout_box.addWidget(self.count)
        self.editor.textChanged.connect(
            lambda: self.count.setText(f"{len(self.editor.toPlainText()):,} characters")
        )
        buttons(
            self.layout_box,
            [
                ("Load current", self.refresh),
                ("Save", self.save),
                ("Reset to default", self.reset),
                ("Import TXT", self.read),
                ("Export TXT", self.write),
            ],
        )

    def refresh(self):
        self.api("GET", "/prompt", None, self.show_text)

    def show_text(self, r):
        self.editor.setPlainText(r["text"])

    def save(self):
        self.api(
            "PUT",
            "/prompt",
            {"text": self.editor.toPlainText()},
            lambda _: self.window.notice("Prompt saved"),
        )

    def reset(self):
        self.api("POST", "/prompt/reset", None, self.show_text)

    def read(self):
        path = self.select_file("Text (*.txt)")
        if path:
            try:
                if Path(path).stat().st_size > 64000:
                    raise ValueError("Prompt file is too large.")
                self.editor.setPlainText(Path(path).read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as exc:
                self.show_error(exc)

    def write(self):
        path = QFileDialog.getSaveFileName(self, "Export prompt", "prompt.txt", "Text (*.txt)")[0]
        if path:
            try:
                Path(path).write_text(self.editor.toPlainText(), encoding="utf-8")
            except OSError as exc:
                self.show_error(exc)


class Models(Page):
    def __init__(self, w):
        super().__init__(w, "Model manager")
        self.grid, self.status = table(), label()
        self.layout_box.addWidget(self.status)
        self.layout_box.addWidget(self.grid)
        buttons(
            self.layout_box,
            [
                ("Select directory", lambda: self.directory(True)),
                ("Add directory", lambda: self.directory(False)),
                ("Import model", self.add),
                ("Refresh", self.refresh),
            ],
        )
        buttons(
            self.layout_box,
            [("Use selected after restart", self.select), ("Restart application", w.restart)],
        )
        self.rows = []

    def refresh(self):
        self.api("POST", "/models/refresh", None, self.display)
        self.window.model_status()

    def display(self, rows):
        self.rows = rows
        fill(
            self.grid,
            [dict(r, size_bytes=r["size"]) for r in rows],
            [
                "name",
                "filename",
                "size_bytes",
                "architecture",
                "quantization",
                "context_length",
                "status",
                "path",
            ],
        )

    def directory(self, replace):
        path = QFileDialog.getExistingDirectory(self, "Model directory")
        if path:
            dirs = [] if replace else self.window.settings["directories"]
            self.window.save_settings({"directories": list(dict.fromkeys(dirs + [path]))}, self.refresh)

    def add(self):
        path = self.select_file("Qwen GGUF model (*.gguf)")
        if path:
            self.api(
                "POST",
                "/models/import",
                {"path": path},
                lambda rows: (self.display(rows), self.window.read_settings()),
            )

    def select(self):
        i = self.grid.currentRow()
        if i >= 0:
            self.api(
                "POST",
                "/models/select",
                {"path": self.rows[i]["path"]},
                lambda _: (
                    self.window.model_status(),
                    self.window.notice("Selection saved for next restart"),
                ),
            )


class Settings(Page):
    def __init__(self, w):
        super().__init__(w, "Settings")
        form = QFormLayout()
        self.layout_box.addLayout(form)
        self.theme = QComboBox()
        self.theme.addItems(["Light", "Dark"])
        form.addRow("Theme", self.theme)
        self.dirs = QPlainTextEdit()
        form.addRow("Model directories (one per line)", self.dirs)
        buttons(
            self.layout_box,
            [("Add directory", self.add), ("Save settings", self.save), ("Restore defaults", self.reset)],
        )
        self.layout_box.addStretch()

    def add(self):
        path = QFileDialog.getExistingDirectory(self, "Model directory")
        if path:
            self.dirs.appendPlainText(path)

    def display(self, s):
        self.theme.setCurrentText(s["theme"])
        self.dirs.setPlainText("\n".join(s["directories"]))

    def save(self):
        directories = [p for p in self.dirs.toPlainText().splitlines() if p.strip()]
        self.window.save_settings({"theme": self.theme.currentText(), "directories": directories})

    def reset(self):
        self.api("POST", "/settings/reset", None, self.window.apply_settings)
