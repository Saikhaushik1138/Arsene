"""Decode Outlook properties using python-oxmsg over metadata-only OLE storage."""

from collections import defaultdict
from email import policy
from email.parser import HeaderParser
from io import BytesIO
from pathlib import Path

from backend.config import MAX_FILE, Problem
from backend.schemas import Email
from .preprocess import html_parts, urls


def read_storage(ole):
    from oxmsg.storage import Storage, Stream

    # MAPI property IDs for the fields displayed by this application.
    root_fields = {"001A", "0037", "007D", "0C1A", "0C1F", "0042", "5D01", "1000", "1013", "0E04"}
    attachment_fields = {"3707", "3704", "370E"}
    streams = defaultdict(list)
    sizes = {}
    consumed = 0
    for parts in ole.listdir():
        if len(parts) == 1:
            folder, field = "", parts[0]
            allowed = root_fields
        elif len(parts) == 2 and parts[0].startswith("__attach_version1.0_#"):
            folder, field = parts
            allowed = attachment_fields
            if field == "__substg1.0_37010102":
                sizes[folder] = ole.get_size(parts)
                continue
        else:
            continue
        if field != "__properties_version1.0":
            if not field.startswith("__substg1.0_") or field[12:16] not in allowed:
                continue
        consumed += ole.get_size(parts)
        if consumed > MAX_FILE:
            raise Problem("INVALID_SIZE", "Outlook metadata exceeds the file limit.")
        with ole.openstream(parts) as stream:
            streams[folder].append(Stream(field, stream.read()))
    children = tuple(Storage(folder, tuple(items), ()) for folder, items in streams.items() if folder)
    return Storage("", tuple(streams[""]), children), sizes


def parse_msg(data):
    from olefile import OleFileIO
    from oxmsg import Message

    if not data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
        raise Problem("INVALID_FILE", "Invalid Outlook compound-file signature.")
    with OleFileIO(BytesIO(data)) as ole:
        storage, sizes = read_storage(ole)
    msg = Message(storage)
    if not msg.message_class.lower().startswith(("ipm.note", "report.")):
        raise Problem("INVALID_FILE", "Expected an Outlook email.")
    raw_headers = msg.properties.str_prop_value(0x007D) or ""
    headers = HeaderParser(policy=policy.default).parsestr(raw_headers)
    visible, links = html_parts(msg.html_body or "")
    body = msg.body or visible
    attachments = []
    for folder, item in zip(storage.iter_attachment_storages(), msg.attachments):
        name = item.file_name or item.properties.str_prop_value(0x3704)
        attachments.append(
            dict(
                filename=name,
                extension=Path(name).suffix.lower() if name else None,
                size=sizes.get(folder.path),
                mime_type=item.properties.str_prop_value(0x370E),
            )
        )
    return Email(
        sender=msg.sender or "",
        recipient=str(headers.get("To") or msg.properties.str_prop_value(0x0E04) or ""),
        reply_to=str(headers.get("Reply-To", "")),
        subject=msg.subject,
        body=body,
        links=links,
        urls=list(dict.fromkeys(urls(body) + [href for _, href in links])),
        headers={k: "\n".join(map(str, headers.get_all(k))) for k in headers},
        attachments=attachments,
    )
