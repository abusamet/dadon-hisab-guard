<p align="center"><img src="assets/banner.svg" alt="Dadon Hisab Guard" width="100%"></p>

<h1 align="center">Dadon Hisab Guard</h1>

<p align="center"><strong>Offline dadon settlement audit for Bangladeshi fishing boats — arat commission, owner/majhi/crew shares, advances and the season balance, checked from your own CSV.</strong></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="https://github.com/abusamet/dadon-hisab-guard/actions/workflows/ci.yml"><img src="https://github.com/abusamet/dadon-hisab-guard/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/version-0.1.0-blue.svg" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/python-3.9%2B-blue.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg" alt="PRs Welcome">
</p>

## Why This Exists

A hilsa boat is financed before it sails. An aratdar (commission agent)
advances cash and supplies — *dadon* — to the boat owner on condition the
catch is sold through that arat; the owner advances to the majhi (head
boatman); the majhi advances to the crew. Reporting on the 2026 season
describes all three layers as unwritten, settled on trust. At landing, the
arat takes a percentage commission — often from seller and buyer both —
plus sometimes a per-kg charge; fuel, ice and food come out; and what
remains is split between the owner and the crew pool, where the majhi
traditionally takes two shares to each crew member's one.

Two features of that arithmetic are easy to lose in a notebook:

- **Commission is earned on a losing trip too.** A trip that returns less
  than its fuel, ice and food still pays the arat percentage and the per-kg
  charge, so the loss lands on the owner and crew.
- **A season is settled as a season.** Winning trips are paid out, losing
  trips are carried, and dadon not repaid rolls into next year. Nobody can
  see the gap between what was distributed and what the season actually
  earned without adding it up.

Dadon Hisab Guard adds it up. It audits a CSV of trips that *you* keep —
every rate, charge and share comes from your own rows, so it invents no
ghat's custom — and flags losing trips, commission on losses, advances
that exceed the pool they were drawn against, recorded payouts that do not
match the arithmetic, and dadon still open at season end.

## Key Features

- **Full trip settlement** — seller commission, buyer commission (reported
  separately, never deducted from the boat), per-kg charge, fuel/ice/food/
  other costs, distributable amount.
- **Share split** — owner percentage, then majhi shares vs each crew
  member inside the crew pool; advances netted with shortfalls shown.
- **Break-even gross** — the sale value a trip needed, given its costs and
  commission rate, before anyone earned anything.
- **Season ledger per boat** — gross, arat's total take (both sides plus
  per-kg), season net with losses included, loss absorbed by winning-trip
  payouts, dadon taken/repaid/still open.
- **Explainable flags** — `LOSING_TRIP`, `COMMISSION_ON_LOSS`,
  `ADVANCE_EXCEEDS_POOL`, `MAJHI_ADVANCE_EXCEEDS`, `HIGH_DEDUCTION`,
  `RECORDED_MISMATCH`, `DADON_OPEN`, `DADON_OVER_REPAID`, `NO_CATCH`,
  `MISSING_SALE`, `SALE_WITHOUT_KG`, `DUPLICATE_TRIP_ID`, `LONG_TRIP`,
  `RETURN_BEFORE_DEPART`, `SHARES_INVALID`, `NEGATIVE_VALUE`.
- **Bangla-friendly input** — Bangla digits (০–৯), commas and `Tk` prefixes
  parse; reports render in English or Bangla.
- **Offline and stdlib-only** — no network, no account, no dependencies.
  Text, JSON and CSV output; `--strict` exit code for scripts and agents.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture" width="100%"></p>

`dadon_hisab_guard/core.py` holds the settlement maths and flag rules as
pure functions over typed dataclasses; `cli.py` is a thin argument and
rendering layer. Trips are sorted per boat by return date so the dadon
balance runs in landing order.

## Quick Start

Requires Python 3.9+. No dependencies to install.

```bash
git clone https://github.com/abusamet/dadon-hisab-guard.git
cd dadon-hisab-guard
python -m dadon_hisab_guard audit examples/trips.csv
```

Verified output on the bundled fictional example:

```text
Dadon Hisab Guard — season settlement audit
===========================================
Trip T-001 | Boat MV Example-1 | gross Tk 900,000.00 | distributable Tk 543,000.00 | owner Tk 271,500.00 | crew pool Tk 271,500.00 (majhi Tk 27,150.00, each crew Tk 13,575.00) | dadon balance Tk 300,000.00 | flags: MAJHI_ADVANCE_EXCEEDS
Trip T-002 | Boat MV Example-1 | gross Tk 210,000.00 | distributable Tk -80,500.00 | owner Tk 0.00 | crew pool Tk 0.00 (majhi Tk 0.00, each crew Tk 0.00) | dadon balance Tk 200,000.00 | flags: LOSING_TRIP, COMMISSION_ON_LOSS, ADVANCE_EXCEEDS_POOL, MAJHI_ADVANCE_EXCEEDS
Trip T-003 | Boat MV Example-1 | gross Tk 1,150,000.00 | distributable Tk 739,500.00 | owner Tk 369,750.00 | crew pool Tk 369,750.00 (majhi Tk 36,975.00, each crew Tk 18,487.50) | dadon balance Tk 0.00 | flags: none
Season MV Example-1: 3 trips, gross Tk 2,260,000.00, arat total take Tk 279,000.00, season net Tk 1,202,000.00, loss absorbed Tk 80,500.00, dadon still open Tk 0.00
flagged trips: 2/3
```

More options:

```bash
python -m dadon_hisab_guard audit examples/trips.csv --lang bn
python -m dadon_hisab_guard audit examples/trips.csv --format json
python -m dadon_hisab_guard audit examples/trips.csv --format csv --strict
python -m dadon_hisab_guard audit trips.csv --max-deduction-pct 12 --long-trip-days 18
```

### CSV columns

Required: `trip_id`, `boat`. Everything else defaults to 0 (owner share
50%, majhi shares 2) and should be filled from your own records:
`majhi`, `depart_date`, `return_date`, `catch_kg`, `gross_sale_taka`,
`arat_commission_pct`, `buyer_commission_pct`, `per_kg_charge_taka`,
`fuel_taka`, `ice_taka`, `food_taka`, `other_cost_taka`,
`dadon_taken_taka`, `dadon_repaid_taka`, `owner_share_pct`,
`majhi_shares`, `crew_count`, `crew_advance_taka`, `majhi_advance_taka`,
and optionally `recorded_owner_taka` / `recorded_crew_pool_taka` to check
what was actually paid against the arithmetic. See
[`examples/trips.csv`](examples/trips.csv) — all names and figures there
are fictional.

## Agentic Prompts & Automation

Ready-to-use prompts live in [`prompts/`](prompts/):

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for
  an assistant that turns a ghat notebook / voice note into the trips CSV,
  runs the audit, and explains flags without inventing rates.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) —
  weekly season workflow: collect landings, audit with `--strict`, send
  the Bangla summary to owner and majhi, archive JSON.

## Honest Limitations

- This is a bookkeeping check on numbers you supply. It cannot verify a
  catch weight, a sale price, or whether a rate is fair, and it is not
  legal, fisheries or credit advice.
- Customs vary by ghat and boat. Defaults (owner 50%, majhi 2 shares,
  warning thresholds) are starting points from published descriptions of
  the system — overwrite them per row with your own arrangement.
- One row is one landing. Partial sales at sea, fish taken in kind, and
  multi-arat splits need separate rows or manual adjustment.
- Not published on PyPI; run it from the clone as shown above.

## Roadmap

- Per-crew named advance ledger (who drew what against which trip).
- Arat statement import: match recorded commission against the audit.
- Season-over-season dadon rollover report.
- Optional MCP wrapper so agents can call the audit as a tool.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports with a small fictional
CSV that reproduces the issue are the fastest route to a fix.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.
