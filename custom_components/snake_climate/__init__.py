"""Snake Climate: native-habitat temperature and sun profiles per snake."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from . import model
from .const import (
    CONF_CLIMATE_SOURCE,
    CONF_SEASON_MODE,
    CONF_SPECIES,
    CONF_TIMEZONE,
    CONF_TMAX,
    CONF_TMIN,
    DOMAIN,
    NUMBERS,
    PRESETS,
    SEASON_AUTO,
    SEASON_SOUTH,
    SOUTH_SHIFT_DAYS,
    UPDATE_MINUTES,
)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER, Platform.SWITCH]

type SnakeConfigEntry = ConfigEntry[SnakeRuntime]


class SnakeRuntime:
    """Holds settings for one snake and recomputes the snapshot entities read."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        d = entry.data
        self.name: str = d[CONF_NAME]
        self.species: str = d[CONF_SPECIES]
        self.preset = PRESETS[self.species]
        mode = d.get(CONF_SEASON_MODE, SEASON_AUTO)
        south = mode == SEASON_SOUTH or (mode == SEASON_AUTO and d[CONF_LATITUDE] < 0)
        self.site = model.Site(
            latitude=d[CONF_LATITUDE],
            longitude=d[CONF_LONGITUDE],
            timezone=d[CONF_TIMEZONE],
            season_shift_days=SOUTH_SHIFT_DAYS if south else 0,
            tmax=tuple(d[CONF_TMAX]),
            tmin=tuple(d[CONF_TMIN]),
        )
        self.climate_source: str = d.get(CONF_CLIMATE_SOURCE, "")
        self.seed = entry.entry_id
        self.values: dict[str, Any] = {}
        for key, spec in NUMBERS.items():
            default = spec[5] if spec[5] is not None else self.preset["defaults"][key]
            self.values[key] = default
        self.values["brumation"] = False
        self.signal = f"{DOMAIN}_{entry.entry_id}_update"
        self.snapshot: dict[str, Any] = {}
        self._unsub = None

    def default_for(self, key: str) -> float:
        spec = NUMBERS[key]
        return spec[5] if spec[5] is not None else self.preset["defaults"][key]

    def settings(self) -> model.Settings:
        v = self.values
        return model.Settings(
            min_temp=v["min_temp"],
            max_temp=v["max_temp"],
            brumation_min=v["brumation_min"],
            brumation_max=v["brumation_max"],
            brumation=bool(v["brumation"]),
            variation=v["variation"],
            seasonal_depth=v["seasonal_depth"] / 100.0,
            ramp_minutes=v["ramp_minutes"],
            brightness_ref_elevation=v["brightness_ref_elevation"],
            brightness_min=v["brightness_min"],
        )

    @callback
    def start(self) -> None:
        self.update()
        self._unsub = async_track_time_interval(
            self.hass, self._tick, timedelta(minutes=UPDATE_MINUTES)
        )

    @callback
    def _tick(self, _now: datetime) -> None:
        self.update()

    @callback
    def stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def set_value(self, key: str, value: Any) -> None:
        self.values[key] = value
        self.update()

    @callback
    def update(self) -> None:
        self.snapshot = self._compute(dt_util.now())
        async_dispatcher_send(self.hass, self.signal)

    def _compute(self, now: datetime) -> dict[str, Any]:
        site, st, seed = self.site, self.settings(), self.seed
        today: date = now.date()
        tomorrow = today + timedelta(days=1)
        hour = now.hour + now.minute / 60 + now.second / 3600

        sched_today = model.period_setpoints(site, st, seed, today)
        sched_tomorrow = model.period_setpoints(site, st, seed, tomorrow)
        tx, tn = model.target_extremes(site, st, seed, today)
        nx, nn = model.native_extremes(site, today)
        off_x, off_n = model.daily_offsets(seed, today, st.variation)
        sr, noon, ss = model.sun_hours(site, today)
        elev, azi = model.sun_position(site, now)
        lo, hi = model.active_range(st)

        def clock(h: float) -> str:
            h %= 24
            s = int(round(h * 3600))
            return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"

        return {
            "target": round(model.target_at(site, st, seed, today, hour), 1),
            "native": round(model.native_at(site, today, hour), 1),
            "today_max": round(tx, 1),
            "today_min": round(tn, 1),
            "native_max": round(nx, 1),
            "native_min": round(nn, 1),
            "offset_max": round(off_x, 2),
            "offset_min": round(off_n, 2),
            "range_low": lo,
            "range_high": hi,
            "periods": sched_today,
            "schedule_today": [{"time": f"{h:02d}:00", "temperature": v} for h, v in zip(model.PERIOD_HOURS, sched_today)],
            "schedule_tomorrow": [{"time": f"{h:02d}:00", "temperature": v} for h, v in zip(model.PERIOD_HOURS, sched_tomorrow)],
            "curve_today": [
                {"time": f"{m // 60:02d}:{m % 60:02d}", "temperature": v}
                for m, v in model.day_curve(site, st, seed, today)
            ],
            "elevation": round(elev, 1),
            "azimuth": round(azi, 1),
            "brightness": model.brightness(elev, st),
            "sunrise": clock(sr),
            "solar_noon": clock(noon),
            "sunset": clock(ss),
            "day_length": round(ss - sr, 2),
            "daylight": elev > 0,
            "native_date": model.native_date(site, today).isoformat(),
        }


async def async_setup_entry(hass: HomeAssistant, entry: SnakeConfigEntry) -> bool:
    runtime = SnakeRuntime(hass, entry)
    entry.runtime_data = runtime
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    runtime.start()
    entry.async_on_unload(runtime.stop)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SnakeConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: SnakeConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
