# dibs 💸

[![tests](https://github.com/ChawkiOS/dibs/actions/workflows/tests.yml/badge.svg)](https://github.com/ChawkiOS/dibs/actions/workflows/tests.yml)

**Find the money that should come back to you, from your own emails.**

> 🇫🇷 *dibs lit tes emails (en local), repère l'argent qui devrait te revenir — indemnisations de vol, remboursements promis jamais arrivés, contrats résiliés encore facturés, fenêtres de résiliation sans frais — vérifie les faits, et prépare les courriers. Il n'envoie jamais rien à ta place. Premier pays couvert : la France.*

dibs is a local-first command-line agent. It reads your mailbox, extracts facts with Claude, **verifies them against external sources**, and keeps a register of every amount you are owed — until it has actually reached your account.

> ⚠️ Early alpha. Rules are being verified (`dibs rules list`). dibs gives estimates and prepares letters; it is **not legal advice**.

## What it finds

| Family | Example | How dibs checks it |
|---|---|---|
| **A. Ignored rights** | Flight arrived 3h20 late → €250–600 per passenger (EC 261); taxes of an unused ticket | Real arrival time from a flight-status API — never from the airline's "estimated" email |
| **B. Promises not kept** | "You will be refunded €62.40 within 15 days"; a notary "will release the escrow" | Looks for a matching proof of payment; past the due date with no proof → overdue |
| **C. Ended contracts still billed** | Gym membership terminated, charged again next month | Watches from the effective end date (notice included) |
| **D. Time-limited options** | Telecom price increase → 4 months to terminate for free (FR, L224-33) | Computes the window and warns before it closes |
| E. Dormant balances *(planned)* | Vouchers, gift cards, platform balances, inactive bank accounts | |
| F. Overpayments *(planned)* | Energy bill adjustments in your favour | |

Example report:

```
# 💸 dibs — 28/11/2026
**Money that should come back to you: 562,40 € + 1 unknown amount(s)**

## 🔴 Promises not kept — due date passed, no proof of payment
- **Insurer X — pro-rata refund after cancelling car insurance** — 62,40 €
  - promised on 02/10/2026, due 17/10/2026; no proof of payment found in your emails
  - → check your bank statement, then: dibs confirm b:insurerx:62.40:2026-10-02 received  (or not_received)

## 🟠 To claim
- **Vol XY1234 ORY → TUN, 10/03/2026** — 500,00 €
  - EC 261: arrival delay 3h22 (aerodatabox, in_block); 2 passenger(s)
  - → send the claim to the airline (dibs draft)
```

## How it works

```
mailbox ─▶ pre-filter ─▶ Claude extracts facts ─▶ verifiers ─▶ rules (YAML) ─▶ register ─▶ report / letters
 (local)   (no LLM)       (masked text, JSON)     (APIs, proofs)  (deterministic)
```

- **The LLM extracts, the code decides.** Eligibility, amounts and deadlines are computed by deterministic Python from versioned rules in [`src/dibs/rules/data`](src/dibs/rules/data).
- **Every fact has a source** (email, API, or you). A promise is only "received" with a matching payment proof — or your confirmation.
- **Nothing is ever sent for you.** `dibs draft` prints a letter; you send it.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and an [Anthropic API key](https://console.anthropic.com/).

```bash
git clone https://github.com/ChawkiOS/dibs.git && cd dibs
uv sync
export ANTHROPIC_API_KEY=...            # extraction is billed to your own key

# 1. Get your emails — easiest: Google Takeout → Gmail → .mbox (no setup, stays local)
uv run dibs import-mbox ~/Downloads/Takeout/Mail/All\ mail\ Including\ Spam\ and\ Trash.mbox

# 2. Extract facts (asks for confirmation, shows how many threads will be sent)
uv run dibs extract

# 3. Optional: verify real flight arrival times
export AERODATABOX_API_KEY=...
uv run dibs verify-flights

# 4. See what you are owed
uv run dibs report

# 5. Act
uv run dibs confirm <key> received        # what your bank statement shows
uv run dibs draft <key>                   # a ready-to-copy letter
```

### Connect Gmail directly (optional)

Google requires a security audit for public apps that read Gmail. dibs avoids it: **each user uses their own OAuth client**, which only they authorize.

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable the **Gmail API**.
2. *OAuth consent screen*: user type **External**, publishing status **Testing**, add your own address as a **test user**.
3. *Credentials* → *Create credentials* → *OAuth client ID* → **Desktop app**. Download the JSON to `~/.dibs/google_client_secret.json`.
4. Run:
   ```bash
   uv sync --extra gmail
   uv run dibs gmail-sync --since 36m
   ```

Scope: `gmail.readonly`. The token is stored in `~/.dibs/google_token.json` (mode 600).

### Flight status

EC 261 depends on the **actual arrival time** (when a door opens — CJEU C-452/13), which airline emails never contain. dibs queries [AeroDataBox](https://aerodatabox.com) once per past flight and caches the result. Only the flight number and date are sent.

## Privacy

Everything is stored locally in `~/.dibs/dibs.sqlite3` (override with `DIBS_HOME`).

| What leaves your machine | To whom | When |
|---|---|---|
| Text of **pre-filtered** emails, with IBANs, card and phone numbers masked | Anthropic API (your key) | `dibs extract` |
| Flight number + date | AeroDataBox (your key) | `dibs verify-flights` |

Most of your mailbox is never read beyond sender and subject: the pre-filter keeps only known senders (airlines, banks, insurers…) and strong subject signals. `dibs purge` deletes all local data.

## Configuration

| Variable | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | required for `extract` |
| `DIBS_MODEL` | `claude-opus-5-5` | any Claude model; a smaller one (e.g. `claude-haiku-5-5`) costs less |
| `DIBS_EFFORT` | `medium` | `low` … `max` |
| `AERODATABOX_API_KEY` | — | for `verify-flights` |
| `DIBS_HOME` | `~/.dibs` | local data directory |

## Contributing

The most useful contributions need no Python:

- **Rules** — [`src/dibs/rules/data/<country>/*.yaml`](src/dibs/rules/data): each rule has `source_urls` and `last_verified`. Verifying an `UNVERIFIED` rule against the official text is a great first PR.
- **Senders** — [`src/dibs/data/senders.yaml`](src/dibs/data/senders.yaml): domains of airlines, banks, insurers, notaries… in your country.
- **Airlines** — [`src/dibs/data/airlines.yaml`](src/dibs/data/airlines.yaml): licence country per IATA code.

Code: `uv run pytest`. Design and roadmap: [`docs/spec.md`](docs/spec.md) (French). Conventions: [`CLAUDE.md`](CLAUDE.md).

## Credits & license

Airport data: [OurAirports](https://ourairports.com/data/) (public domain). Code: [MIT](LICENSE).
