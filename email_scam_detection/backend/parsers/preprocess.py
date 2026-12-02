import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlsplit

URL = re.compile(r"(?i)\b(?:[a-z][a-z0-9+.-]{0,20}://|www\.)[^\s<>\"']+")


def urls(text):
    return list(dict.fromkeys(m.group().rstrip(".,);") for m in URL.finditer(text)))


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def host(value):
    try:
        return (urlsplit(value if ":" in value else "//" + value).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.links = []
        self.anchor = None
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.hidden += 1
        if tag == "a" and not self.hidden:
            self.anchor = ([], dict(attrs).get("href") or "")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "a" and self.anchor:
            parts, target = self.anchor
            self.links.append(("".join(parts).strip(), target))
            self.anchor = None

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)
            if self.anchor:
                self.anchor[0].append(data)


def html_parts(html):
    parser = VisibleText()
    parser.feed(html)
    parser.close()
    return " ".join(parser.parts), parser.links
