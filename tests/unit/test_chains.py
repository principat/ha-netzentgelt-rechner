"""AK-27: the storage fill level carries over midnight (chains of consecutive days)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from test_dp_bruteforce import brute

from custom_components.netzentgelt_rechner.calc import (
    Hour,
    TariffWindow,
    chains,
    dp_day,
    evaluate,
)

D1 = date(2026, 1, 10)


def _surplus_day(day_exp_hour: int = 12, kwh: float = 3.0) -> list[Hour]:
    return [Hour(h, 0.0, kwh if h == day_exp_hour else 0.0, 0.10) for h in range(24)]


def _morning_day(kwh: float = 3.0) -> list[Hour]:
    return [Hour(h, kwh if h == 7 else 0.0, 0.0, 0.10) for h in range(24)]


def _gain(result, scenario: str = "modul3") -> float:
    s = result.szenarien[scenario]
    return s.speicher - s.passiv


# --- chains() --------------------------------------------------------------------------


def test_chains_groups_consecutive_days():  # AK-27 (c)
    days = {D1 + timedelta(days=i): [] for i in (0, 1, 2, 4, 5, 9)}
    assert chains(days) == [
        [D1, D1 + timedelta(days=1), D1 + timedelta(days=2)],
        [D1 + timedelta(days=4), D1 + timedelta(days=5)],
        [D1 + timedelta(days=9)],
    ]


def test_chains_sorts_and_handles_empty_and_dst():  # AK-27 (c)
    assert chains({}) == []
    spring = [date(2026, 3, 30), date(2026, 3, 28), date(2026, 3, 29)]  # DST switch on the 29th
    assert chains({day: [] for day in spring}) == [sorted(spring)]


# --- carry-over in evaluate ------------------------------------------------------------


def test_surplus_is_carried_into_the_next_morning(params, windows):  # AK-27 (a)
    p = replace(params, eta_rt=1.0)
    consecutive = {D1: _surplus_day(), D1 + timedelta(days=1): _morning_day()}
    apart = {D1: _surplus_day(), D1 + timedelta(days=2): _morning_day()}
    chained = evaluate(consecutive, p, windows, ref_year=2026, min_days=1)
    split = evaluate(apart, p, windows, ref_year=2026, min_days=1)
    assert chained.szenarien["modul3"].passiv == pytest.approx(split.szenarien["modul3"].passiv)
    assert _gain(chained) > _gain(split) + 10  # 3 kWh shifted overnight, scaled to a year


def test_a_gap_day_starts_a_new_chain(params, windows):  # AK-27 (d)
    p = replace(params, eta_rt=1.0)
    apart = {D1: _surplus_day(), D1 + timedelta(days=2): _morning_day()}
    result = evaluate(apart, p, windows, ref_year=2026, min_days=1)
    # day 1 can only feed in (nothing to discharge into), day 2 starts empty: no gain from carry
    assert _gain(result, "dynamisch") == pytest.approx(0.0, abs=1e-9)


def test_no_day_without_import_is_skipped(params, windows):  # AK-27 (e)
    # the first day has no import at all but is the only source of energy for day 2
    p = replace(params, eta_rt=1.0)
    chained = evaluate(
        {D1: _surplus_day(), D1 + timedelta(days=1): _morning_day()},
        p,
        windows,
        ref_year=2026,
        min_days=1,
    )
    assert _gain(chained, "dynamisch") > 0


def test_pause_is_called_during_a_long_chain(params, windows):  # AK-7, AK-27
    calls: list[int] = []
    days = {D1 + timedelta(days=i): _morning_day() for i in range(4)}
    evaluate(days, params, windows, ref_year=2026, pause=lambda: calls.append(1), min_days=1)
    assert len(calls) >= 4  # at least once per day of the chain, so the loop can yield


# --- Standardstufe arbitrage (NT -> S) --------------------------------------------------


def test_standard_stage_arbitrage_counts(params):  # AK-27, docs/01 §6
    # only a night (NT) window, no HT: the day's other hours are Standardstufe, ~6 ct dearer
    night_only = [TariffWindow("N", date(2026, 1, 1), date(2026, 12, 31), 23, 5)]
    p = replace(params, eta_rt=1.0)  # without losses, the whole spread is gained
    day = [Hour(h, 1.0, 0.0, 0.10) for h in range(24)]
    result = evaluate(
        {D1 + timedelta(days=i): list(day) for i in range(3)},
        p,
        night_only,
        ref_year=2026,
        min_days=1,
    )
    assert _gain(result, "modul3") > 0.0  # NT -> S moves energy even without a HT window
    lossy = evaluate(
        {D1 + timedelta(days=i): list(day) for i in range(3)},
        params,
        night_only,
        ref_year=2026,
        min_days=1,
    )
    assert _gain(lossy, "modul3") < _gain(result, "modul3")  # round-trip losses eat the spread


# --- DP over a chain equals brute force -------------------------------------------------

HOURS = 3  # per day, two days
prices = st.lists(st.floats(0.0, 0.6), min_size=2 * HOURS, max_size=2 * HOURS)
energy = st.lists(st.floats(0.0, 2.0), min_size=2 * HOURS, max_size=2 * HOURS)
feed = st.lists(st.sampled_from([0.0, 0.0629]), min_size=2 * HOURS, max_size=2 * HOURS)
_SETTINGS = settings(
    max_examples=1000,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
)


@_SETTINGS
@given(cb=prices, fi=feed, imp=energy, exp=energy, cap=st.sampled_from([2.0, 3.0]))
def test_chain_dp_equals_bruteforce(params, cb, fi, imp, exp, cap):  # AK-27 (d), AK-4
    p = replace(params, power_kw=cap)
    assert abs(dp_day(cb, fi, imp, exp, cap, p) - brute(cb, fi, imp, exp, cap, p)) < 1e-9


@_SETTINGS
@given(
    cb=prices,
    fi=feed,
    imp=energy,
    exp=energy,
    grid_import=st.sampled_from([0.0, 0.5, 2.5]),
    grid_export=st.sampled_from([0.0, 0.5, 2.5]),
)
def test_chain_dp_with_limits_never_worse_than_split(
    params, cb, fi, imp, exp, grid_import, grid_export
):  # AK-27 (d): carrying the fill level is never worse than emptying at midnight
    p = replace(params, power_kw=2.0, grid_import_kw=grid_import, grid_export_kw=grid_export)
    whole = dp_day(cb, fi, imp, exp, 2.0, p)
    parts = dp_day(cb[:HOURS], fi[:HOURS], imp[:HOURS], exp[:HOURS], 2.0, p) + dp_day(
        cb[HOURS:], fi[HOURS:], imp[HOURS:], exp[HOURS:], 2.0, p
    )
    assert whole <= parts + 1e-9
    assert abs(whole - brute(cb, fi, imp, exp, 2.0, p)) < 1e-9
