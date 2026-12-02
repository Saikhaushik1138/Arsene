import csv
import json
from pathlib import Path
from backend.config import LABELS


def safe(value):
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))
    ):
        return "'" + value
    return value


def write_csv(path, rows):
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows({k: safe(v) for k, v in row.items()} for row in rows)


def tables(results):
    out = {
        k: []
        for k in (
            "benchmark_predictions",
            "classification_metrics",
            "confusion_matrix",
            "timing_results",
            "experiment_configuration",
        )
    }
    for exp in results:
        meta = exp["metadata"]
        eid = meta["experiment_id"]
        s = exp["summary"]
        out["experiment_configuration"].append(meta)
        out["benchmark_predictions"].extend(exp["predictions"])
        out["timing_results"].append(dict(experiment_id=eid, **s["timing"], duration_s=meta["duration_s"]))
        for group in ("binary", "multiclass", "coverage"):
            metrics = (
                s[group]
                if group != "coverage"
                else {k: s[k] for k in ("valid", "failed", "abstained", "coverage", "failure_rate")}
            )
            for key, value in metrics.items():
                out["classification_metrics"].append(
                    dict(experiment_id=eid, scope=group, metric=key, value=value)
                )
        for i, label in enumerate(LABELS):
            for metric, value in s["per_class"][label].items():
                out["classification_metrics"].append(
                    dict(experiment_id=eid, scope=label, metric=metric, value=value)
                )
            for j, target in enumerate(LABELS):
                out["confusion_matrix"].append(
                    dict(experiment_id=eid, actual=label, predicted=target, count=s["matrix"][i][j])
                )
    return out
