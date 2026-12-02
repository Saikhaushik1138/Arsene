from hashlib import sha256
import json
import re
from backend.config import ROOT
from backend.schemas import Prediction
from backend.parsers.preprocess import normalized
from .metadata import identity, destinations, attachments


class Rules:
    def __init__(self):
        rule_bytes = (ROOT / "config/rules.json").read_bytes()
        threshold_bytes = (ROOT / "config/thresholds.json").read_bytes()
        self.config_hash = sha256(rule_bytes).hexdigest()
        self.thresholds_hash = sha256(threshold_bytes).hexdigest()
        self.definitions = json.loads(rule_bytes)
        self.thresholds = json.loads(threshold_bytes)
        self.by_id = {r["id"]: r for r in self.definitions if r["enabled"]}

    def predict(self, email):
        text = normalized(email.subject + " " + email.body)
        matches = [
            (r["id"], r["name"])
            for r in self.by_id.values()
            if "pattern" in r and re.search(r["pattern"], text, re.I)
        ]
        matches.extend(identity(email))
        matches.extend(destinations(email))
        matches.extend(attachments(email))
        groups = {}
        votes = {}
        details = {"url": [], "sender": [], "header": [], "attachment": []}
        indicators = []
        seen = set()
        for key, detail in matches:
            rule = self.by_id.get(key)
            if not rule:
                continue
            group, weight = rule["group"], rule["weight"]
            groups[group] = max(groups.get(group, 0), weight)
            category = rule["category"]
            if category in details and detail not in details[category] and len(details[category]) < 128:
                details[category].append(detail[:4096])
            if key in seen:
                continue
            seen.add(key)
            indicators.append(dict(category=category, description=f"{key} · {rule['name']}"))
            if rule["target"]:
                ballot = votes.setdefault(rule["target"], {})
                ballot[group] = max(ballot.get(group, 0), weight)
        score = min(100, sum(groups.values()))
        t = self.thresholds
        label = "SUSPICIOUS" if score >= t["suspicious"] else "SAFE"
        if votes and score >= t["specific_class"] and len(groups) >= t["minimum_groups"]:
            label = max(t["precedence"], key=lambda c: sum(votes.get(c, {}).values()))
        explanation = (
            "Contributing evidence groups: " + ", ".join(f"{g} +{w}" for g, w in groups.items())
            if groups
            else "No configured indicators matched the supplied evidence."
        )
        return Prediction(
            classification=label,
            risk_score=score,
            explanation=explanation,
            indicators=indicators,
            suspicious_urls=details["url"],
            sender_anomalies=details["sender"],
            header_anomalies=details["header"],
            attachment_warnings=details["attachment"],
        )
