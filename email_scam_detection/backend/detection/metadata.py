import ipaddress
import re
import unicodedata
from email.utils import parseaddr
from pathlib import Path
from urllib.parse import urlsplit

from backend.parsers.preprocess import host, urls

BRANDS = {"paypal": "paypal.com", "microsoft": "microsoft.com", "apple": "apple.com"}
SHORTENERS = {"bit.ly", "t.co", "tinyurl.com", "goo.gl"}


def domain(value):
    return parseaddr(value)[1].rpartition("@")[2].lower().strip(".")


def lookalike(name):
    folded = name.translate(str.maketrans({"0": "o", "1": "l", "а": "a", "і": "i"}))
    return any(
        brand in folded and not (name == official or name.endswith("." + official))
        for brand, official in BRANDS.items()
    )


def identity(email):
    headers = {k.lower(): v for k, v in email.headers.items()}
    sender = email.sender or headers.get("from", "")
    reply = email.reply_to or headers.get("reply-to", "")
    source = domain(sender)
    display, address = parseaddr(sender)
    if reply and source and domain(reply) != source:
        yield "S01", "Sender and Reply-To use different domains."
    if sender and ("@" not in address or sender.count("@") > 1 or not source):
        yield "S02", "Unexpected sender address format."
    for brand, official in BRANDS.items():
        if brand in display.lower() and source != official and not source.endswith("." + official):
            yield "S03", f"{brand} display name with a different sender domain."
    if source and (lookalike(source) or source.count("-") > 2 or source.startswith("xn--")):
        yield "S04", "Sender domain contains unusual or brand-like characters."
    auth = headers.get("authentication-results", "") + " spf=" + headers.get("received-spf", "")
    if re.search(r"\b(?:spf|dkim|dmarc)\s*=\s*(?:softfail|fail)\b", auth, re.I):
        yield "H01", "Imported headers claim an authentication failure (unverified offline)."
    bounce = domain(headers.get("return-path", ""))
    if bounce and source and bounce != source:
        yield "H02", "Return-Path differs from sender domain."
    if "received" in headers and not re.search(r"\bby\s+\S+", headers["received"], re.I):
        yield "H03", "Received trace lacks a recognizable receiving host."


def destinations(email):
    for value in dict.fromkeys(
        email.urls + urls(email.subject + " " + email.body) + [link[1] for link in email.links]
    ):
        name = host(value)
        try:
            ipaddress.ip_address(name)
        except ValueError:
            pass
        else:
            yield "U01", value
        if name.count(".") >= 4:
            yield "U02", value
        if "xn--" in name or value.count("%") >= 3:
            yield "U03", value
        try:
            parts = urlsplit(value)
            if parts.username is not None:
                yield "U04", value
            if parts.scheme and parts.scheme.lower() not in {"http", "https", "mailto"}:
                yield "U06", value
        except ValueError:
            yield "U06", value
        if name in SHORTENERS:
            yield "U05", value
        if lookalike(name):
            yield "U08", value
    for label, target in email.links:
        if "." in label and " " not in label and host(label) and host(label) != host(target):
            yield "U07", target


def attachments(email):
    for item in email.attachments:
        name = item.filename or ""
        extensions = [x.lower() for x in Path(name).suffixes]
        suffix = extensions[-1] if extensions else (item.extension or "").lower()
        if suffix in {".exe", ".scr", ".app", ".pkg", ".dmg", ".bat", ".cmd", ".js", ".sh", ".vbs", ".ps1"}:
            yield "A01", name or suffix
        if (len(extensions) > 1 and extensions[-2] in {".pdf", ".txt", ".jpg", ".docx"}) or any(
            unicodedata.category(c) == "Cf" for c in name
        ):
            yield "A02", name
        if suffix in {".zip", ".rar", ".7z", ".iso", ".docm", ".xlsm", ".pptm"}:
            yield "A03", name or suffix
