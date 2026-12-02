import csv
import io
import json

from backend.config import MAX_FILE, Problem
from backend.schemas import Email
from .mail import decode


csv.field_size_limit(MAX_FILE)


def read_rows(data):
    try:
        reader = csv.reader(io.StringIO(decode(data), newline=""), strict=True)
        names = next(reader, [])
        if not 1 <= len(names) <= 256 or len(names) != len(set(names)) or not all(names):
            raise ValueError
        rows = []
        for values in reader:
            if len(values) != len(names) or not any(v.strip() for v in values) or len(rows) >= 10000:
                raise ValueError
            rows.append(dict(zip(names, values)))
        if not rows:
            raise ValueError
        return names, rows
    except Problem:
        raise
    except (csv.Error, ValueError) as exc:
        raise Problem(
            "INVALID_DATASET",
            "Expected a rectangular UTF-8 CSV with unique column names and 1–10,000 nonempty data rows.",
        ) from exc


def email_row(row, mapping):
    values = {}
    for field in Email.model_fields:
        value = row.get(mapping.get(field, field))
        if value:
            values[field] = (
                json.loads(value) if field in ("headers", "urls", "attachments", "links") else value
            )
    if not values.get("body", "").strip():
        raise ValueError("Missing body")
    return Email.model_validate_json(json.dumps(values))
