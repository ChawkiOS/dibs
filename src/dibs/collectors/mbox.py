"""Import a local mailbox file, e.g. a Google Takeout export (`.mbox`).

This is the zero-setup path: no OAuth app, no API access, everything stays local.
"""

from __future__ import annotations

import mailbox
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from dibs.collectors import normalize


def read_mbox(path: Path | str) -> Iterator[tuple[int, dict[str, Any] | None]]:
    """Yield (index, normalized email or None if filtered out) for each message."""
    box = mailbox.mbox(str(path), create=False)
    try:
        for i, msg in enumerate(box):
            yield i, normalize(msg, source="mbox")
    finally:
        box.close()
