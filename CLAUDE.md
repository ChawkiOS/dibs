# dibs

Local-first CLI agent: reads the user's emails, finds money that should come back to them
(A ignored rights · B promises not kept · C ended contracts still billed · D time-limited options ·
E dormant balances · F overpayments), verifies facts on external sources, prepares letters.
MVP: residents of France, families A–D. Public repo — never commit personal data.
Design doc (French): docs/spec.md.

## Non-negotiable principles
- The LLM EXTRACTS facts (`dibs/models.py`, structured output). The CODE DECIDES eligibility,
  amounts and deadlines (`dibs/rules/`, `dibs/registry.py`).
- Every fact has a source: thread id, provider (+ fetched_at), or a user confirmation.
- Every claim ends up in the register (`registry.build`) with an explicit section/state.
- A promise is "received" only with a matched payment (exact amount when known, same payer or
  same reference, dated after the promise) or a user confirmation. Without bank statements,
  no email ≠ no payment: ask the user before treating an overdue item as certain.
- A flight delay comes from a FlightStatusProvider (in-block arrival), never from an airline
  email. 2h45–3h15 → two agreeing sources or needs_confirmation. Amounts are PER PASSENGER.
- Three distinct dates: deadline_operator, due_date, deadline_legal.
- No legal parameter hard-coded in Python: rules/data/<country>/*.yaml with source_urls +
  last_verified (+ `verified: false` until checked against the official text). Never invent a
  legal reference or URL: leave it "to fill in".
- Money is Decimal + ISO 4217 (`dibs.money.Money`). No floats, no implicit conversion.
- Never send an email, terminate a contract or submit a form. `dibs draft` only prints.
- Mask IBAN / card / phone numbers before any Anthropic API call (`dibs.privacy.mask`).
- External APIs get minimal data (flights: number + date only).

## Stack & commands
Python 3.12, uv, typer, anthropic (beta `messages.parse` + server-side fallbacks), pydantic,
pyyaml, httpx; Gmail via the optional `gmail` extra.
- Tests: `uv run pytest -q`
- CLI: `uv run dibs --help`

## Conventions
- Code, comments, CLI help and README in English; letters (`dibs/drafts.py`) and docs/spec.md in French.
- Edge-case tests for every rule: delays 164/165/179/180/194/195 min; 1500/3500 km; 1 vs 2
  passengers; due date ±1 day and grace period; amount exact vs ±0.01; dates around contract end.
- Fixtures are fictional. No real names, booking references, flight numbers+dates or amounts
  from anyone's mailbox. No network calls in tests (fake clients, recorded JSON).
- YAML gotcha: quote country codes like "NO" (YAML 1.1 reads bare NO as false).
