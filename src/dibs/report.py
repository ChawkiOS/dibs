"""Markdown report of the register."""

from __future__ import annotations

from datetime import date

from dibs.money import Money
from dibs.registry import Item, total

DISCLAIMER = ("_dibs gives estimates and prepares steps. It is not legal advice. "
              "Rules are versioned in `dibs/rules/data` — run `dibs rules list` to see unverified ones._")

SECTIONS = [
    ("overdue", "🔴 Promises not kept — due date passed, no proof of payment"),
    ("to_claim", "🟠 To claim"),
    ("window", "⏳ Windows closing"),
    ("needs_confirmation", "🟡 To confirm"),
    ("watch", "👀 To watch"),
    ("expected", "🕒 Expected (not due yet)"),
    ("received", "🟢 Already received"),
]


def _fmt_total(t: dict) -> str:
    return " · ".join(Money(v, c).format() for c, v in sorted(t.items())) or "0"


def _line(it: Item) -> str:
    amount = it.amount.format() if it.amount else "amount unknown"
    out = [f"- **{it.title}** — {amount}", f"  - {it.reason}"]
    if it.action and it.action != "—":
        out.append(f"  - → {it.action}")
    dates = []
    if it.deadline_operator:
        dates.append(f"act before {it.deadline_operator:%d/%m/%Y}")
    if it.deadline_legal and it.section in {"to_claim", "overdue"}:
        dates.append(f"legal limit ~{it.deadline_legal:%m/%Y}")
    if dates:
        out.append(f"  - {' · '.join(dates)}")
    out.append(f"  - key: `{it.key}` · confidence: {it.confidence}")
    return "\n".join(out)


def render(items: list[Item], today: date) -> str:
    owed = total(items, {"overdue", "to_claim", "expected"})
    unknown = sum(1 for i in items if i.section in {"overdue", "to_claim"} and not i.amount)
    lines = [f"# 💸 dibs — {today:%d/%m/%Y}", "",
             f"**Money that should come back to you: {_fmt_total(owed)}**"
             + (f" + {unknown} unknown amount(s)" if unknown else ""), ""]
    for section, heading in SECTIONS:
        chosen = [i for i in items if i.section == section]
        if not chosen:
            continue
        lines += [f"## {heading}", ""]
        lines += [_line(i) for i in sorted(chosen, key=lambda i: (i.due_date or i.deadline_operator or today))]
        lines.append("")
    skipped = [i for i in items if i.section == "not_eligible"]
    if skipped:
        lines += [f"ℹ️ Checked, nothing owed: {len(skipped)} — "
                  + "; ".join(f"{i.title} ({i.reason})" for i in skipped), ""]
    lines.append(DISCLAIMER)
    return "\n".join(lines)
