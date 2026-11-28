"""Runtime configuration. Everything is local; secrets come from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL = "claude-opus-5-5"


@dataclass(frozen=True)
class Settings:
    home: Path
    model: str
    effort: str
    aerodatabox_key: str | None
    residence_country: str

    @property
    def db_path(self) -> Path:
        return self.home / "dibs.sqlite3"

    @property
    def google_client_secret(self) -> Path:
        return self.home / "google_client_secret.json"

    @property
    def google_token(self) -> Path:
        return self.home / "google_token.json"


def load_settings() -> Settings:
    home = Path(os.environ.get("DIBS_HOME", Path.home() / ".dibs")).expanduser()
    home.mkdir(parents=True, exist_ok=True)
    try:
        home.chmod(0o700)
    except OSError:
        pass
    return Settings(
        home=home,
        model=os.environ.get("DIBS_MODEL", DEFAULT_MODEL),
        effort=os.environ.get("DIBS_EFFORT", "medium"),
        aerodatabox_key=os.environ.get("AERODATABOX_API_KEY") or None,
        residence_country=os.environ.get("DIBS_COUNTRY", "FR").upper(),
    )
