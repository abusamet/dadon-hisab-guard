# SPDX-License-Identifier: MIT
import json

import pytest

from dadon_hisab_guard.cli import main, render_csv, render_text
from dadon_hisab_guard.core import (
    Policy, Trip, audit_trip, audit_trips, load_trips_csv, parse_number,
)

HEADER = ("trip_id,boat,majhi,depart_date,return_date,catch_kg,gross_sale_taka,"
          "arat_commission_pct,buyer_commission_pct,per_kg_charge_taka,"
          "fuel_taka,ice_taka,food_taka,other_cost_taka,dadon_taken_taka,"
          "dadon_repaid_taka,owner_share_pct,majhi_shares,crew_count,"
          "crew_advance_taka,majhi_advance_taka,recorded_owner_taka,"
          "recorded_crew_pool_taka\n")


def winning(**over):
    base = dict(trip_id="T1", boat="MV Example", catch_kg=1000,
                gross_sale_taka=1_000_000, arat_commission_pct=5,
                buyer_commission_pct=5, per_kg_charge_taka=10,
                fuel_taka=200_000, ice_taka=50_000, food_taka=40_000,
                other_cost_taka=10_000, owner_share_pct=50, majhi_shares=2,
                crew_count=18)
    base.update(over)
    return Trip(**base)


def test_distributable_and_shares():
    r = audit_trip(winning(), Policy(), 0)
    # 1,000,000 - 50,000 commission - 10,000 per-kg - 300,000 costs
    assert r.distributable_taka == 640_000
    assert r.owner_taka == 320_000
    assert r.crew_pool_taka == 320_000
    assert r.share_unit_taka == 16_000          # 320,000 / (2 + 18)
    assert r.majhi_taka == 32_000               # two shares
    assert r.each_crew_taka == 16_000
    assert r.flags == []


def test_buyer_commission_not_deducted_from_boat():
    r = audit_trip(winning(buyer_commission_pct=7), Policy(), 0)
    assert r.buyer_commission_taka == 70_000
    assert r.distributable_taka == 640_000      # unchanged


def test_losing_trip_commission_still_taken():
    r = audit_trip(winning(gross_sale_taka=200_000), Policy(), 0)
    assert r.distributable_taka < 0
    assert r.owner_taka == 0 and r.crew_pool_taka == 0
    assert "LOSING_TRIP" in r.flags
    assert "COMMISSION_ON_LOSS" in r.flags


def test_break_even_gross():
    r = audit_trip(winning(), Policy(), 0)
    # (10,000 per-kg + 300,000 costs) / 0.95
    assert r.break_even_gross_taka == pytest.approx(310_000 / 0.95)
    at_be = audit_trip(winning(gross_sale_taka=r.break_even_gross_taka),
                       Policy(), 0)
    assert at_be.distributable_taka == pytest.approx(0, abs=0.01)


def test_advance_exceeds_pool():
    r = audit_trip(winning(crew_advance_taka=400_000,
                           majhi_advance_taka=50_000), Policy(), 0)
    assert r.crew_payable_taka == 0
    assert r.crew_advance_shortfall_taka == 80_000
    assert r.majhi_advance_shortfall_taka == 18_000
    assert "ADVANCE_EXCEEDS_POOL" in r.flags
    assert "MAJHI_ADVANCE_EXCEEDS" in r.flags


def test_high_deduction_and_price_per_kg():
    r = audit_trip(winning(arat_commission_pct=12, per_kg_charge_taka=50),
                   Policy(max_deduction_pct=15), 0)
    assert r.deduction_pct == pytest.approx(17.0)
    assert "HIGH_DEDUCTION" in r.flags
    assert r.price_per_kg_taka == 1000


def test_recorded_mismatch():
    r = audit_trip(winning(recorded_owner_taka=300_000), Policy(), 0)
    assert "RECORDED_MISMATCH" in r.flags
    ok = audit_trip(winning(recorded_owner_taka=320_000,
                            recorded_crew_pool_taka=320_000), Policy(), 0)
    assert "RECORDED_MISMATCH" not in ok.flags


def test_missing_sale_and_no_catch():
    assert "MISSING_SALE" in audit_trip(
        winning(gross_sale_taka=0), Policy(), 0).flags
    assert "SALE_WITHOUT_KG" in audit_trip(
        winning(catch_kg=0), Policy(), 0).flags
    assert "NO_CATCH" in audit_trip(
        winning(catch_kg=0, gross_sale_taka=0), Policy(), 0).flags


def test_invalid_shares_and_negative():
    r = audit_trip(winning(owner_share_pct=120, fuel_taka=-1), Policy(), 0)
    assert "SHARES_INVALID" in r.flags
    assert "NEGATIVE_VALUE" in r.flags


def test_dadon_balance_and_season_rollover():
    trips = [
        winning(trip_id="T1", dadon_taken_taka=500_000,
                dadon_repaid_taka=200_000),
        winning(trip_id="T2", gross_sale_taka=200_000,
                dadon_repaid_taka=100_000),
        winning(trip_id="T3", dadon_repaid_taka=50_000),
    ]
    report = audit_trips(trips)
    assert [r.dadon_balance_after_taka for r in report.results] == [
        300_000, 200_000, 150_000]
    assert "DADON_OPEN" in report.results[-1].flags
    season = report.seasons[0]
    assert season.dadon_open_taka == 150_000
    assert season.losing_trips == 1
    assert season.commission_on_loss_taka > 0
    # Winning trips distributed more than the season net: loss absorbed.
    assert season.loss_absorbed_taka == pytest.approx(
        season.distributed_taka - season.season_net_taka)
    assert season.loss_absorbed_taka > 0


def test_dadon_over_repaid():
    r = audit_trip(winning(dadon_repaid_taka=10_000), Policy(), 0)
    assert "DADON_OVER_REPAID" in r.flags


def test_duplicate_trip_id():
    report = audit_trips([winning(), winning()])
    assert "DUPLICATE_TRIP_ID" in report.results[1].flags


def test_dates():
    from datetime import date
    bad = winning(depart_date=date(2026, 8, 10), return_date=date(2026, 8, 1))
    assert "RETURN_BEFORE_DEPART" in audit_trip(bad, Policy(), 0).flags
    long = winning(depart_date=date(2026, 8, 1), return_date=date(2026, 9, 15))
    assert "LONG_TRIP" in audit_trip(long, Policy(), 0).flags


def test_parse_number_bangla_digits():
    assert parse_number("১,২৩৪") == 1234
    assert parse_number("Tk 500") == 500
    assert parse_number("") == 0
    assert parse_number(None) == 0


def test_csv_round_trip_and_errors():
    text = HEADER + ("T1,MV Example,Majhi,2026-08-01,2026-08-12,1000,"
                     "1000000,5,5,10,200000,50000,40000,10000,500000,"
                     "200000,50,2,18,0,0,,\n")
    trips = load_trips_csv(text)
    assert len(trips) == 1 and trips[0].boat == "MV Example"
    with pytest.raises(ValueError):
        load_trips_csv("a,b\n1,2\n")
    with pytest.raises(ValueError):
        load_trips_csv(HEADER + "T1,MV Example,,,,notanumber\n")


def test_renderers_and_cli(tmp_path, capsys):
    report = audit_trips([winning()])
    assert "MV Example" in render_text(report, "en")
    assert "মৌসুম" in render_text(report, "bn")
    assert "trip_id" in render_csv(report)
    json.dumps(report.as_dict())

    path = tmp_path / "trips.csv"
    path.write_text(HEADER + ("T1,MV Example,Majhi,2026-08-01,2026-08-12,"
                              "1000,1000000,5,5,10,200000,50000,40000,10000,"
                              "0,0,50,2,18,0,0,,\n"), encoding="utf-8")
    assert main(["audit", str(path)]) == 0
    assert "Dadon Hisab Guard" in capsys.readouterr().out
    assert main(["audit", str(path), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["flagged_trips"] == 0
    assert main(["audit", str(tmp_path / "missing.csv")]) == 1


def test_cli_strict_exit(tmp_path, capsys):
    path = tmp_path / "trips.csv"
    path.write_text(HEADER + ("T1,MV Example,Majhi,2026-08-01,2026-08-12,"
                              "300,200000,5,5,10,200000,50000,40000,10000,"
                              "0,0,50,2,18,0,0,,\n"), encoding="utf-8")
    assert main(["audit", str(path), "--strict"]) == 2
    capsys.readouterr()
