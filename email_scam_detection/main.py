import os
import sys
from PySide6.QtWidgets import QApplication, QMessageBox
from backend.config import config
from frontend.lifecycle import Backend
from frontend.window import Window


def main():
    app = QApplication(sys.argv)
    name = config("app")["name"]
    app.setApplicationName(name)
    try:
        backend = Backend()
    except (OSError, RuntimeError) as exc:
        QMessageBox.critical(None, name, str(exc))
        return 1
    try:
        window = Window(backend.client, name)
        window.show()
        code = app.exec()
    finally:
        backend.close()
    if window.restarting:
        os.execv(sys.executable, [sys.executable, *sys.argv])
    return code


if __name__ == "__main__":
    sys.exit(main())
