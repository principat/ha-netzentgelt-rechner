"""Recorder access: load the long-term statistics of the last 12 full local months."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, tzinfo
from typing import Any, NamedTuple

from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import get_instance

from .calc import CalcError

Series = dict[datetime, float | None]

# energy meters are read in kWh whatever unit the sensor has (Wh, MWh, ...)
_KWH = {"energy": "kWh"}


class Statistics(NamedTuple):
    """Hourly series; ``load`` and ``pv`` are only filled in load mode (AK-24)."""

    imp: Series
    exp: Series
    spot: Series
    load: Series | None = None
    pv: Series | None = None


def period(today: date, tz: tzinfo) -> tuple[date, date, datetime, datetime]:
    """Last 12 full local months: ``[1st of month 12 months ago, 1st of current month)``."""
    end = today.replace(day=1)
    start = date(end.year - 1, end.month, 1)
    start_utc = datetime.combine(start, time.min, tzinfo=tz).astimezone(UTC)
    end_utc = datetime.combine(end, time.min, tzinfo=tz).astimezone(UTC)
    return start, end, start_utc, end_utc


def _ts(row: dict[str, Any]) -> datetime:
    """Normalise the row start (float seconds or datetime depending on HA version) to UTC."""
    start = row["start"]
    if isinstance(start, int | float):
        return datetime.fromtimestamp(start, UTC)
    return start.astimezone(UTC)  # type: ignore[no-any-return]


def _series(rows: list[dict[str, Any]], key: str) -> Series:
    return {_ts(row): row.get(key) for row in rows}


async def async_load_statistics(
    hass: HomeAssistant,
    import_id: str,
    export_id: str,
    price_id: str,
    start_utc: datetime,
    end_utc: datetime,
    load_id: str = "",
    pv_id: str = "",
) -> Statistics:
    """Return hourly import, export (``change``) and spot price (``mean``) series.

    With ``load_id`` and ``pv_id`` (load mode) the house consumption and the PV generation
    are read as well; all energy series are normalised to kWh.
    """
    instance = get_instance(hass)
    meter_ids = {import_id, export_id}
    labels = [("Bezug", import_id), ("Einspeisung", export_id)]
    if load_id and pv_id:
        meter_ids |= {load_id, pv_id}
        labels += [("Hausverbrauch", load_id), ("PV-Erzeugung", pv_id)]
    meters = await instance.async_add_executor_job(
        statistics_during_period,
        hass,
        start_utc,
        end_utc,
        meter_ids,
        "hour",
        _KWH,
        {"change"},
    )
    prices = await instance.async_add_executor_job(
        statistics_during_period,
        hass,
        start_utc,
        end_utc,
        {price_id},
        "hour",
        None,
        {"mean"},
    )
    for label, entity_id in labels:
        if not meters.get(entity_id):
            raise CalcError(f"Keine Langzeitstatistik für {label} ({entity_id}) vorhanden.")
    if not prices.get(price_id):
        raise CalcError(f"Keine Langzeitstatistik für Börsenpreis ({price_id}) vorhanden.")
    return Statistics(
        _series(meters[import_id], "change"),  # type: ignore[arg-type]
        _series(meters[export_id], "change"),  # type: ignore[arg-type]
        _series(prices[price_id], "mean"),  # type: ignore[arg-type]
        _series(meters[load_id], "change") if load_id and pv_id else None,  # type: ignore[arg-type]
        _series(meters[pv_id], "change") if load_id and pv_id else None,  # type: ignore[arg-type]
    )
