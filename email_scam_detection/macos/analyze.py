"""JSON bridge for the Arsene macOS frontend."""
import json
import select
import sys
from pathlib import Path

from backend.config import LABELS, MAX_FILE, ROOT, Problem
from backend.detection.rules import Rules
from backend.detection.analyzer import analyze_email
from backend.evaluation.dataset import load_dataset
from backend.evaluation.metrics import BINARY, summarize
from backend.parsers.mail import parse
from backend.schemas import Email


def resources():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parents[1]
    return ROOT.parent / "Arsene.app/Contents/Resources"


def read_file(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    if not data or len(data) > MAX_FILE:
        raise ValueError("Choose a nonempty file up to 4 MiB.")
    return data


def classify(email, rules):
    directory = resources()
    return analyze_email(email, rules, directory / "Qwen.gguf", directory / "llama-completion")


def evaluate_csv(path, cancelled, emit):
    aliases = {label.lower(): label for label in LABELS}
    aliases.update({"ham": "SAFE", "HAM": "SAFE"})
    records, _ = load_dataset(read_file(Path(path)), {}, aliases)
    total = len(records)
    rows = []
    rules = Rules()
    first_error = None
    emit({"event": "progress", "completed": 0, "total": total})
    for _, email, actual in records:
        if cancelled():
            break
        try:
            result = classify(email, rules)
            rows.append(dict(actual=actual, predicted=result.classification, status="success",
                             analysis_ms=result.analysis_time_ms))
        except Problem as exc:
            rows.append({"status": "failed"})
            if first_error is None:
                first_error = str(exc)
        emit({"event": "progress", "completed": len(rows), "total": total})
    return dict(event="result", cancelled=len(rows) < total, attempted=len(rows), total=total,
                first_error=first_error, summary=summarize(rows, BINARY))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--evaluate":
        # The native sheet keeps the write end open during the run. Closing it
        # requests a stop, including if the parent app exits unexpectedly.
        return evaluate_csv(
            Path(sys.argv[2]), lambda: bool(select.select([sys.stdin], [], [], 0)[0]),
            lambda event: print(json.dumps(event), flush=True),
        )
    request = json.load(sys.stdin)
    if "path" in request:
        path = Path(request["path"])
        email, _ = parse(path.name, read_file(path))
        return email.model_dump()
    return classify(Email.model_validate(request["email"]), Rules()).model_dump()


if __name__ == "__main__":
    try:
        print(json.dumps(main()), flush=True)
    except (ValueError, OSError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}), flush=True)
        sys.exit(1)
