"""Local SQLite store. Nothing leaves the machine except what extraction/verification sends."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS emails (
  message_id TEXT PRIMARY KEY,
  thread_id  TEXT NOT NULL,
  date_utc   TEXT NOT NULL,
  sender     TEXT NOT NULL,
  subject    TEXT NOT NULL,
  body       TEXT NOT NULL,
  category   TEXT NOT NULL,
  source     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS emails_thread ON emails(thread_id);

CREATE TABLE IF NOT EXISTS threads_processed (
  thread_id    TEXT PRIMARY KEY,
  fingerprint  TEXT NOT NULL,
  model        TEXT NOT NULL,
  processed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS facts (
  id         INTEGER PRIMARY KEY,
  thread_id  TEXT NOT NULL,
  kind       TEXT NOT NULL,
  data_json  TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS facts_thread ON facts(thread_id);

CREATE TABLE IF NOT EXISTS flight_status (
  flight_number TEXT NOT NULL,
  service_date  TEXT NOT NULL,
  provider      TEXT NOT NULL,
  data_json     TEXT NOT NULL,
  fetched_at    TEXT NOT NULL,
  PRIMARY KEY (flight_number, service_date, provider)
);

CREATE TABLE IF NOT EXISTS confirmations (
  item_key TEXT PRIMARY KEY,
  status   TEXT NOT NULL,
  note     TEXT,
  at       TEXT NOT NULL
);
"""


def now_utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | str):
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # --- emails -------------------------------------------------------------
    def upsert_email(self, e: dict[str, Any]) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO emails VALUES (:message_id, :thread_id, :date_utc, :sender,"
            " :subject, :body, :category, :source)",
            e,
        )
        self.conn.commit()
        return cur.rowcount == 1

    def threads(self) -> dict[str, list[sqlite3.Row]]:
        out: dict[str, list[sqlite3.Row]] = {}
        for row in self.conn.execute("SELECT * FROM emails ORDER BY date_utc"):
            out.setdefault(row["thread_id"], []).append(row)
        return out

    def count_emails(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM emails").fetchone()[0]

    # --- extraction bookkeeping ---------------------------------------------
    def thread_fingerprint(self, thread_id: str) -> str | None:
        row = self.conn.execute(
            "SELECT fingerprint FROM threads_processed WHERE thread_id = ?", (thread_id,)
        ).fetchone()
        return row["fingerprint"] if row else None

    def replace_facts(self, thread_id: str, fingerprint: str, model: str,
                      facts: list[tuple[str, dict[str, Any]]]) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM facts WHERE thread_id = ?", (thread_id,))
            for kind, data in facts:
                self.conn.execute(
                    "INSERT INTO facts (thread_id, kind, data_json, created_at) VALUES (?, ?, ?, ?)",
                    (thread_id, kind, json.dumps(data, ensure_ascii=False), now_utc()),
                )
            self.conn.execute(
                "INSERT OR REPLACE INTO threads_processed VALUES (?, ?, ?, ?)",
                (thread_id, fingerprint, model, now_utc()),
            )

    def facts(self, kind: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT thread_id, kind, data_json FROM facts"
        args: tuple[Any, ...] = ()
        if kind:
            sql += " WHERE kind = ?"
            args = (kind,)
        rows = self.conn.execute(sql + " ORDER BY id", args).fetchall()
        return [{"thread_id": r["thread_id"], "kind": r["kind"], **json.loads(r["data_json"])} for r in rows]

    # --- flight status cache ------------------------------------------------
    def get_flight_status(self, number: str, date: str, provider: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT data_json FROM flight_status WHERE flight_number=? AND service_date=? AND provider=?",
            (number, date, provider),
        ).fetchone()
        return json.loads(row["data_json"]) if row else None

    def put_flight_status(self, number: str, date: str, provider: str, data: dict[str, Any]) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO flight_status VALUES (?, ?, ?, ?, ?)",
                (number, date, provider, json.dumps(data), now_utc()),
            )

    def all_flight_status(self) -> dict[tuple[str, str], dict[str, Any]]:
        out = {}
        for r in self.conn.execute("SELECT * FROM flight_status"):
            out[(r["flight_number"], r["service_date"])] = json.loads(r["data_json"])
        return out

    # --- user confirmations -------------------------------------------------
    def set_confirmation(self, key: str, status: str, note: str | None = None) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO confirmations VALUES (?, ?, ?, ?)", (key, status, note, now_utc())
            )

    def confirmations(self) -> dict[str, str]:
        return {r["item_key"]: r["status"] for r in self.conn.execute("SELECT * FROM confirmations")}

    # --- privacy ------------------------------------------------------------
    def purge(self) -> None:
        with self.conn:
            for t in ("emails", "threads_processed", "facts", "flight_status", "confirmations"):
                self.conn.execute(f"DELETE FROM {t}")
        self.conn.execute("VACUUM")
