"""Load mode with the recorder: house load and PV statistics (AK-24, AK-25, AK-26)."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from data_gen import Series, synthetic_year
from helpers import EXPORT_ID, IMPORT_ID, PRICE_ID, setup_entry, unique_entity_id
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from test_calculation import _meter_meta, import_year

from custom_components.netzentgelt_rechner.const import CONF_LOAD, CONF_PV
from custom_components.netzentgelt_rechner.data import period
from custom_components.netzentgelt_rechner.hub import Hub

BERLIN = ZoneInfo("Europe/Berlin")
LOAD_ID = "sensor.house_load"
PV_ID = "sensor.pv_yield"
pytestmark = pytest.mark.usefixtures("berlin")


def _rows(series: dict[datetime, float], factor: float = 1.0) -> list[dict]:
    total = 0.0
    rows = []
    for ts in sorted(series):
        total += series[ts] * factor
        rows.append({"start": ts, "state": total, "sum": total})
    return rows


async def _import_load_and_pv(hass: HomeAssistant, *, load_unit: str = "Wh") -> None:
    """House load in Wh and PV in kWh; ``load - pv`` equals the measured net profile."""
    start, end, _, _ = period(dt_util.now().date(), BERLIN)
    imp, exp, _ = synthetic_year(start, (end - start).days, BERLIN)
    load: Series = {ts: imp[ts] + 0.3 for ts in imp}
    pv: Series = {ts: exp[ts] + 0.3 for ts in exp}
    factor = 1000.0 if load_unit == "Wh" else 1.0
    async_import_statistics(
        hass,
        _meter_meta(LOAD_ID) | {"unit_of_measurement": load_unit},  # type: ignore[arg-type]
        _rows(load, factor),  # type: ignore[arg-type]
    )
    async_import_statistics(hass, _meter_meta(PV_ID), _rows(pv))  # type: ignore[arg-type]
    await async_wait_recording_done(hass)


def _switch_to_load_mode(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    hass.config_entries.async_update_entry(entry, options={CONF_LOAD: LOAD_ID, CONF_PV: PV_ID})


async def test_load_mode_matches_the_measured_profile_without_storage(
    hass: HomeAssistant, entry: MockConfigEntry
):  # AK-25 (a), AK-24 (Wh is normalised to kWh)
    await import_year(hass)
    await _import_load_and_pv(hass)
    await setup_entry(hass, entry)
    hub: Hub = entry.runtime_data
    await hub.async_calculate()
    assert hub.status == "fertig", hub.error
    measured = hub.results
    assert measured is not None
    assert measured["basis"]["modus"] == "messprofil"
    assert "verbrauch_kwh" not in measured["basis"]

    _switch_to_load_mode(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    hub = entry.runtime_data
    assert hub.profile_sources == (LOAD_ID, PV_ID)
    await hub.async_calculate()
    assert hub.status == "fertig", hub.error
    result = hub.results
    assert result is not None
    basis = result["basis"]
    assert basis["modus"] == "hauslast"
    # load = import + 0.3 kWh/h and pv = export + 0.3 kWh/h (after the Wh -> kWh normalisation)
    hours = basis["tage"] * 24
    scale = 365.0 / basis["tage"]
    assert basis["verbrauch_kwh"] == pytest.approx(
        measured["basis"]["bezug_kwh"] + 0.3 * hours * scale, rel=0.01
    )
    assert basis["pv_kwh"] == pytest.approx(
        measured["basis"]["einspeisung_kwh"] + 0.3 * hours * scale, rel=0.01
    )
    # same net profile and no storage in it: identical to the measured mode
    for name, values in measured["szenarien"].items():
        assert result["szenarien"][name] == pytest.approx(values, abs=0.05)
    state = hass.states.get(unique_entity_id(hass, "sensor", "wirtschaftlichkeit"))
    assert state.attributes["basis"]["modus"] == "hauslast"


async def test_missing_load_statistics_name_the_sensor(hass: HomeAssistant, entry, caplog):  # AK-26
    await import_year(hass)
    _switch_to_load_mode(hass, entry)
    await setup_entry(hass, entry)
    hub: Hub = entry.runtime_data
    await hub.async_calculate()
    assert hub.status == "fehler"
    assert f"Hausverbrauch ({LOAD_ID})" in (hub.error or "")
    assert "Traceback" not in caplog.text


async def test_missing_pv_statistics_name_the_sensor(hass: HomeAssistant, entry):  # AK-26
    await import_year(hass)
    start, end, _, _ = period(dt_util.now().date(), BERLIN)
    imp, _, _ = synthetic_year(start, (end - start).days, BERLIN)
    async_import_statistics(
        hass,
        _meter_meta(LOAD_ID),
        _rows({ts: v + 0.3 for ts, v in imp.items()}),  # type: ignore[arg-type]
    )
    await async_wait_recording_done(hass)
    _switch_to_load_mode(hass, entry)
    await setup_entry(hass, entry)
    hub: Hub = entry.runtime_data
    await hub.async_calculate()
    assert hub.status == "fehler"
    assert f"PV-Erzeugung ({PV_ID})" in (hub.error or "")


async def test_too_few_usable_days_name_the_cause(hass: HomeAssistant, entry, caplog):  # AK-26
    await import_year(hass)
    start, _, _, _ = period(dt_util.now().date(), BERLIN)
    imp, exp, _ = synthetic_year(start, 60, BERLIN)  # load and PV exist for 60 days only
    async_import_statistics(
        hass,
        _meter_meta(LOAD_ID),
        _rows({ts: v + 0.3 for ts, v in imp.items()}),  # type: ignore[arg-type]
    )
    async_import_statistics(
        hass,
        _meter_meta(PV_ID),
        _rows({ts: v + 0.3 for ts, v in exp.items()}),  # type: ignore[arg-type]
    )
    await async_wait_recording_done(hass)
    _switch_to_load_mode(hass, entry)
    await setup_entry(hass, entry)
    hub: Hub = entry.runtime_data
    await hub.async_calculate()
    assert hub.status == "fehler"
    error = hub.error or ""
    assert "Verbrauch und PV-Erzeugung" in error and "nötig sind 200" in error
    assert LOAD_ID in error and PV_ID in error
    assert "Traceback" not in caplog.text


async def test_diagnostics_show_the_profile_sources(hass: HomeAssistant, entry):  # AK-24
    from custom_components.netzentgelt_rechner.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await setup_entry(hass, entry)
    assert (await async_get_config_entry_diagnostics(hass, entry))["profile_sources"] is None
    _switch_to_load_mode(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["profile_sources"] == [LOAD_ID, PV_ID]
    assert data["sources"] == [IMPORT_ID, EXPORT_ID, PRICE_ID]
