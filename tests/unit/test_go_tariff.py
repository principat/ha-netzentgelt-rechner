"""AK-28: tariff with a cheap daily window (e.g. Octopus Go), without and with module 3."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest

from custom_components.netzentgelt_rechner.calc import Hour, evaluate, go_window, import_price

DAY = date(2026, 1, 15)  # Q1 -> default windows: hour 0 NT, hour 11 HT, hour 6 ST


def _days(hours: list[Hour], n: int = 210) -> dict[date, list[Hour]]:
    return {date(2026, 1, 1) + timedelta(days=i): list(hours) for i in range(n)}


@pytest.mark.parametrize(
    ("start", "end", "inside", "outside"),
    [
        (0, 5, [0, 4], [5, 12, 23]),
        (22, 6, [22, 23, 0, 5], [6, 12, 21]),  # across midnight
        (3, 3, [], [0, 3, 12]),  # equal: no window
        (0, 24, list(range(24)), []),  # whole day
        (23, 24, [23], [0, 22]),
    ],
)
def test_window(params, start, end, inside, outside):  # AK-28 (a)
    p = replace(params, go_from=start, go_to=end)
    assert all(go_window(p, h) for h in inside)
    assert not any(go_window(p, h) for h in outside)


def test_prices_by_hand(params, windows):  # AK-28 (a), (b)
    # go_low 0.20 in hours 0-4, go_high 0.341 otherwise; st 0.1106, nt 0.0441, ht 0.1607
    assert import_price("go", params, windows, DAY, 0, 0.1) == pytest.approx(0.20)
    assert import_price("go", params, windows, DAY, 11, 0.1) == pytest.approx(0.341)
    assert import_price("go_modul3", params, windows, DAY, 0, 0.1) == pytest.approx(
        0.20 - 0.1106 + 0.0441
    )
    assert import_price("go_modul3", params, windows, DAY, 11, 0.1) == pytest.approx(
        0.341 - 0.1106 + 0.1607
    )
    assert import_price("go_modul3", params, windows, DAY, 6, 0.1) == pytest.approx(0.341)  # ST


def test_without_window_everything_is_go_high(params, windows):  # AK-28 (a)
    p = replace(params, go_from=7, go_to=7)
    assert import_price("go", p, windows, DAY, 3, 0.1) == pytest.approx(0.341)


def test_identity_with_fixed_prices(params, windows):  # AK-28 (c)
    p = replace(params, go_low=params.fixed, go_high=params.fixed)
    flat = [Hour(h, 1.0, 0.0, 0.1) for h in range(24)]
    result = evaluate(_days(flat), p, windows, ref_year=2026)
    assert result.szenarien["go"].passiv == pytest.approx(0.0)
    assert result.szenarien["go_modul3"].passiv == pytest.approx(result.szenarien["modul3"].passiv)


def test_storage_charges_in_the_window(params, windows):  # AK-28 (d)
    # consumption in the evening, nothing else: a cheap night window pays for a battery
    evening = [Hour(h, 3.0 if h in (18, 19) else 0.0, 0.0, 0.1) for h in range(24)]
    result = evaluate(_days(evening), params, windows, ref_year=2026)
    for name in ("go", "go_modul3"):
        s = result.szenarien[name]
        assert s.speicher > s.passiv
        assert s.erweiterung >= s.speicher
        assert s.mehrwert >= 0
    # no price gap, no gain for S5
    p = replace(params, go_low=params.go_high)
    flat = evaluate(_days(evening), p, windows, ref_year=2026)
    assert flat.szenarien["go"].speicher == pytest.approx(flat.szenarien["go"].passiv)


def test_base_values(params, windows):  # AK-28 (b), (c)
    p = replace(params, go_low=params.fixed, go_high=params.fixed, m3_base_delta=10.0)
    flat = [Hour(h, 0.0, 0.0, 0.1) for h in range(24)]  # no consumption: only the base values
    result = evaluate(_days(flat), p, windows, ref_year=2026)
    assert result.szenarien["go"].passiv == pytest.approx(0.0)  # no flat rebate
    assert result.szenarien["go_modul3"].passiv == pytest.approx(p.rebate - 10.0)
