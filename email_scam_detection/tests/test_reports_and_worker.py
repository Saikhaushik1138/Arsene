import base64
import csv

import pytest

from pathlib import Path
from subprocess import CalledProcessError

from backend.config import Problem
from backend.contracts import Benchmark
from backend.evaluation.export import tables, write_csv
from backend.evaluation.runner import Runner
from backend.schemas import Email
from backend.service import Service


def test_complete_report_files(tmp_path, qwen_runtime):
    content = base64.b64encode(b"body,label\nMeeting tomorrow,SAFE\n").decode()
    runner = Runner(Service())
    runner.start(Benchmark(name="sample.csv", content=content))
    runner.thread.join(5)
    assert runner.status()["state"] == "completed"
    exports = tables(runner.results)
    assert set(exports) == {
        "benchmark_predictions",
        "classification_metrics",
        "confusion_matrix",
        "timing_results",
        "experiment_configuration",
    }
    for name, rows in exports.items():
        path = tmp_path / (name + ".csv")
        write_csv(path, rows)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            restored = list(csv.DictReader(stream))
        assert len(restored) == len(rows) and all(row["experiment_id"] for row in restored)
        assert "body" not in restored[0]
    assert len(exports["confusion_matrix"]) == 25


def test_native_failure_removes_prompt_and_allows_retry(qwen_runtime):
    def fail(args, **kwargs):
        prompt_file = Path(args[args.index("-f") + 1])
        assert prompt_file.is_file()
        raise CalledProcessError(1, args)

    qwen_runtime.side_effect = fail
    service = Service()
    email = Email(body="Meeting tomorrow")
    with pytest.raises(Problem) as exc:
        service.analyze(email)
    assert exc.value.code == "INFERENCE_FAILURE"
    args = qwen_runtime.call_args.args[0]
    assert not Path(args[args.index("-f") + 1]).exists()
    qwen_runtime.side_effect = None
    assert service.analyze(email).classification == "SAFE"


def test_prompt_profile_grid_with_mocked_inference(monkeypatch, qwen_runtime):
    service = Service()
    runner = Runner(service)
    spec = Benchmark(
        name="experiment.csv",
        content=base64.b64encode(b"body,label\nLocal example,SAFE").decode(),
        modes=["hybrid"],
        prompts={"first": "Instructions A", "second": "Instructions B"},
        profiles=["baseline", "short"],
    )
    # Exercise the scheduling, provenance and real result schema without loading weights.
    sample = service.analyze(Email(body="Local example"), "hybrid")
    calls = []

    def mocked(email, mode, prompt, profile):
        calls.append((prompt, profile))
        return sample.model_copy(update={"mode": mode, "model": "mocked-for-test"})

    monkeypatch.setattr(service, "analyze", mocked)
    runner.start(spec)
    runner.thread.join(5)
    assert runner.status()["state"] == "completed"
    assert calls == [(p, c) for p in spec.prompts.values() for c in spec.profiles]
    assert len({e["metadata"]["prompt_sha256"] for e in runner.results}) == 2
    assert all(e["summary"]["valid"] == 1 for e in runner.results)


def test_native_csv_evaluation_reports_partial_metrics(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from macos import analyze
    from backend.config import Problem

    csv_path = tmp_path / "messages.csv"
    csv_path.write_text("body,label\nhello,SAFE\nsale,SPAM\nnext,SCAM\n")
    calls, events = [], []

    def fake_analyze(email, *args, **kwargs):
        calls.append(email.body)
        if email.body == "sale":
            raise Problem("INVALID_MODEL_OUTPUT", "Invalid response")
        return SimpleNamespace(classification="SAFE", analysis_time_ms=1.0)

    monkeypatch.setattr(analyze, "analyze_email", fake_analyze)
    result = analyze.evaluate_csv(csv_path, cancelled=lambda: len(calls) >= 2, emit=events.append)

    assert calls == ["hello", "sale"] and result["cancelled"]
    assert result["attempted"] == 2 and result["total"] == 3
    assert result["summary"]["failed"] == 1
    assert result["summary"]["coverage"] == 0.5
    assert result["summary"]["binary"]["precision"] is None
    assert [event["completed"] for event in events] == [0, 1, 2]
