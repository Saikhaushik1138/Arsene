from math import sqrt
from statistics import mean, median, pstdev
from backend.config import LABELS

BINARY = {
    "SAFE": "negative",
    "SPAM": "positive",
    "SCAM": "positive",
    "PHISHING": "positive",
    "SUSPICIOUS": "abstain",
}


def ratio(a, b):
    return a / b if b else None


def binary(tp, tn, fp, fn):
    pos = ratio(tp, tp + fn)
    neg = ratio(tn, tn + fp)
    return dict(
        tp=tp,
        tn=tn,
        fp=fp,
        fn=fn,
        accuracy=ratio(tp + tn, tp + tn + fp + fn),
        precision=ratio(tp, tp + fp),
        recall=pos,
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        fpr=ratio(fp, fp + tn),
        fnr=ratio(fn, fn + tp),
        tpr=pos,
        tnr=neg,
        specificity=neg,
        npv=ratio(tn, tn + fn),
        balanced_accuracy=(pos + neg) / 2 if None not in (pos, neg) else None,
        mcc=ratio(tp * tn - fp * fn, sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))),
    )


def timing(values):
    if not values:
        return {}
    ordered = sorted(values)
    index = 0.95 * (len(ordered) - 1)
    lower = int(index)
    p95 = ordered[lower] + (index - lower) * (ordered[min(lower + 1, len(ordered) - 1)] - ordered[lower])
    return dict(
        mean_ms=mean(values),
        median_ms=median(values),
        min_ms=min(values),
        max_ms=max(values),
        std_ms=pstdev(values),
        p95_ms=p95,
    )


def summarize(rows, mapping):
    matrix = [[0 for _ in LABELS] for _ in LABELS]
    tp = tn = fp = fn = abstained = 0
    times = []
    for row in rows:
        if row["status"] != "success":
            continue
        a, p = row["actual"], row["predicted"]
        matrix[LABELS.index(a)][LABELS.index(p)] += 1
        times.append(row["analysis_ms"])
        a, p = mapping[a], mapping[p]
        if "abstain" in (a, p):
            abstained += 1
        elif a == p == "positive":
            tp += 1
        elif a == p == "negative":
            tn += 1
        elif p == "positive":
            fp += 1
        else:
            fn += 1
    n = len(times)
    totals = list(map(sum, matrix))
    predicted = list(map(sum, zip(*matrix)))
    correct = sum(matrix[i][i] for i in range(len(LABELS)))
    per = {}
    for i, label in enumerate(LABELS):
        hit = matrix[i][i]
        missed, extra = totals[i] - hit, predicted[i] - hit
        scores = binary(hit, n - hit - missed - extra, extra, missed)
        per[label] = {k: scores[k] for k in ("precision", "recall", "f1", "fpr", "fnr")}
        per[label]["support"] = totals[i]
    multi = dict(
        accuracy=ratio(correct, n),
        mcc=ratio(
            correct * n - sum(a * b for a, b in zip(totals, predicted)),
            sqrt((n * n - sum(t * t for t in totals)) * (n * n - sum(t * t for t in predicted))),
        ),
    )
    for metric in ("precision", "recall", "f1"):
        defined = [p for p in per.values() if p[metric] is not None]
        multi["macro_" + metric] = ratio(sum(p[metric] for p in defined), len(defined))
        multi["weighted_" + metric] = ratio(
            sum(p[metric] * p["support"] for p in defined), sum(p["support"] for p in defined)
        )
    return dict(
        binary=binary(tp, tn, fp, fn),
        multiclass=multi,
        per_class=per,
        matrix=matrix,
        timing=timing(times),
        valid=n,
        failed=len(rows) - n,
        failure_rate=ratio(len(rows) - n, len(rows)),
        abstained=abstained,
        coverage=ratio(n - abstained, len(rows)),
    )
