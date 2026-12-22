"""Scenario prices, daily storage optimisation and yearly evaluation (pure)."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timedelta, tzinfo

from .fees import TariffWindow, day_stages, price, project_day, quarter_of, stage
from .models import CalcError, Hour, Params, Result, ScenarioResult

SCENARIOS = ("modul3", "dynamisch", "kombination", "go", "go_modul3")
MIN_DAYS = 200
_EPS = 1e-12  # tolerance for the connection limits


def go_window(p: Params, hour: int) -> bool:
    """True if ``hour`` lies in the daily cheap window of the window tariff (AK-28)."""
    start, end = p.go_from, p.go_to
    if start < end:
        return start <= hour < end
    if start > end:  # across midnight
        return hour >= start or hour < end
    return False


def _scenario_price(scenario: str, p: Params, netz: float, spot: float, hour: int = 0) -> float:
    """Gross price per imported kWh in EUR for a given grid fee ``netz`` (docs/01 §4)."""
    if scenario in ("go", "go_modul3"):
        go = p.go_low if go_window(p, hour) else p.go_high
        return go if scenario == "go" else go - p.st + netz
    if scenario == "heute":
        return p.fixed
    if scenario == "modul3":
        e_fix = p.fixed - p.st - p.levies
        return e_fix + netz + p.levies
    if scenario == "dynamisch":
        return (spot + p.markup) * p.vat + p.st + p.levies
    if scenario == "kombination":
        return (spot + p.markup) * p.vat + netz + p.levies
    raise ValueError(f"unknown scenario: {scenario!r}")


def import_price(
    scenario: str,
    p: Params,
    windows: Sequence[TariffWindow],
    day: date,
    hour: int,
    spot: float,
) -> float:
    """Gross price per imported kWh in EUR for a local date and hour (docs/01 §4)."""
    netz = price(stage(windows, day, hour), quarter_of(day), p)
    return _scenario_price(scenario, p, netz, spot, hour)


def _finite(value: float | None) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return value


def build_days(
    imp: Mapping[datetime, float | None],
    exp: Mapping[datetime, float | None],
    spot: Mapping[datetime, float | None],
    tz: tzinfo,
    *,
    load: Mapping[datetime, float | None] | None = None,
    pv: Mapping[datetime, float | None] | None = None,
) -> dict[date, list[Hour]]:
    """Group hourly rows by local day; keep only complete days (23, 24 or 25 hours).

    Keys are timezone-aware hour starts. Hours without a price are skipped, missing or
    negative consumption counts as 0.

    Load mode (AK-25, AK-26): with ``load`` and ``pv`` the profile without storage
    ``n = load - pv`` is added to every hour (``imp0``/``exp0``). A missing or non-finite
    load or PV hour discards the whole day (nothing is filled with 0); a negative value
    (counter reset, skewed source counters) counts as 0.
    """
    if (load is None) != (pv is None):
        raise ValueError("load and pv must be given together")
    days: dict[date, list[Hour]] = defaultdict(list)
    broken: set[date] = set()
    for ts in sorted(spot):
        s = _finite(spot[ts])
        if s is None:
            continue
        local = ts.astimezone(tz)
        i = max(0.0, _finite(imp.get(ts)) or 0.0)
        e = max(0.0, _finite(exp.get(ts)) or 0.0)
        if load is None or pv is None:
            days[local.date()].append(Hour(local.hour, i, e, s))
            continue
        lo = _finite(load.get(ts))
        sun = _finite(pv.get(ts))
        if lo is None or sun is None:
            broken.add(local.date())
            continue
        lo, sun = max(0.0, lo), max(0.0, sun)
        n = lo - sun
        days[local.date()].append(Hour(local.hour, i, e, s, max(0.0, n), max(0.0, -n), lo, sun))
    return {d: hours for d, hours in days.items() if len(hours) in (23, 24, 25) and d not in broken}


def chains(days: Mapping[date, object]) -> list[list[date]]:
    """Group days into chains of consecutive calendar days (AK-27); a gap starts a new chain."""
    result: list[list[date]] = []
    for day in sorted(days):
        if result and day - result[-1][-1] == timedelta(days=1):
            result[-1].append(day)
        else:
            result.append([day])
    return result


def dp_day(
    cbuy: Sequence[float],
    fi: Sequence[float],
    imp: Sequence[float],
    exp: Sequence[float],
    cap_kwh: float,
    p: Params,
    *,
    power_kw: float | None = None,
    pause: Callable[[], None] | None = None,
) -> float:
    """Minimal extra cost of a chain of days with ``cap_kwh`` storage (<= 0 means profit). Exact DP.

    The lists span the whole chain (AK-27): the fill level carries over midnight, the chain
    starts empty and its end is not valued. ``power_kw`` (default ``p.power_kw``) limits
    charging and discharging per hour (AK-22). ``pause`` is called every 24 hours.
    """
    q = p.step
    n = int(cap_kwh / q + 1e-9)
    if n <= 0:
        return 0.0
    eta = math.sqrt(p.eta_rt)
    pmax = p.power_kw if power_kw is None else power_kw
    kc = max(1, int(pmax * eta / q))  # max charge steps per hour (stored energy)
    kd = max(1, int(pmax / (eta * q)))  # max discharge steps per hour
    hours = len(cbuy)
    value = [0.0] * (n + 1)
    for h in range(hours - 1, -1, -1):
        if pause is not None and h % 24 == 0:
            pause()
        row: dict[int, float] = {0: 0.0}
        # grid connection (AK-19): headroom per hour in kWh, none if unlimited; k = 0 stays allowed
        import_room = max(0.0, p.grid_import_kw - imp[h]) if p.grid_import_kw else math.inf
        export_room = max(0.0, p.grid_export_kw - exp[h]) if p.grid_export_kw else math.inf
        for k in range(1, kc + 1):
            bus = k * q / eta
            ab = min(exp[h], bus)
            if bus - ab > import_room + _EPS:
                row[k] = math.inf
                continue
            row[k] = (bus - ab) * cbuy[h] + ab * fi[h] + p.wear * k * q
        for k in range(1, kd + 1):
            d = k * q * eta
            use = min(d, imp[h])
            if d - use > export_room + _EPS:
                row[-k] = math.inf
                continue
            row[-k] = -use * cbuy[h] - (d - use) * fi[h] + p.wear * k * q
        nxt = [0.0] * (n + 1)
        for e in range(n + 1):
            nxt[e] = min(row[k] + value[e + k] for k in range(-min(kd, e), min(kc, n - e) + 1))
        value = nxt
    return value[0]


def evaluate(
    days: Mapping[date, Sequence[Hour]],
    p: Params,
    windows: Sequence[TariffWindow],
    *,
    ref_year: int,
    pause: Callable[[], None] | None = None,
    min_days: int = MIN_DAYS,
) -> Result:
    """Savings per scenario in EUR/year against today's fixed price.

    Tariff windows are applied by day and month only: every day is mapped to ``ref_year`` (AK-16).
    ``pause`` is called after every optimisation (and every day) so that the caller can yield
    the CPU or cancel (by raising) a long run.
    """
    n_days = len(days)
    load_mode = any(x.imp0 is not None for hrs in days.values() for x in hrs)
    if n_days < min_days:
        what = "Preisen, Verbrauch und PV-Erzeugung" if load_mode else "Preisen"
        raise CalcError(
            f"Nur {n_days} vollständige Tage mit {what} vorhanden, nötig sind {min_days}."
        )
    acc: dict[str, float] = defaultdict(float)
    for chain in chains(days):
        imp: list[float] = []
        exp: list[float] = []
        imp0: list[float] = []  # profile the optimiser works on (without storage in load mode)
        exp0: list[float] = []
        fi: list[float] = []
        cbs: dict[str, list[float]] = {s: [] for s in SCENARIOS}
        for day in chain:
            hrs = days[day]
            proj = project_day(day, ref_year)
            quarter = quarter_of(proj)
            stages = day_stages(windows, proj)
            netz = [price(stages[x.h], quarter, p) for x in hrs]
            d_imp = [x.imp for x in hrs]
            d_exp = [x.exp for x in hrs]
            d_imp0 = [x.imp if x.imp0 is None else x.imp0 for x in hrs]
            d_exp0 = [x.exp if x.exp0 is None else x.exp0 for x in hrs]
            acc["imp"] += sum(d_imp)
            acc["exp"] += sum(d_exp)
            acc["load"] += sum(x.load or 0.0 for x in hrs)
            acc["pv"] += sum(x.pv or 0.0 for x in hrs)
            imp += d_imp
            exp += d_exp
            imp0 += d_imp0
            exp0 += d_exp0
            d_fi = [p.feedin if x.spot >= 0 else 0.0 for x in hrs]
            fi += d_fi
            for s in SCENARIOS:
                cb = [_scenario_price(s, p, n, x.spot, x.h) for n, x in zip(netz, hrs, strict=True)]
                cbs[s] += cb
                acc[s + "_pass"] += sum(i * (p.fixed - c) for i, c in zip(d_imp, cb, strict=True))
                if load_mode:  # today's operation vs. no storage at all (docs/01 §6a)
                    real = sum(
                        i * c - e * f for i, e, c, f in zip(d_imp, d_exp, cb, d_fi, strict=True)
                    )
                    bare = sum(
                        i * c - e * f for i, e, c, f in zip(d_imp0, d_exp0, cb, d_fi, strict=True)
                    )
                    acc[s + "_gap"] += real - bare
            acc["spot_sum"] += sum(x.spot for x in hrs)
            acc["spot_n"] += len(hrs)
            if pause is not None:
                pause()
        for s in SCENARIOS:
            acc[s + "_flex"] += -dp_day(cbs[s], fi, imp0, exp0, p.flex_kwh, p, pause=pause)
            acc[s + "_ext"] += -dp_day(
                cbs[s],
                fi,
                imp0,
                exp0,
                p.flex_kwh + p.extra_kwh,
                p,
                power_kw=p.power_kw + p.extra_power_kw,
                pause=pause,
            )
            if pause is not None:
                pause()
    scale = 365.0 / n_days
    base = {
        "modul3": p.rebate - p.m3_base_delta,
        "dynamisch": -p.dyn_base,
        "kombination": p.rebate - p.dyn_base - p.m3_base_delta,
        "go": 0.0,
        "go_modul3": p.rebate - p.m3_base_delta,
    }
    scenarios: dict[str, ScenarioResult] = {}
    for s in SCENARIOS:
        passive = acc[s + "_pass"] * scale + base[s]
        mehrwert = (acc[s + "_ext"] - acc[s + "_flex"]) * scale
        scenarios[s] = ScenarioResult(
            passiv=passive,
            speicher=passive + (acc[s + "_gap"] + acc[s + "_flex"]) * scale,
            erweiterung=passive + (acc[s + "_gap"] + acc[s + "_ext"]) * scale,
            mehrwert=mehrwert,
            amortisation_jahre=p.invest / mehrwert if mehrwert > 1.0 else None,
        )
    return Result(
        tage=n_days,
        bezug_kwh=acc["imp"] * scale,
        einspeisung_kwh=acc["exp"] * scale,
        boersenmittel=acc["spot_sum"] / acc["spot_n"],
        modul1=p.rebate,
        szenarien=scenarios,
        modus="hauslast" if load_mode else "messprofil",
        verbrauch_kwh=acc["load"] * scale if load_mode else None,
        pv_kwh=acc["pv"] * scale if load_mode else None,
    )
