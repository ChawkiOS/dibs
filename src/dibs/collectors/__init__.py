"""Email collectors. Each one yields normalized email dicts; only pre-filtered emails are kept."""

from __future__ import annotations

import hashlib
import html
import re
from datetime import UTC, datetime
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any

from dibs.prefilter import classify

MAX_BODY_CHARS = 15_000
TRUNCATION_MARK = "\n[… email truncated by dibs …]"


class _TextExtractor(HTMLParser):
    _BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "td"}
    _SKIP = {"style", "script", "head", "title"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self._skip += 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    parser = _TextExtractor()
    parser.feed(markup)
    return html.unescape("".join(parser.parts))


def clean_text(text: str) -> str:
    text = re.sub(r"https?://\S+", "[link]", text)
    text = re.sub(r"[͏­​-‍﻿]", "", text)  # invisible preheader padding
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    text = text.strip()
    if len(text) > MAX_BODY_CHARS:
        text = text[:MAX_BODY_CHARS] + TRUNCATION_MARK
    return text


def _decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def body_of(msg: Message) -> str:
    plain, markup = None, None
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_maintype() == "multipart" or part.get_filename():
            continue
        ctype = part.get_content_type()
        try:
            payload = part.get_payload(decode=True)
            if payload is None:
                continue
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except Exception:
            continue
        if ctype == "text/plain" and plain is None and text.strip() not in {"", "N/A"}:
            plain = text
        elif ctype == "text/html" and markup is None:
            markup = text
    if plain is not None:
        return clean_text(plain)
    if markup is not None:
        return clean_text(html_to_text(markup))
    return ""


def _thread_id(msg: Message, message_id: str, subject: str) -> str:
    gm = msg.get("X-GM-THRID")
    if gm:
        return f"gm:{gm.strip()}"
    refs = (msg.get("References") or msg.get("In-Reply-To") or "").split()
    root = refs[0] if refs else message_id
    return "h:" + hashlib.sha1(root.encode()).hexdigest()[:16]


def normalize(msg: Message, source: str, thread_id: str | None = None) -> dict[str, Any] | None:
    """Turn a parsed RFC 822 message into a stored email dict, or None if filtered out."""
    sender = _decode(msg.get("From"))
    subject = _decode(msg.get("Subject"))
    category = classify(sender, subject)
    if category is None:
        return None
    try:
        dt = parsedate_to_datetime(msg.get("Date", ""))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        date_utc = dt.astimezone(UTC).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        date_utc = datetime.now(UTC).isoformat(timespec="seconds")
    message_id = (msg.get("Message-ID") or "").strip() or "sha1:" + hashlib.sha1(
        f"{sender}{subject}{date_utc}".encode()
    ).hexdigest()
    return {
        "message_id": message_id,
        "thread_id": thread_id or _thread_id(msg, message_id, subject),
        "date_utc": date_utc,
        "sender": sender,
        "subject": subject,
        "body": body_of(msg),
        "category": category,
        "source": source,
    }
