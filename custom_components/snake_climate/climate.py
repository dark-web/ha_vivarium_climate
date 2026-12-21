"""Fetch 30-year monthly temperature normals and timezone from Open-Meteo."""
from __future__ import annotations

import logging
import math
from zoneinfo import ZoneInfo

import aiohttp

from .const import ARCHIVE_URL, NORMALS_END, NORMALS_START, PRESETS

_LOGGER = logging.getLogger(__name__)


class ClimateFetchError(Exception):
    """Normals could not be fetched."""


def _series(daily: dict, key: str) -> list:
    v = daily.get(key)
    if isinstance(v, dict):  # newer {unit, data} layout
        v = v.get("data") or v.get("values")
    if not isinstance(v, list):
        raise ClimateFetchError(f"missing {key}")
    return v


async def async_fetch_normals(
    session: aiohttp.ClientSession, lat: float, lon: float
) -> tuple[tuple[float, ...], tuple[float, ...], str]:
    """Return (tmax[12], tmin[12], timezone)."""
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "start_date": NORMALS_START,
        "end_date": NORMALS_END,
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": "auto",
    }
    try:
        async with session.get(
            ARCHIVE_URL, params=params, timeout=aiohttp.ClientTimeout(total=90)
        ) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise ClimateFetchError(str(err)) from err

    daily = data.get("daily") or {}
    times = _series(daily, "time")
    tmax = _series(daily, "temperature_2m_max")
    tmin = _series(daily, "temperature_2m_min")

    sums = [[0.0, 0, 0.0, 0] for _ in range(12)]
    for t, hi, lo in zip(times, tmax, tmin):
        m = int(str(t)[5:7]) - 1
        if hi is not None:
            sums[m][0] += hi
            sums[m][1] += 1
        if lo is not None:
            sums[m][2] += lo
            sums[m][3] += 1
    if any(s[1] == 0 or s[3] == 0 for s in sums):
        raise ClimateFetchError("incomplete data")

    mx = tuple(round(s[0] / s[1], 1) for s in sums)
    mn = tuple(round(s[2] / s[3], 1) for s in sums)

    tz = data.get("timezone") or ""
    try:
        ZoneInfo(tz)
    except Exception:  # noqa: BLE001
        tz = fallback_timezone(lon)
    return mx, mn, tz


def fallback_timezone(lon: float) -> str:
    """Whole-hour zone from longitude (Etc/GMT signs are inverted)."""
    off = int(round(lon / 15.0))
    off = max(-12, min(14, off))
    if off == 0:
        return "Etc/GMT"
    return f"Etc/GMT{'-' if off > 0 else '+'}{abs(off)}"


def km_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def preset_fallback(species: str, lat: float, lon: float):
    """Bundled normals if the chosen point is within 100 km of the preset."""
    p = PRESETS.get(species)
    if p and km_between(lat, lon, p["latitude"], p["longitude"]) <= 100:
        return p["tmax"], p["tmin"], p["timezone"]
    return None
