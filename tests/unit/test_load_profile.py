"""AK-25, AK-26: load mode (profile without storage) in the calculation core."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.netzentgelt_rechner.calc import (
    CalcError,
    Hour,
    build_days,
    evaluate,
)

BERLIN = ZoneInfo("Europe/Berlin")
START = date(2026, 1, 1)
N_DAYS = 210


def _ts(day: date, hour: int) -> datetime:
    return (
        datetime(day.year, day.month, day.day, tzinfo=BERLIN) + timedelta(hours=hour)
    ).astimezone(UTC)


def _profile(
    n_days: int = N_DAYS,
) -> tuple[dict, dict, dict, dict, dict]:
    """Synthetic year without any storage: load, pv, grid import/export and spot, per UTC hour."""
    imp: dict[datetime, float | None] = {}
    exp: dict[datetime, float | None] = {}
    load: dict[datetime, float | None] = {}
    pv: dict[datetime, float | None] = {}
    spot: dict[datetime, float | None] = {}
    for i in range(n_days):
        day = START + timedelta(days=i)
        for h in range(24):
            ts = _ts(day, h)
            lo = 0.4 + (0.8 if 17 <= h <= 21 else 0.0)
            sun = 2.0 if 10 <= h <= 14 else 0.0
            n = lo - sun
            load[ts], pv[ts] = lo, sun
            imp[ts], exp[ts] = max(0.0, n), max(0.0, -n)
            spot[ts] = 0.05 + (0.08 if 17 <= h <= 20 else 0.0) + 0.01 * (i % 5)
    return imp, exp, load, pv, spot


def test_identity_without_storage(params, windows):  # AK-25 (a)
    imp, exp, load, pv, spot = _profile()
    plain = evaluate(build_days(imp, exp, spot, BERLIN), params, windows, ref_year=2026)
    mode = evaluate(
        build_days(imp, exp, spot, BERLIN, load=load, pv=pv), params, windows, ref_year=2026
    )
    for name, expected in plain.szenarien.items():
        got = mode.szenarien[name]
        assert got.passiv == pytest.approx(expected.passiv)
        assert got.speicher == pytest.approx(expected.speicher)
        assert got.erweiterung == pytest.approx(expected.erweiterung)
        assert got.mehrwert == pytest.approx(expected.mehrwert)
    assert plain.modus == "messprofil"
    assert mode.modus == "hauslast"


def test_basis_has_mode_and_yearly_energy(params, windows):  # AK-26
    imp, exp, load, pv, spot = _profile()
    result = evaluate(
        build_days(imp, exp, spot, BERLIN, load=load, pv=pv), params, windows, ref_year=2026
    )
    scale = 365.0 / N_DAYS
    basis = result.to_dict()["basis"]
    assert basis["modus"] == "hauslast"
    assert basis["verbrauch_kwh"] == pytest.approx(
        sum(v for v in load.values() if v) * scale, abs=0.1
    )
    assert basis["pv_kwh"] == pytest.approx(sum(v for v in pv.values() if v) * scale, abs=0.1)
    plain = evaluate(build_days(imp, exp, spot, BERLIN), params, windows, ref_year=2026)
    assert plain.to_dict()["basis"]["modus"] == "messprofil"
    assert "verbrauch_kwh" not in plain.to_dict()["basis"]


def _with_existing_storage(imp, exp, load, pv, kwh: float = 5.0):
    """Net meter profile of a house whose storage charges from surplus and covers the evening."""
    imp2: dict[datetime, float | None] = {}
    exp2: dict[datetime, float | None] = {}
    level = 0.0
    for ts in sorted(load):
        n = (load[ts] or 0.0) - (pv[ts] or 0.0)
        if n < 0:
            put = min(-n, kwh - level)
            level += put
            n += put
        else:
            take = min(n, level)
            level -= take
            n -= take
        imp2[ts], exp2[ts] = max(0.0, n), max(0.0, -n)
    return imp2, exp2


def test_existing_storage_is_not_double_counted(params, windows):  # AK-25 (b)
    imp, exp, load, pv, spot = _profile()
    imp_m, exp_m = _with_existing_storage(imp, exp, load, pv)
    p = replace(params, flex_kwh=5.0, power_kw=5.0, extra_kwh=5.0, extra_power_kw=5.0)
    measured = evaluate(build_days(imp_m, exp_m, spot, BERLIN), p, windows, ref_year=2026)
    mode = evaluate(
        build_days(imp_m, exp_m, spot, BERLIN, load=load, pv=pv), p, windows, ref_year=2026
    )
    for name in measured.szenarien:
        m, h = measured.szenarien[name], mode.szenarien[name]
        assert h.passiv == pytest.approx(m.passiv)  # passive is measured at the meter in both
        # the extension finds more to do on the profile without storage
        assert h.mehrwert >= m.mehrwert - 1e-9


def test_invariants(params, windows):  # AK-25 (c)
    imp, exp, load, pv, spot = _profile()
    imp_m, exp_m = _with_existing_storage(imp, exp, load, pv)
    result = evaluate(
        build_days(imp_m, exp_m, spot, BERLIN, load=load, pv=pv), params, windows, ref_year=2026
    )
    for s in result.szenarien.values():
        assert s.erweiterung >= s.speicher - 1e-9
        assert s.mehrwert >= -1e-9


def test_without_storage_speicher_equals_erweiterung(params, windows):  # AK-25 (c)
    imp, exp, load, pv, spot = _profile()
    imp_m, exp_m = _with_existing_storage(imp, exp, load, pv)
    p = replace(params, flex_kwh=0.0, extra_kwh=0.0)
    result = evaluate(
        build_days(imp_m, exp_m, spot, BERLIN, load=load, pv=pv), p, windows, ref_year=2026
    )
    for s in result.szenarien.values():
        assert s.speicher == pytest.approx(s.erweiterung)
        assert s.mehrwert == pytest.approx(0.0)
        # without any storage, 'speicher' is today's operation: passive + the measured-vs-bare gap
        assert s.speicher != pytest.approx(s.passiv)  # the real storage already saves money


def test_hour_defaults_keep_measured_profile():  # AK-25 (a)
    h = Hour(0, 1.0, 0.0, 0.1)
    assert h.imp0 is None
    assert h.exp0 is None


# --- data gaps (AK-26) -----------------------------------------------------------------


def _drop(series: dict, day: date, hour: int, value) -> dict:
    out = dict(series)
    ts = _ts(day, hour)
    if value == "missing":
        del out[ts]
    else:
        out[ts] = value
    return out


@pytest.mark.parametrize("bad", ["missing", None, math.nan, math.inf])
@pytest.mark.parametrize("which", ["load", "pv"])
def test_gap_discards_the_whole_day(which, bad):  # AK-26
    imp, exp, load, pv, spot = _profile(5)
    day = START + timedelta(days=2)
    if which == "load":
        load = _drop(load, day, 7, bad)
    else:
        pv = _drop(pv, day, 7, bad)
    days = build_days(imp, exp, spot, BERLIN, load=load, pv=pv)
    assert day not in days
    assert len(days) == 4  # all other days stay, nothing is filled with 0


@pytest.mark.parametrize("which", ["load", "pv"])
def test_negative_hour_counts_as_zero_and_keeps_the_day(which):  # AK-26
    imp, exp, load, pv, spot = _profile(5)
    day = START + timedelta(days=2)
    if which == "load":
        load = _drop(load, day, 7, -0.5)
    else:
        pv = _drop(pv, day, 7, -0.5)
    days = build_days(imp, exp, spot, BERLIN, load=load, pv=pv)
    assert len(days) == 5
    hour = days[day][7]
    if which == "load":
        assert hour.load == 0.0
        assert hour.imp0 == 0.0 and hour.exp0 == pytest.approx(pv[_ts(day, 7)])
    else:
        assert hour.pv == 0.0
        assert hour.imp0 == pytest.approx(load[_ts(day, 7)]) and hour.exp0 == 0.0


def test_hauslast_hours_carry_the_bare_profile():  # AK-25
    imp, exp, load, pv, spot = _profile(2)
    days = build_days(imp, exp, spot, BERLIN, load=load, pv=pv)
    noon = days[START][12]
    assert noon.imp0 == 0.0
    assert noon.exp0 == pytest.approx(1.6)
    evening = days[START][18]
    assert evening.imp0 == pytest.approx(1.2)
    assert evening.exp0 == 0.0


def test_only_one_of_load_and_pv_is_a_programming_error():  # AK-24
    imp, exp, load, pv, spot = _profile(2)
    with pytest.raises(ValueError):
        build_days(imp, exp, spot, BERLIN, load=load)
    with pytest.raises(ValueError):
        build_days(imp, exp, spot, BERLIN, pv=pv)


def test_too_few_days_names_load_and_pv(params, windows):  # AK-26
    imp, exp, load, pv, spot = _profile(10)
    days = build_days(imp, exp, spot, BERLIN, load=load, pv=pv)
    with pytest.raises(CalcError, match="Verbrauch und PV-Erzeugung") as err:
        evaluate(days, params, windows, ref_year=2026)
    assert "10" in str(err.value)
    assert "200" in str(err.value)
    plain = build_days(imp, exp, spot, BERLIN)
    with pytest.raises(CalcError) as err2:
        evaluate(plain, params, windows, ref_year=2026)
    assert "Verbrauch" not in str(err2.value)
