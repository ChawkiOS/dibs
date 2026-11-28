"""dibs command line."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

import typer

from dibs.config import load_settings
from dibs.db import Store

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="Find money that should come back to you, from your own emails. Local-first.")
rules_app = typer.Typer(help="Inspect the versioned legal rules.")
app.add_typer(rules_app, name="rules")


def _store() -> Store:
    return Store(load_settings().db_path)


@app.command("import-mbox")
def import_mbox(path: Path = typer.Argument(..., exists=True, dir_okay=False,
                                            help="Mailbox file, e.g. a Google Takeout .mbox")) -> None:
    """Import a local mailbox. Only pre-filtered emails are kept."""
    from dibs.collectors.mbox import read_mbox

    store, total, kept = _store(), 0, 0
    for _, e in read_mbox(path):
        total += 1
        if e and store.upsert_email(e):
            kept += 1
    typer.echo(f"Read {total} emails, kept {kept} relevant ones ({store.count_emails()} in store).")


@app.command("gmail-sync")
def gmail_sync(since: str = typer.Option("36m", help="Gmail newer_than: window, e.g. 36m, 12m"),
               limit: int | None = typer.Option(None, help="Stop after N messages")) -> None:
    """Read-only Gmail sync with your own Google OAuth client (see README)."""
    from dibs.collectors.gmail import read_gmail

    s, store, kept, total = load_settings(), _store(), 0, 0
    for e in read_gmail(s.google_client_secret, s.google_token, since, limit):
        total += 1
        if e and store.upsert_email(e):
            kept += 1
    typer.echo(f"Fetched {total} candidate emails, kept {kept} new ones.")


@app.command()
def extract(limit: int | None = typer.Option(None, help="Process at most N threads"),
            yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation")) -> None:
    """Extract facts from new or changed threads with Claude (billed to your API key)."""
    from dibs.extract import Extractor, thread_fingerprint

    s, store = load_settings(), _store()
    todo = [(tid, rows) for tid, rows in store.threads().items()
            if store.thread_fingerprint(tid) != thread_fingerprint(rows)]
    if limit:
        todo = todo[:limit]
    if not todo:
        typer.echo("Nothing new to extract.")
        return
    typer.echo(f"{len(todo)} thread(s) to send to {s.model} (emails are masked first).")
    if not yes and not typer.confirm("Continue?"):
        raise typer.Abort()
    ex = Extractor(s.model, s.effort)
    with typer.progressbar(todo, label="Extracting") as bar:
        for tid, rows in bar:
            facts = ex.extract(rows)
            if facts is not None:
                store.replace_facts(tid, thread_fingerprint(rows), s.model, facts.as_rows())
    typer.echo(f"Done. {len(store.facts())} facts in store.")


@app.command("verify-flights")
def verify_flights() -> None:
    """Fetch the real arrival time of past flights (needs AERODATABOX_API_KEY)."""
    from dibs.registry import merge_flights
    from dibs.verifiers.flight_status import AeroDataBox

    s, store = load_settings(), _store()
    if not s.aerodatabox_key:
        typer.echo("Set AERODATABOX_API_KEY first (see README › Flight status).")
        raise typer.Exit(1)
    provider = AeroDataBox(s.aerodatabox_key)
    today = date.today()
    for fl in merge_flights(store.facts("flight")):
        number, day = fl["flight_number"], fl["_date"]
        if date.fromisoformat(day) > today - timedelta(days=2):
            continue  # data consolidates after a couple of days
        if fl.get("travelled") == "no" or store.get_flight_status(number, day, provider.name):
            continue
        status = provider.fetch(number, day, fl.get("origin_iata"))
        if status:
            store.put_flight_status(number, day, provider.name, status.to_dict())
            typer.echo(f"{number} {day}: {status.status}, arrival {status.actual_arrival_utc} "
                       f"({status.arrival_kind})")
        else:
            typer.echo(f"{number} {day}: no data")


@app.command()
def report(out: Path | None = typer.Option(None, help="Also write the Markdown report here")) -> None:
    """Show the register of money that should come back to you."""
    from dibs.report import render

    text = render(_items(), date.today())
    typer.echo(text)
    if out:
        out.write_text(text, encoding="utf-8")


def _items():
    from dibs import registry
    from dibs.verifiers.flight_status import FlightStatus

    store = _store()
    statuses: dict[tuple[str, str], list[FlightStatus]] = {}
    for k, v in store.all_flight_status().items():
        statuses.setdefault(k, []).append(FlightStatus.from_dict(v))
    return registry.build(store.facts(), statuses, store.confirmations(), date.today())


@app.command()
def draft(key: str) -> None:
    """Print a ready-to-copy letter for an item (claim, reminder, termination). Never sent."""
    from dibs.drafts import draft as make_draft

    item = next((i for i in _items() if i.key == key), None)
    if item is None:
        typer.echo(f"No item {key}. Run: dibs report")
        raise typer.Exit(1)
    typer.echo(make_draft(item))


@app.command()
def confirm(key: str, status: str = typer.Argument(..., help="received | not_received"),
            note: str | None = typer.Option(None)) -> None:
    """Tell dibs what your bank statement shows for an item."""
    if status not in {"received", "not_received"}:
        raise typer.BadParameter("status must be 'received' or 'not_received'")
    _store().set_confirmation(key, status, note)
    typer.echo(f"Recorded {key}: {status}")


@app.command()
def purge(yes: bool = typer.Option(False, "--yes", "-y")) -> None:
    """Delete every email, fact and confirmation stored locally."""
    if not yes and not typer.confirm("Delete all local dibs data?"):
        raise typer.Abort()
    _store().purge()
    typer.echo("All local data deleted.")


@rules_app.command("list")
def rules_list() -> None:
    """List rules, their last verification date, and whether they are confirmed."""
    from dibs.rules import all_rule_ids, load_rule, stale_rules

    stale = {r for r, _ in stale_rules(date.today())}
    for rid in all_rule_ids():
        r = load_rule(rid)
        flag = "UNVERIFIED" if r.get("verified") is False else ("STALE" if rid in stale else "ok")
        typer.echo(f"{rid:32} last_verified={r['last_verified']}  {flag}")


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    app()


if __name__ == "__main__":
    main()
