# SPDX-License-Identifier: MIT
"""Command line interface for dadon-hisab-guard."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from typing import List, Optional

from .core import AuditReport, Policy, audit_trips, load_trips_csv

LABELS = {
    "en": {
        "title": "Dadon Hisab Guard — season settlement audit",
        "trip": "Trip", "boat": "Boat", "gross": "gross", "dist": "distributable",
        "owner": "owner", "crew": "crew pool", "majhi": "majhi",
        "each": "each crew", "dadon": "dadon balance", "flags": "flags",
        "season": "Season", "trips": "trips", "arat": "arat total take",
        "net": "season net", "absorbed": "loss absorbed",
        "open": "dadon still open", "none": "none",
        "flagged": "flagged trips",
        "note": "Rates/shares come from your CSV rows; this is a bookkeeping "
                "check, not legal or fisheries advice.",
    },
    "bn": {
        "title": "দাদন হিসাব গার্ড — মৌসুমের হিসাব যাচাই",
        "trip": "ট্রিপ", "boat": "নৌকা", "gross": "মোট বিক্রি", "dist": "ভাগযোগ্য",
        "owner": "মালিক", "crew": "ক্রু পুল", "majhi": "মাঝি",
        "each": "প্রতি ক্রু", "dadon": "দাদন বাকি", "flags": "সতর্কতা",
        "season": "মৌসুম", "trips": "ট্রিপ", "arat": "আড়তের মোট প্রাপ্তি",
        "net": "মৌসুমের নিট", "absorbed": "শোষিত ক্ষতি",
        "open": "দাদন এখনো বাকি", "none": "নেই",
        "flagged": "সতর্কতাযুক্ত ট্রিপ",
        "note": "হার/ভাগ আপনার CSV থেকেই নেওয়া; এটি হিসাব যাচাই, আইনি বা "
                "মৎস্য পরামর্শ নয়।",
    },
}


def money(value: float) -> str:
    return f"Tk {value:,.2f}"


def render_text(report: AuditReport, lang: str = "en") -> str:
    t = LABELS[lang]
    lines = [t["title"], "=" * len(t["title"])]
    for r in report.results:
        lines.append(
            f"{t['trip']} {r.trip.trip_id} | {t['boat']} {r.trip.boat} | "
            f"{t['gross']} {money(r.trip.gross_sale_taka)} | "
            f"{t['dist']} {money(r.distributable_taka)} | "
            f"{t['owner']} {money(r.owner_taka)} | "
            f"{t['crew']} {money(r.crew_pool_taka)} "
            f"({t['majhi']} {money(r.majhi_taka)}, "
            f"{t['each']} {money(r.each_crew_taka)}) | "
            f"{t['dadon']} {money(r.dadon_balance_after_taka)} | "
            f"{t['flags']}: {', '.join(r.flags) if r.flags else t['none']}"
        )
    for s in report.seasons:
        lines.append(
            f"{t['season']} {s.boat}: {s.trips} {t['trips']}, "
            f"{t['gross']} {money(s.gross_sale_taka)}, "
            f"{t['arat']} {money(s.arat_take_taka)}, "
            f"{t['net']} {money(s.season_net_taka)}, "
            f"{t['absorbed']} {money(s.loss_absorbed_taka)}, "
            f"{t['open']} {money(s.dadon_open_taka)}"
        )
    lines.append(f"{t['flagged']}: {len(report.flagged)}/{len(report.results)}")
    lines.append(t["note"])
    return "\n".join(lines)


def render_csv(report: AuditReport) -> str:
    rows = [r.as_dict() for r in report.results]
    if not rows:
        return ""
    for row in rows:
        row["flags"] = ";".join(row["flags"])  # type: ignore[arg-type]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dadon-hisab-guard",
        description="Offline dadon settlement audit for Bangladeshi fishing boats.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit", help="Audit a trips CSV")
    audit.add_argument("csv_path", help="Path to trips CSV, or - for stdin")
    audit.add_argument("--format", choices=("text", "json", "csv"),
                       default="text")
    audit.add_argument("--lang", choices=("en", "bn"), default="en")
    audit.add_argument("--max-deduction-pct", type=float, default=15.0,
                       help="Warn above this commission+per-kg %% of gross")
    audit.add_argument("--long-trip-days", type=int, default=21)
    audit.add_argument("--strict", action="store_true",
                       help="Exit 2 when any trip is flagged")
    args = parser.parse_args(argv)

    try:
        text = sys.stdin.read() if args.csv_path == "-" else open(
            args.csv_path, encoding="utf-8-sig").read()
        trips = load_trips_csv(text)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    report = audit_trips(trips, Policy(
        max_deduction_pct=args.max_deduction_pct,
        long_trip_days=args.long_trip_days,
    ))
    if args.format == "json":
        print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
    elif args.format == "csv":
        print(render_csv(report), end="")
    else:
        print(render_text(report, args.lang))
    if args.strict and report.flagged:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
