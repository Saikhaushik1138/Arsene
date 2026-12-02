from email import policy
from email.parser import BytesParser
from .msg_parser import parse_msg
from pathlib import Path

from backend.config import MAX_FILE, Problem
from backend.schemas import Email
from .preprocess import html_parts, urls


def decode(data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise Problem("INVALID_ENCODING", "Use a UTF-8 text or CSV file.") from exc
    if "\0" in text:
        raise Problem("INVALID_FILE", "Binary data found in text file.")
    return text


def attachment(name, mime=None, size=None):
    return dict(
        filename=name, extension=Path(name).suffix.lower() if name else None, mime_type=mime, size=size
    )


def attachment_parts(message):
    """Traverse MIME containers, stopping at each attachment or embedded message."""
    for part in message.iter_parts():
        name = part.get_filename()
        if name or part.get_content_disposition() == "attachment" or part.get_content_maintype() == "message":
            declared = str(part.get_param("size", header="content-disposition") or "")
            size = int(declared) if declared.isascii() and declared.isdigit() and len(declared) < 15 else None
            yield attachment(name, part.get_content_type(), size)
        elif part.is_multipart():
            yield from attachment_parts(part)


def eml(data):
    msg = BytesParser(policy=policy.default).parsebytes(data)
    if not msg.keys() or msg.defects:
        raise ValueError("Malformed email headers")
    headers = {key: "\n".join(map(str, msg.get_all(key))) for key in msg.keys()}
    plain = msg.get_body(preferencelist=("plain",))
    html = msg.get_body(preferencelist=("html",))
    visible, links = html_parts(html.get_content()) if html else ("", [])
    body = plain.get_content() if plain else visible
    files = list(attachment_parts(msg))
    return Email(
        sender=str(msg.get("from", "")),
        reply_to=str(msg.get("reply-to", "")),
        recipient=str(msg.get("to", "")),
        subject=str(msg.get("subject", "")),
        headers=headers,
        body=body,
        links=links,
        attachments=files,
        urls=list(dict.fromkeys(urls(body) + [href for _, href in links])),
    )


def parse(name, data, row=0):
    if not data or len(data) > MAX_FILE:
        raise Problem("INVALID_SIZE", "Choose a nonempty file up to 4 MiB.")
    if Path(name).name != name or "\\" in name:
        raise Problem("INVALID_FILE", "Expected a filename without a directory.")
    suffix = Path(name).suffix.lower()
    try:
        if suffix == ".txt":
            body = decode(data)
            email = Email(body=body, urls=urls(body))
        elif suffix == ".eml":
            email = eml(data)
        elif suffix == ".msg":
            email = parse_msg(data)
        elif suffix == ".csv":
            from .tabular import read_rows, email_row

            _, rows = read_rows(data)
            return email_row(rows[row], {}), len(rows)
        else:
            raise Problem("UNSUPPORTED_FORMAT", "Choose TXT, EML, MSG or CSV.")
        return email, 1
    except Problem:
        raise
    except Exception as exc:
        raise Problem("INVALID_FILE", "File content or selected row could not be parsed.") from exc
