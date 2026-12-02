import csv
import json
import pytest
from backend.config import LABELS, Problem, config
from backend.evaluation.dataset import load_dataset
from backend.evaluation.export import write_csv
from backend.evaluation.metrics import BINARY, summarize, timing
from backend.llm.completion import format_prompt
from backend.service import Service
from backend.parsers.mail import parse
from backend.schemas import Email
from backend.detection.rules import Rules


def test_text_and_csv_rows():
    mail, n = parse("sample.txt", b"Meeting at https://example.org/notes?id=123")
    assert n == 1 and mail.urls == ["https://example.org/notes?id=123"]
    mail, n = parse("test.csv", b'body,subject\nMail one,First\n"Mail two, continued",Next\n', 1)
    assert n == 2 and mail.subject == "Next" and mail.body == "Mail two, continued"


def test_column_and_label_mapping():
    rows, dist = load_dataset(b"text,truth\nhello,ham\n", {"body": "text", "label": "truth"}, {"ham": "SAFE"})
    assert rows[0][1].body == "hello" and dist == {"SAFE": 1}


@pytest.mark.parametrize(
    "raw",
    [
        b"body,label\na,X",
        b"body,label\na,",
        b"body,label\n,SAFE",
        b"body,label\na,SAFE\na,SPAM",
        b"id,body,label\n1,a,SAFE\n1,b,SAFE",
    ],
)
def test_bad_datasets(raw):
    with pytest.raises(Problem):
        load_dataset(raw, {}, {})


def test_metrics_and_abstention():
    labels = [
        ("SAFE", "SAFE"),
        ("PHISHING", "SCAM"),
        ("SCAM", "SAFE"),
        ("SAFE", "SPAM"),
        ("PHISHING", "SUSPICIOUS"),
    ]
    rows = [dict(actual=a, predicted=p, status="success", analysis_ms=i) for i, (a, p) in enumerate(labels)]
    rows.append(dict(actual="SAFE", status="failed"))
    s = summarize(rows, BINARY)
    assert BINARY["SPAM"] == "positive"
    assert s["binary"]["mcc"] == 0
    for key in ("accuracy", "precision", "recall", "f1", "fpr", "fnr", "npv", "balanced_accuracy"):
        assert s["binary"][key] == 0.5
    assert s["multiclass"]["accuracy"] == 0.2
    assert s["valid"] == 5 and s["failed"] == 1 and s["abstained"] == 1 and s["coverage"] == 4 / 6
    assert s["matrix"][LABELS.index("PHISHING")][LABELS.index("SCAM")] == 1
    assert s["per_class"]["PHISHING"]["fnr"] == 1
    assert summarize([], BINARY)["binary"]["accuracy"] is None
    assert timing([1, 2, 3, 4, 5])["p95_ms"] == pytest.approx(4.8)


def test_export_sanitizes_cells(tmp_path):
    target = tmp_path / "output.csv"
    write_csv(
        target, [{"id": "   =1+1", "text": "+SUM(1)", "sender": "@name", "timing": -2.5, "other": "plain"}]
    )
    with target.open(encoding="utf-8-sig") as f:
        row = next(csv.DictReader(f))
    assert row == {
        "id": "'   =1+1",
        "text": "'+SUM(1)",
        "sender": "'@name",
        "timing": "-2.5",
        "other": "plain",
    }


def test_mocked_inference_truncation_and_validation(qwen_runtime):
    email = Email(body="A" * 10000)
    prompt, warnings = format_prompt(email, Rules().predict(email), "Test prompt", 512)
    payload = prompt.split("<|im_start|>user\n")[1].split("<|im_end|>")[0]
    assert 0 < len(json.loads(payload)["email"]["body_excerpt"]) < len(email.body)
    assert any("excerpt" in warning for warning in warnings)
    service = Service()
    prediction = service.analyze(email)
    assert prediction.classification == "SAFE" and prediction.warnings
    qwen_runtime.return_value.stdout = b"not json"
    with pytest.raises(Problem) as exc:
        service.analyze(email)
    assert exc.value.code == "INVALID_MODEL_OUTPUT"


def test_thresholds_do_not_create_specific_category_by_score_alone():
    rules = Rules()
    rules.thresholds["specific_class"] = 100
    assert rules.predict(Email(body="Claim your prize. Pay a processing fee.")).classification == "SUSPICIOUS"
    assert config("app")["default_mode"] == "hybrid"
    assert set(config("thresholds")["precedence"]) == {"PHISHING", "SCAM", "SPAM"}
