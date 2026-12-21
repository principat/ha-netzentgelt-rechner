from __future__ import annotations

try:
    import probatio as vol  # HA >= 2026.10
except ImportError:  # older Home Assistant
    import voluptuous as vol  # type: ignore[no-redef]
from helpers import EXPORT_ID, IMPORT_ID, PRICE_ID
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.netzentgelt_rechner.const import (
    CONF_EXPORT,
    CONF_IMPORT,
    CONF_LOAD,
    CONF_PRICE,
    CONF_PV,
    DOMAIN,
)


def _states(hass: HomeAssistant) -> None:
    for entity_id in (IMPORT_ID, EXPORT_ID, PRICE_ID):
        hass.states.async_set(entity_id, "1")


async def test_user_flow_creates_entry(hass: HomeAssistant):  # AK-11
    _states(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Standort A",
            CONF_IMPORT: IMPORT_ID,
            CONF_EXPORT: EXPORT_ID,
            CONF_PRICE: PRICE_ID,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Standort A"  # AK-20
    assert result["data"] == {CONF_IMPORT: IMPORT_ID, CONF_EXPORT: EXPORT_ID, CONF_PRICE: PRICE_ID}


async def test_unknown_entity_is_rejected(hass: HomeAssistant):  # AK-11
    _states(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Standort A",
            CONF_IMPORT: IMPORT_ID,
            CONF_EXPORT: "sensor.nope",
            CONF_PRICE: PRICE_ID,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_EXPORT: "entity_not_found"}


async def test_default_name_is_proposed_and_counts_up(hass: HomeAssistant):  # AK-20
    _states(hass)
    first = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert _default_name(first) == "Netzentgelt-Rechner"
    MockConfigEntry(domain=DOMAIN, title="Netzentgelt-Rechner", data={}).add_to_hass(hass)
    second = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert _default_name(second) == "Netzentgelt-Rechner 2"


def _default_name(result) -> str:
    return next(k.default() for k in result["data_schema"].schema if k.schema == CONF_NAME)


async def test_second_instance_needs_a_unique_name(hass: HomeAssistant):  # AK-20
    _states(hass)
    MockConfigEntry(domain=DOMAIN, title="Standort A", data={}).add_to_hass(hass)
    base = {CONF_IMPORT: IMPORT_ID, CONF_EXPORT: EXPORT_ID, CONF_PRICE: PRICE_ID}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM  # no single-instance abort any more
    for name in ("Standort A", "  standort a ", "   "):
        again = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_NAME: name, **base}
        )
        assert again["type"] is FlowResultType.FORM
        assert again["errors"] == {CONF_NAME: "name_exists" if name.strip() else "name_empty"}
    done = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "Standort B", **base}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["title"] == "Standort B"


async def test_topic_changes_sensor_and_reloads(hass: HomeAssistant, entry):  # AK-11, AK-18
    hass.states.async_set("sensor.other_price", "0.1")
    _states(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert menu["type"] is FlowResultType.MENU
    form = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "tarife"}
    )
    assert form["type"] is FlowResultType.FORM
    values = {
        k.schema: k.default()
        for k in form["data_schema"].schema
        if k.schema != "hilfe" and callable(k.default)
    }
    assert values[CONF_PRICE] == PRICE_ID  # the current sensor is preselected
    bad = await hass.config_entries.options.async_configure(
        form["flow_id"], {**values, CONF_PRICE: "sensor.missing", "fixed": 39.4}
    )
    assert bad["errors"] == {CONF_PRICE: "entity_not_found"}
    assert entry.runtime_data.params["fixed"] == 34.1  # nothing saved on error
    done = await hass.config_entries.options.async_configure(
        bad["flow_id"], {**values, CONF_PRICE: "sensor.other_price", "fixed": 39.4}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY  # sensor changed -> entry reloads
    await hass.async_block_till_done()
    assert entry.runtime_data.sources == (IMPORT_ID, EXPORT_ID, "sensor.other_price")
    assert entry.runtime_data.params["fixed"] == 39.4  # survived the reload


async def test_sources_are_not_prefilled(hass: HomeAssistant):  # AK-11
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    for key in result["data_schema"].schema:
        if key.schema in (CONF_IMPORT, CONF_EXPORT, CONF_PRICE):
            assert key.default is vol.UNDEFINED, key.schema  # no plant-specific defaults


# --- house load and PV meter (AK-24) -------------------------------------------------------

LOAD_ID = "sensor.house_load"
PV_ID = "sensor.pv_yield"


def _all_states(hass: HomeAssistant) -> None:
    _states(hass)
    for entity_id in (LOAD_ID, PV_ID):
        hass.states.async_set(entity_id, "1")


async def _setup_form(hass: HomeAssistant, extra: dict):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    base = {
        CONF_NAME: "Standort A",
        CONF_IMPORT: IMPORT_ID,
        CONF_EXPORT: EXPORT_ID,
        CONF_PRICE: PRICE_ID,
    }
    return await hass.config_entries.flow.async_configure(result["flow_id"], base | extra)


async def test_setup_without_load_and_pv_is_unchanged(hass: HomeAssistant):  # AK-24
    _all_states(hass)
    done = await _setup_form(hass, {})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["data"] == {CONF_IMPORT: IMPORT_ID, CONF_EXPORT: EXPORT_ID, CONF_PRICE: PRICE_ID}


async def test_setup_with_load_and_pv(hass: HomeAssistant):  # AK-24
    _all_states(hass)
    done = await _setup_form(hass, {CONF_LOAD: LOAD_ID, CONF_PV: PV_ID})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["data"][CONF_LOAD] == LOAD_ID and done["data"][CONF_PV] == PV_ID
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.runtime_data.profile_sources == (LOAD_ID, PV_ID)


async def test_setup_needs_both_load_and_pv(hass: HomeAssistant):  # AK-24
    _all_states(hass)
    only_load = await _setup_form(hass, {CONF_LOAD: LOAD_ID})
    assert only_load["errors"] == {CONF_PV: "load_pv_both"}  # at the empty field
    only_pv = await hass.config_entries.flow.async_configure(
        only_load["flow_id"],
        {
            CONF_NAME: "Standort A",
            CONF_IMPORT: IMPORT_ID,
            CONF_EXPORT: EXPORT_ID,
            CONF_PRICE: PRICE_ID,
            CONF_PV: PV_ID,
        },
    )
    assert only_pv["errors"] == {CONF_LOAD: "load_pv_both"}


async def test_setup_rejects_unknown_and_duplicate_meters(hass: HomeAssistant):  # AK-24
    _all_states(hass)
    unknown = await _setup_form(hass, {CONF_LOAD: "sensor.nope", CONF_PV: PV_ID})
    assert unknown["errors"] == {CONF_LOAD: "entity_not_found"}
    same = await hass.config_entries.flow.async_configure(
        unknown["flow_id"],
        {
            CONF_NAME: "Standort A",
            CONF_IMPORT: IMPORT_ID,
            CONF_EXPORT: EXPORT_ID,
            CONF_PRICE: PRICE_ID,
            CONF_LOAD: IMPORT_ID,  # the grid import is not the house load
            CONF_PV: PV_ID,
        },
    )
    assert same["errors"] == {CONF_LOAD: "entity_duplicate"}
    twice = await hass.config_entries.flow.async_configure(
        same["flow_id"],
        {
            CONF_NAME: "Standort A",
            CONF_IMPORT: IMPORT_ID,
            CONF_EXPORT: EXPORT_ID,
            CONF_PRICE: PRICE_ID,
            CONF_LOAD: PV_ID,
            CONF_PV: PV_ID,
        },
    )
    assert twice["errors"] == {CONF_LOAD: "entity_duplicate", CONF_PV: "entity_duplicate"}


async def _anschluss(hass: HomeAssistant, entry) -> dict:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "anschluss"}
    )


def _anschluss_values(form: dict, **extra) -> dict:
    values = {
        k.schema: k.default()
        for k in form["data_schema"].schema
        if k.schema != "hilfe" and callable(k.default)
    }
    return values | extra


async def test_options_set_change_and_clear_load_and_pv(hass: HomeAssistant, entry):  # AK-24
    _all_states(hass)
    hass.states.async_set("sensor.other_load", "1")
    form = await _anschluss(hass, entry)
    assert entry.runtime_data.profile_sources is None  # measured profile by default
    # one of the two -> error at the empty field, nothing saved
    bad = await hass.config_entries.options.async_configure(
        form["flow_id"], _anschluss_values(form, **{CONF_LOAD: LOAD_ID})
    )
    assert bad["errors"] == {CONF_PV: "load_pv_both"}
    # both -> stored, the entry reloads and switches the mode
    done = await hass.config_entries.options.async_configure(
        bad["flow_id"], _anschluss_values(form, **{CONF_LOAD: LOAD_ID, CONF_PV: PV_ID})
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.profile_sources == (LOAD_ID, PV_ID)
    # the form suggests the current sensors; changing one reloads again
    again = await hass.config_entries.options.async_init(entry.entry_id)
    form2 = await hass.config_entries.options.async_configure(
        again["flow_id"], {"next_step_id": "anschluss"}
    )
    suggested = {
        k.schema: (k.description or {}).get("suggested_value") for k in form2["data_schema"].schema
    }
    assert suggested[CONF_LOAD] == LOAD_ID and suggested[CONF_PV] == PV_ID
    done2 = await hass.config_entries.options.async_configure(
        form2["flow_id"],
        _anschluss_values(form2, **{CONF_LOAD: "sensor.other_load", CONF_PV: PV_ID}),
    )
    assert done2["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.profile_sources == ("sensor.other_load", PV_ID)
    # clearing both returns to the measured profile
    third = await hass.config_entries.options.async_init(entry.entry_id)
    form3 = await hass.config_entries.options.async_configure(
        third["flow_id"], {"next_step_id": "anschluss"}
    )
    cleared = await hass.config_entries.options.async_configure(
        form3["flow_id"], _anschluss_values(form3)
    )
    assert cleared["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.profile_sources is None


async def test_clearing_overrides_the_setup_data(hass: HomeAssistant):  # AK-24
    _all_states(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id="with_load",
        title="Mit Last",
        data={
            CONF_IMPORT: IMPORT_ID,
            CONF_EXPORT: EXPORT_ID,
            CONF_PRICE: PRICE_ID,
            CONF_LOAD: LOAD_ID,
            CONF_PV: PV_ID,
        },
    )
    entry.add_to_hass(hass)
    form = await _anschluss(hass, entry)
    assert entry.runtime_data.profile_sources == (LOAD_ID, PV_ID)
    done = await hass.config_entries.options.async_configure(
        form["flow_id"], _anschluss_values(form)
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.profile_sources is None  # options win over the setup data


async def test_options_reject_unknown_and_duplicate(hass: HomeAssistant, entry):  # AK-24
    _all_states(hass)
    form = await _anschluss(hass, entry)
    unknown = await hass.config_entries.options.async_configure(
        form["flow_id"], _anschluss_values(form, **{CONF_LOAD: "sensor.nope", CONF_PV: PV_ID})
    )
    assert unknown["errors"] == {CONF_LOAD: "entity_not_found"}
    duplicate = await hass.config_entries.options.async_configure(
        unknown["flow_id"], _anschluss_values(form, **{CONF_LOAD: EXPORT_ID, CONF_PV: PV_ID})
    )
    assert duplicate["errors"] == {CONF_LOAD: "entity_duplicate"}


async def test_load_and_pv_are_not_prefilled_in_setup(hass: HomeAssistant):  # AK-24
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    keys = {k.schema: k for k in result["data_schema"].schema}
    for key in (CONF_LOAD, CONF_PV):
        assert key in keys and keys[key].default is vol.UNDEFINED
        assert isinstance(keys[key], vol.Optional)
