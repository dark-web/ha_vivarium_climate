"""Pure model for native-habitat temperature and sun simulation.

No Home Assistant imports, so it can be tested on its own.

Time mapping: the snake's native clock is laid over the local (UK) clock.
At 14:00 here the model uses 14:00 native local time, on the native date.
For southern-hemisphere sites the native date is shifted ~6 months so that
native autumn lines up with northern autumn.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from astral import Observer
from astral.sun import azimuth, elevation, sun

# Parton & Logan (1981) diurnal model constants for air temperature.
LAG_A = 1.86  # h: daily max lags solar noon by roughly this
DECAY_B = 2.2  # night-time exponential decay coefficient

# Day-of-year (0-based) at the middle of each month.
MID_MONTH = (15.0, 45.0, 74.0, 104.5, 135.0, 165.5, 196.0, 227.0, 257.5, 288.0, 318.5, 349.0)

PERIOD_HOURS = (0, 3, 6, 9, 12, 15, 18, 21)
CURVE_STEP = 15  # minutes between the points of the daily curve


@dataclass(frozen=True)
class Site:
    latitude: float
    longitude: float
    timezone: str
    season_shift_days: int  # 0 north, 182 south
    tmax: tuple[float, ...]  # 12 monthly mean daily max, native calendar
    tmin: tuple[float, ...]  # 12 monthly mean daily min


@dataclass(frozen=True)
class Settings:
    min_temp: float
    max_temp: float
    brumation_min: float
    brumation_max: float
    brumation: bool
    variation: float  # °C, largest daily deviation
    seasonal_depth: float  # 0..1
    ramp_minutes: float  # thermostat ramp time between periods
    brightness_ref_elevation: float  # elevation that gives 100 %
    brightness_min: float  # floor while the sun is up, %


# ---------------------------------------------------------------- sun


def native_date(site: Site, local_date: date) -> date:
    return local_date + timedelta(days=site.season_shift_days)


@lru_cache(maxsize=256)
def _sun_hours(lat: float, lon: float, tz: str, nd: date) -> tuple[float, float, float]:
    """Sunrise, solar noon, sunset as native clock hours (float)."""
    zone = ZoneInfo(tz)
    midnight = datetime.combine(nd, time(0), zone)
    try:
        s = sun(Observer(latitude=lat, longitude=lon), date=nd, tzinfo=zone)
    except ValueError:  # polar day/night: not expected for snake habitats
        return 6.0, 12.0, 18.0

    def hrs(dt: datetime) -> float:
        return (dt - midnight).total_seconds() / 3600.0

    return hrs(s["sunrise"]), hrs(s["noon"]), hrs(s["sunset"])


def sun_hours(site: Site, local_date: date) -> tuple[float, float, float]:
    return _sun_hours(site.latitude, site.longitude, site.timezone, native_date(site, local_date))


def native_datetime(site: Site, local_dt: datetime) -> datetime:
    """Native datetime with the same clock time as local_dt, on the native date."""
    nd = native_date(site, local_dt.date())
    return datetime.combine(nd, local_dt.time().replace(tzinfo=None), ZoneInfo(site.timezone))


def sun_position(site: Site, local_dt: datetime) -> tuple[float, float]:
    """(elevation, azimuth) in degrees at the mapped native time."""
    ndt = native_datetime(site, local_dt)
    obs = Observer(latitude=site.latitude, longitude=site.longitude)
    return elevation(obs, ndt), azimuth(obs, ndt)


def brightness(elev: float, settings: Settings) -> int:
    """Matches the existing template: 0 at night, floor while up, 100 cap."""
    if elev <= 0:
        return 0
    ref = max(settings.brightness_ref_elevation, 1.0)
    pct = round(elev / ref * 100)
    return int(max(min(pct, 100), settings.brightness_min))


# ---------------------------------------------------------- temperature


def _interp_month(values: tuple[float, ...], doy: float) -> float:
    """Circular linear interpolation between mid-month values."""
    n = 12
    for i in range(n):
        a = MID_MONTH[i]
        b = MID_MONTH[(i + 1) % n] + (365.0 if i == n - 1 else 0.0)
        d = doy if doy >= a else doy + 365.0
        if a <= d <= b:
            f = (d - a) / (b - a)
            return values[i] + f * (values[(i + 1) % n] - values[i])
    return values[0]


def _depth(values: tuple[float, ...], depth: float) -> tuple[float, ...]:
    mean = sum(values) / len(values)
    return tuple(mean + depth * (v - mean) for v in values)


def native_extremes(site: Site, local_date: date, depth: float = 1.0) -> tuple[float, float]:
    """Native seasonal (max, min) for the mapped native day."""
    nd = native_date(site, local_date)
    doy = nd.timetuple().tm_yday - 1 + 0.5
    tx = _interp_month(_depth(site.tmax, depth), doy)
    tn = _interp_month(_depth(site.tmin, depth), doy)
    return tx, tn


def _noise(seed: str, d: date) -> tuple[float, float]:
    r = random.Random(f"{seed}:{d.isoformat()}")
    return r.gauss(0, 1), r.gauss(0, 1)


def daily_offsets(seed: str, d: date, variation: float) -> tuple[float, float]:
    """Repeatable per-day offsets (max, min) with some multi-day persistence.

    Weighted sum of today's and the two previous days' seeded noise, so warm
    or cool spells last a few days rather than jumping each midnight. The
    result is clipped to +/- variation.
    """
    if variation <= 0:
        return 0.0, 0.0
    w = (0.5, 0.3, 0.2)
    norm = math.sqrt(sum(x * x for x in w))
    ox = on = 0.0
    for i, wi in enumerate(w):
        nx, nn = _noise(seed, d - timedelta(days=i))
        ox += wi * nx
        on += wi * nn
    sd = variation / 2.0  # ~95 % of days inside +/- variation before clipping
    ox = max(-variation, min(variation, ox / norm * sd))
    on = max(-variation, min(variation, on / norm * sd))
    return ox, on


def active_range(settings: Settings) -> tuple[float, float]:
    if settings.brumation:
        return settings.brumation_min, settings.brumation_max
    return settings.min_temp, settings.max_temp


def target_extremes(site: Site, settings: Settings, seed: str, d: date) -> tuple[float, float]:
    """Target (max, min) for local date d: native range scaled into lo..hi."""
    lo, hi = active_range(settings)
    if hi <= lo:
        return lo, lo
    depth = max(0.0, min(1.0, settings.seasonal_depth))
    lmin = min(_depth(site.tmin, depth))
    lmax = max(_depth(site.tmax, depth))
    span = max(lmax - lmin, 0.1)
    tx, tn = native_extremes(site, d, depth)
    sx = lo + (tx - lmin) / span * (hi - lo)
    sn = lo + (tn - lmin) / span * (hi - lo)
    ox, on = daily_offsets(seed, d, settings.variation)
    sx = max(lo, min(hi, sx + ox))
    sn = max(lo, min(hi, sn + on))
    return max(sx, sn), min(sx, sn)


def _curve(extremes, site: Site, d: date, hour: float) -> float:
    """Parton-Logan curve. extremes(date) -> (max, min)."""
    sr, _, ss = sun_hours(site, d)
    tx, tn = extremes(d)

    def day_val(tx_, tn_, sr_, ss_, h):
        y = ss_ - sr_
        return tn_ + (tx_ - tn_) * math.sin(math.pi * (h - sr_) / (y + 2 * LAG_A))

    def night_val(t_set, tn_next, n, z):
        x = max(0.0, min(1.0, n / z))
        f = (math.exp(-DECAY_B * x) - math.exp(-DECAY_B)) / (1 - math.exp(-DECAY_B))
        return tn_next + (t_set - tn_next) * f

    if sr <= hour <= ss:
        return day_val(tx, tn, sr, ss, hour)
    if hour > ss:
        nxt = d + timedelta(days=1)
        sr_n, _, _ = sun_hours(site, nxt)
        t_set = day_val(tx, tn, sr, ss, ss)
        return night_val(t_set, extremes(nxt)[1], hour - ss, 24 - ss + sr_n)
    # before sunrise: tail of the previous night
    prv = d - timedelta(days=1)
    sr_p, _, ss_p = sun_hours(site, prv)
    txp, tnp = extremes(prv)
    t_set = day_val(txp, tnp, sr_p, ss_p, ss_p)
    return night_val(t_set, tn, hour + 24 - ss_p, 24 - ss_p + sr)


def _hours(local_dt: datetime) -> float:
    return local_dt.hour + local_dt.minute / 60 + local_dt.second / 3600


def target_at(site: Site, settings: Settings, seed: str, d: date, hour: float) -> float:
    if hour >= 24:
        return target_at(site, settings, seed, d + timedelta(days=1), hour - 24)
    lo, hi = active_range(settings)
    v = _curve(lambda x: target_extremes(site, settings, seed, x), site, d, hour)
    return max(lo, min(max(lo, hi), v))


def native_at(site: Site, d: date, hour: float) -> float:
    if hour >= 24:
        return native_at(site, d + timedelta(days=1), hour - 24)
    return _curve(lambda x: native_extremes(site, x), site, d, hour)


def day_curve(site: Site, settings: Settings, seed: str, d: date) -> list[tuple[int, float]]:
    """(minutes after midnight, target) through the day, including midnight at its end."""
    return [
        (m, round(target_at(site, settings, seed, d, m / 60), 2))
        for m in range(0, 24 * 60 + 1, CURVE_STEP)
    ]


def period_setpoints(site: Site, settings: Settings, seed: str, d: date) -> list[float]:
    """One value per EVO period (00, 03 ... 21).

    The thermostat reaches each setpoint at the period's start time, holds it,
    then ramps to the next one over ramp_minutes so that it arrives on time.
    The setpoint is the mean of the curve over the hold part of the period;
    with a full 3 h ramp it is the curve value at the start of the period, so
    the ramps trace the curve point to point.
    """
    ramp_h = max(0.0, min(3.0, settings.ramp_minutes / 60.0))
    out = []
    for h in PERIOD_HOURS:
        start, end = float(h), h + 3.0 - ramp_h
        if end - start < 1 / 60:
            v = target_at(site, settings, seed, d, start)
        else:
            n = max(2, int((end - start) * 12) + 1)  # 5-minute samples
            v = sum(
                target_at(site, settings, seed, d, start + (end - start) * i / (n - 1))
                for i in range(n)
            ) / n
        out.append(round(v, 1))
    return out
