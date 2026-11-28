"""Read-only Gmail collector.

Each user brings their *own* Google Cloud OAuth client (Desktop app, testing mode),
so dibs never needs Google's restricted-scope verification: the app is only ever
authorized by its own developer. See README › "Connect Gmail".
"""

from __future__ import annotations

import base64
import email
from collections.abc import Iterator
from email import policy
from pathlib import Path
from typing import Any

from dibs.collectors import normalize
from dibs.prefilter import load_rules

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _credentials(client_secret: Path, token_path: Path):
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:  # pragma: no cover - optional extra
        raise RuntimeError("Gmail support needs the extra: uv sync --extra gmail") from exc

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        if not client_secret.exists():
            raise FileNotFoundError(
                f"Missing {client_secret}. Create a Desktop OAuth client in your own Google Cloud "
                "project and save its JSON there (see README)."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
        creds = flow.run_local_server(port=0)
    token_path.write_text(creds.to_json())
    token_path.chmod(0o600)
    return creds


def build_query(since: str) -> str:
    """Server-side Gmail query: known sender domains OR strong subject signals."""
    rules = load_rules()
    domains = " OR ".join(sorted(rules.domains))
    signals = " OR ".join(f'"{s}"' for s in rules.signals)
    return f"newer_than:{since} (from:({domains}) OR subject:({signals}))"


def read_gmail(client_secret: Path, token_path: Path, since: str = "36m",
               limit: int | None = None) -> Iterator[dict[str, Any] | None]:
    from googleapiclient.discovery import build

    service = build("gmail", "v1", credentials=_credentials(client_secret, token_path),
                    cache_discovery=False)
    users = service.users().messages()
    page_token, seen = None, 0
    query = build_query(since)
    while True:
        resp = users.list(userId="me", q=query, pageToken=page_token, maxResults=100).execute()
        for ref in resp.get("messages", []):
            raw = users.get(userId="me", id=ref["id"], format="raw").execute()
            msg = email.message_from_bytes(base64.urlsafe_b64decode(raw["raw"]), policy=policy.compat32)
            yield normalize(msg, source="gmail", thread_id=f"gm:{int(raw['threadId'], 16)}")
            seen += 1
            if limit and seen >= limit:
                return
        page_token = resp.get("nextPageToken")
        if not page_token:
            return
