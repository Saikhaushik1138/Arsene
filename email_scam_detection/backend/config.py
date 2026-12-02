import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE = 4 * 1024 * 1024
LABELS = ["SAFE", "SUSPICIOUS", "SPAM", "PHISHING", "SCAM"]


class Problem(ValueError):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.status = status


def config(name):
    return json.loads((ROOT / "config" / f"{name}.json").read_text())


def atomic_write(path, content):
    with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as stream:
        stream.write(content)
        temp = stream.name
    try:
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def settings():
    defaults = config("app")
    path = ROOT / "config/settings.json"
    if path.exists():
        overrides = json.loads(path.read_text())
        for key in ("theme", "directories", "selected"):
            if key in overrides:
                defaults[key] = overrides[key]
    return defaults
