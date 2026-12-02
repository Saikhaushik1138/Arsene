from collections import Counter
import json
from hashlib import sha256
from backend.config import LABELS, Problem
from backend.schemas import Email
from backend.parsers.tabular import read_rows, email_row


def load_dataset(data, columns, labels):
    names, rows = read_rows(data)
    if set(columns) - (set(Email.model_fields) | {"label", "id"}) or len(set(columns.values())) != len(
        columns
    ):
        raise Problem("INVALID_DATASET", "Use a distinct source column for each recognised field.")
    if any(c not in names for c in columns.values()):
        raise Problem("INVALID_DATASET", "A mapped column is missing.")
    label_col = columns.get("label", "label")
    if label_col not in names or columns.get("body", "body") not in names:
        raise Problem("INVALID_DATASET", "Map the required body and label columns.")
    records = []
    seen, ids = set(), set()
    distribution = Counter()
    for index, row in enumerate(rows, 1):
        raw = row[label_col].strip()
        label = labels.get(raw, raw)
        if not raw or label not in LABELS:
            raise Problem("INVALID_DATASET", f"Row {index}: empty or unmapped label.")
        try:
            email = email_row(row, columns)
        except (TypeError, ValueError) as exc:
            raise Problem("INVALID_DATASET", f"Row {index}: invalid body or metadata.") from exc
        key = sha256(json.dumps(email.model_dump(), sort_keys=True).encode()).digest()
        rid = row.get(columns.get("id", "id"), "").strip() or str(index)
        if key in seen or rid in ids:
            raise Problem("INVALID_DATASET", f"Row {index}: duplicate email or ID.")
        seen.add(key)
        ids.add(rid)
        records.append((rid, email, label))
        distribution[label] += 1
    return records, dict(distribution)
