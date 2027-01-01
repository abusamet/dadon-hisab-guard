# SPDX-License-Identifier: MIT
"""Offline dadon (advance) settlement audit for Bangladeshi fishing boats.

The dadon system finances a hilsa boat in three unwritten layers: an aratdar
(commission agent) advances cash/supplies to the boat owner on condition the
catch is sold through that arat, the owner advances to the majhi (head
boatman), and the majhi advances to the crew.  At landing the arat takes a
percentage commission (often from both seller and buyer) plus sometimes a
per-kg charge, trip costs come out, and what remains is split between the
owner and the crew pool, inside which the majhi traditionally takes more
shares than each crew member.  Commission is earned on a losing trip too,
and a season's losses are carried against its gains.

This module audits a seller/owner-kept CSV of trips against that arithmetic.
It invents no rates: every percentage, charge and share comes from the row
itself, so the same code works whatever a given ghat's custom is.  It is a
bookkeeping check, not legal or fisheries advice, and it never contacts a
network.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, Iterable, List, Optional

BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

NUMERIC_FIELDS = (
    "catch_kg", "gross_sale_taka", "arat_commission_pct",
    "buyer_commission_pct", "per_kg_charge_taka", "fuel_taka", "ice_taka",
    "food_taka", "other_cost_taka", "dadon_taken_taka", "dadon_repaid_taka",
    "owner_share_pct", "majhi_shares", "crew_count", "crew_advance_taka",
    "majhi_advance_taka", "recorded_owner_taka", "recorded_crew_pool_taka",
)


def parse_number(raw: object) -> float:
    """Parse a number that may use Bangla digits, commas or a taka sign."""
    if raw is None:
        return 0.0
    text = str(raw).translate(BANGLA_DIGITS).strip()
    text = text.replace(",", "").replace("৳", "").replace("Tk", "").strip()
    if text in ("", "-", "—"):
        return 0.0
    return float(text)


def parse_date(raw: object) -> Optional[date]:
    text = str(raw or "").strip()
    if not text:
        return None
    return date.fromisoformat(text)


@dataclass
class Policy:
    """User-set warning thresholds.  Defaults are starting points only."""

    max_deduction_pct: float = 15.0   # commission + per-kg charge, % of gross
    long_trip_days: int = 21
    mismatch_tolerance_taka: float = 1.0


@dataclass
class Trip:
    trip_id: str
    boat: str
    majhi: str = ""
    depart_date: Optional[date] = None
    return_date: Optional[date] = None
    catch_kg: float = 0.0
    gross_sale_taka: float = 0.0
    arat_commission_pct: float = 0.0
    buyer_commission_pct: float = 0.0
    per_kg_charge_taka: float = 0.0
    fuel_taka: float = 0.0
    ice_taka: float = 0.0
    food_taka: float = 0.0
    other_cost_taka: float = 0.0
    dadon_taken_taka: float = 0.0
    dadon_repaid_taka: float = 0.0
    owner_share_pct: float = 50.0
    majhi_shares: float = 2.0
    crew_count: float = 0.0
    crew_advance_taka: float = 0.0
    majhi_advance_taka: float = 0.0
    recorded_owner_taka: Optional[float] = None
    recorded_crew_pool_taka: Optional[float] = None

    @classmethod
    def from_row(cls, row: Dict[str, str]) -> "Trip":
        values: Dict[str, object] = {}
        for name in NUMERIC_FIELDS:
            raw = row.get(name)
            if name in ("recorded_owner_taka", "recorded_crew_pool_taka"):
                values[name] = None if raw in (None, "") else parse_number(raw)
            else:
                values[name] = parse_number(raw)
        return cls(
            trip_id=str(row.get("trip_id") or "").strip(),
            boat=str(row.get("boat") or "").strip(),
            majhi=str(row.get("majhi") or "").strip(),
            depart_date=parse_date(row.get("depart_date")),
            return_date=parse_date(row.get("return_date")),
            **values,  # type: ignore[arg-type]
        )


@dataclass
class TripResult:
    trip: Trip
    arat_commission_taka: float
    buyer_commission_taka: float
    per_kg_charge_total_taka: float
    trip_cost_taka: float
    distributable_taka: float
    owner_taka: float
    crew_pool_taka: float
    share_unit_taka: float
    majhi_taka: float
    each_crew_taka: float
    crew_payable_taka: float
    crew_advance_shortfall_taka: float
    majhi_payable_taka: float
    majhi_advance_shortfall_taka: float
    break_even_gross_taka: Optional[float]
    deduction_pct: float
    price_per_kg_taka: Optional[float]
    dadon_balance_after_taka: float
    flags: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, object]:
        t = self.trip
        return {
            "trip_id": t.trip_id, "boat": t.boat, "majhi": t.majhi,
            "depart_date": t.depart_date.isoformat() if t.depart_date else None,
            "return_date": t.return_date.isoformat() if t.return_date else None,
            "catch_kg": round(t.catch_kg, 2),
            "gross_sale_taka": round(t.gross_sale_taka, 2),
            "arat_commission_taka": round(self.arat_commission_taka, 2),
            "buyer_commission_taka": round(self.buyer_commission_taka, 2),
            "per_kg_charge_total_taka": round(self.per_kg_charge_total_taka, 2),
            "trip_cost_taka": round(self.trip_cost_taka, 2),
            "distributable_taka": round(self.distributable_taka, 2),
            "owner_taka": round(self.owner_taka, 2),
            "crew_pool_taka": round(self.crew_pool_taka, 2),
            "majhi_taka": round(self.majhi_taka, 2),
            "each_crew_taka": round(self.each_crew_taka, 2),
            "crew_payable_taka": round(self.crew_payable_taka, 2),
            "crew_advance_shortfall_taka": round(self.crew_advance_shortfall_taka, 2),
            "majhi_payable_taka": round(self.majhi_payable_taka, 2),
            "majhi_advance_shortfall_taka": round(self.majhi_advance_shortfall_taka, 2),
            "break_even_gross_taka": (
                round(self.break_even_gross_taka, 2)
                if self.break_even_gross_taka is not None else None
            ),
            "deduction_pct": round(self.deduction_pct, 2),
            "price_per_kg_taka": (
                round(self.price_per_kg_taka, 2)
                if self.price_per_kg_taka is not None else None
            ),
            "dadon_balance_after_taka": round(self.dadon_balance_after_taka, 2),
            "flags": list(self.flags),
        }


def audit_trip(trip: Trip, policy: Policy, dadon_balance_before: float) -> TripResult:
    flags: List[str] = []
    numeric = [getattr(trip, name) for name in NUMERIC_FIELDS
               if getattr(trip, name) is not None]
    if any(v < 0 for v in numeric):
        flags.append("NEGATIVE_VALUE")
    if not (0 <= trip.owner_share_pct <= 100) or trip.majhi_shares <= 0 \
            or trip.crew_count < 0 or trip.arat_commission_pct >= 100:
        flags.append("SHARES_INVALID")
    if trip.depart_date and trip.return_date:
        if trip.return_date < trip.depart_date:
            flags.append("RETURN_BEFORE_DEPART")
        elif (trip.return_date - trip.depart_date).days > policy.long_trip_days:
            flags.append("LONG_TRIP")
    if trip.catch_kg > 0 and trip.gross_sale_taka <= 0:
        flags.append("MISSING_SALE")
    if trip.catch_kg <= 0 and trip.gross_sale_taka > 0:
        flags.append("SALE_WITHOUT_KG")
    if trip.catch_kg <= 0 and trip.gross_sale_taka <= 0:
        flags.append("NO_CATCH")

    arat_commission = trip.gross_sale_taka * trip.arat_commission_pct / 100.0
    buyer_commission = trip.gross_sale_taka * trip.buyer_commission_pct / 100.0
    per_kg_total = trip.catch_kg * trip.per_kg_charge_taka
    trip_cost = (trip.fuel_taka + trip.ice_taka + trip.food_taka
                 + trip.other_cost_taka)
    distributable = (trip.gross_sale_taka - arat_commission - per_kg_total
                     - trip_cost)

    owner = crew_pool = share_unit = majhi_pay = each_crew = 0.0
    if distributable > 0:
        owner = distributable * trip.owner_share_pct / 100.0
        crew_pool = distributable - owner
        total_shares = trip.majhi_shares + trip.crew_count
        if total_shares > 0:
            share_unit = crew_pool / total_shares
            majhi_pay = share_unit * trip.majhi_shares
            each_crew = share_unit if trip.crew_count > 0 else 0.0
    else:
        flags.append("LOSING_TRIP")
        if arat_commission > 0 or per_kg_total > 0:
            flags.append("COMMISSION_ON_LOSS")

    crew_payable = max(crew_pool - trip.crew_advance_taka, 0.0)
    crew_shortfall = max(trip.crew_advance_taka - crew_pool, 0.0)
    if crew_shortfall > 0:
        flags.append("ADVANCE_EXCEEDS_POOL")
    majhi_payable = max(majhi_pay - trip.majhi_advance_taka, 0.0)
    majhi_shortfall = max(trip.majhi_advance_taka - majhi_pay, 0.0)
    if majhi_shortfall > 0:
        flags.append("MAJHI_ADVANCE_EXCEEDS")

    keep_rate = 1.0 - trip.arat_commission_pct / 100.0
    break_even = ((per_kg_total + trip_cost) / keep_rate
                  if keep_rate > 0 else None)

    deduction_pct = (100.0 * (arat_commission + per_kg_total)
                     / trip.gross_sale_taka) if trip.gross_sale_taka > 0 else 0.0
    if deduction_pct > policy.max_deduction_pct:
        flags.append("HIGH_DEDUCTION")

    if trip.recorded_owner_taka is not None and abs(
            trip.recorded_owner_taka - owner) > policy.mismatch_tolerance_taka:
        flags.append("RECORDED_MISMATCH")
    if trip.recorded_crew_pool_taka is not None and abs(
            trip.recorded_crew_pool_taka - crew_pool) > policy.mismatch_tolerance_taka:
        if "RECORDED_MISMATCH" not in flags:
            flags.append("RECORDED_MISMATCH")

    dadon_balance = (dadon_balance_before + trip.dadon_taken_taka
                     - trip.dadon_repaid_taka)
    if dadon_balance < -policy.mismatch_tolerance_taka:
        flags.append("DADON_OVER_REPAID")

    return TripResult(
        trip=trip,
        arat_commission_taka=arat_commission,
        buyer_commission_taka=buyer_commission,
        per_kg_charge_total_taka=per_kg_total,
        trip_cost_taka=trip_cost,
        distributable_taka=distributable,
        owner_taka=owner,
        crew_pool_taka=crew_pool,
        share_unit_taka=share_unit,
        majhi_taka=majhi_pay,
        each_crew_taka=each_crew,
        crew_payable_taka=crew_payable,
        crew_advance_shortfall_taka=crew_shortfall,
        majhi_payable_taka=majhi_payable,
        majhi_advance_shortfall_taka=majhi_shortfall,
        break_even_gross_taka=break_even,
        deduction_pct=deduction_pct,
        price_per_kg_taka=(trip.gross_sale_taka / trip.catch_kg
                           if trip.catch_kg > 0 else None),
        dadon_balance_after_taka=dadon_balance,
        flags=flags,
    )


@dataclass
class BoatSeason:
    boat: str
    trips: int = 0
    gross_sale_taka: float = 0.0
    arat_take_taka: float = 0.0        # seller + buyer commission + per-kg
    trip_cost_taka: float = 0.0
    season_net_taka: float = 0.0       # sum of distributable, losses included
    distributed_taka: float = 0.0      # owner + crew pool on winning trips
    owner_taka: float = 0.0
    crew_pool_taka: float = 0.0
    losing_trips: int = 0
    commission_on_loss_taka: float = 0.0
    dadon_taken_taka: float = 0.0
    dadon_repaid_taka: float = 0.0
    dadon_open_taka: float = 0.0
    crew_advance_shortfall_taka: float = 0.0

    @property
    def loss_absorbed_taka(self) -> float:
        """Distributed on winning trips minus true season net.

        When losses are carried inside the season this is the amount the
        winning-trip payouts exceed what the season actually earned.
        """
        return max(self.distributed_taka - self.season_net_taka, 0.0)

    def as_dict(self) -> Dict[str, object]:
        data = {k: (round(v, 2) if isinstance(v, float) else v)
                for k, v in self.__dict__.items()}
        data["loss_absorbed_taka"] = round(self.loss_absorbed_taka, 2)
        return data


@dataclass
class AuditReport:
    results: List[TripResult]
    seasons: List[BoatSeason]

    @property
    def flagged(self) -> List[TripResult]:
        return [r for r in self.results if r.flags]

    def as_dict(self) -> Dict[str, object]:
        return {
            "trips": [r.as_dict() for r in self.results],
            "seasons": [s.as_dict() for s in self.seasons],
            "flagged_trips": len(self.flagged),
        }


def audit_trips(trips: Iterable[Trip], policy: Optional[Policy] = None) -> AuditReport:
    policy = policy or Policy()
    ordered = sorted(
        trips,
        key=lambda t: (t.boat, t.return_date or t.depart_date or date.min,
                       t.trip_id),
    )
    seen_ids = set()
    balances: Dict[str, float] = {}
    seasons: Dict[str, BoatSeason] = {}
    results: List[TripResult] = []
    for trip in ordered:
        balance_before = balances.get(trip.boat, 0.0)
        result = audit_trip(trip, policy, balance_before)
        if trip.trip_id and trip.trip_id in seen_ids:
            result.flags.append("DUPLICATE_TRIP_ID")
        seen_ids.add(trip.trip_id)
        balances[trip.boat] = result.dadon_balance_after_taka
        results.append(result)

        season = seasons.setdefault(trip.boat, BoatSeason(boat=trip.boat))
        season.trips += 1
        season.gross_sale_taka += trip.gross_sale_taka
        season.arat_take_taka += (result.arat_commission_taka
                                  + result.buyer_commission_taka
                                  + result.per_kg_charge_total_taka)
        season.trip_cost_taka += result.trip_cost_taka
        season.season_net_taka += result.distributable_taka
        season.distributed_taka += result.owner_taka + result.crew_pool_taka
        season.owner_taka += result.owner_taka
        season.crew_pool_taka += result.crew_pool_taka
        season.dadon_taken_taka += trip.dadon_taken_taka
        season.dadon_repaid_taka += trip.dadon_repaid_taka
        season.dadon_open_taka = result.dadon_balance_after_taka
        season.crew_advance_shortfall_taka += result.crew_advance_shortfall_taka
        if result.distributable_taka <= 0:
            season.losing_trips += 1
            season.commission_on_loss_taka += (
                result.arat_commission_taka + result.per_kg_charge_total_taka)
    for result in results:
        season = seasons[result.trip.boat]
        if season.dadon_open_taka > policy.mismatch_tolerance_taka \
                and result is [r for r in results
                               if r.trip.boat == result.trip.boat][-1]:
            if "DADON_OPEN" not in result.flags:
                result.flags.append("DADON_OPEN")
    return AuditReport(results=results,
                       seasons=[seasons[k] for k in sorted(seasons)])


def load_trips_csv(text: str) -> List[Trip]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("CSV has no header row")
    missing = {"trip_id", "boat"} - {f.strip() for f in reader.fieldnames if f}
    if missing:
        raise ValueError(f"CSV missing required columns: {sorted(missing)}")
    trips = []
    for line, row in enumerate(reader, start=2):
        if not row or all(not (v or "").strip() for v in row.values()):
            continue
        try:
            trips.append(Trip.from_row({(k or "").strip(): (v or "")
                                        for k, v in row.items()}))
        except ValueError as exc:
            raise ValueError(f"line {line}: {exc}") from exc
    return trips
