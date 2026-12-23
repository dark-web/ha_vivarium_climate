"""Sensors for Snake Climate."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import DEGREE, PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import SnakeEntity
from .model import PERIOD_HOURS


class TargetTemperature(SnakeEntity, SensorEntity):
    _unrecorded_attributes = frozenset({"curve_today"})  # 97 points, too many to keep in history
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:thermometer-auto"

    @property
    def native_value(self):
        return self.snap.get("target")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.snap
        keys = (
            "today_max", "today_min", "offset_max", "offset_min", "range_low", "range_high",
            "schedule_today", "schedule_tomorrow", "curve_today",
        )
        attrs = {k: s.get(k) for k in keys}
        attrs["brumation"] = bool(self.runtime.values.get("brumation"))
        return attrs


class NativeTemperature(SnakeEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:earth"

    @property
    def native_value(self):
        return self.snap.get("native")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s, site = self.snap, self.runtime.site
        return {
            "native_max_today": s.get("native_max"),
            "native_min_today": s.get("native_min"),
            "native_date": s.get("native_date"),
            "latitude": site.latitude,
            "longitude": site.longitude,
            "timezone": site.timezone,
            "season_shift_days": site.season_shift_days,
            "monthly_max": list(site.tmax),
            "monthly_min": list(site.tmin),
            "climate_source": self.runtime.climate_source,
        }


class PeriodSetpoint(SnakeEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:clock-outline"

    def __init__(self, runtime, index: int) -> None:
        h = PERIOD_HOURS[index]
        super().__init__(runtime, f"period_{h:02d}", f"Period {h:02d}:00 setpoint")
        self.index = index

    @property
    def native_value(self):
        p = self.snap.get("periods")
        return p[self.index] if p else None


class SimpleSensor(SnakeEntity, SensorEntity):
    def __init__(self, runtime, key, name, unit=None, icon=None, device_class=None,
                 state_class=None, precision=None, category=None) -> None:
        super().__init__(runtime, key, name)
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._attr_device_class = device_class
        self._attr_state_class = state_class
        self._attr_suggested_display_precision = precision
        self._attr_entity_category = category

    @property
    def native_value(self):
        return self.snap.get(self.key)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    rt = entry.runtime_data
    m = SensorStateClass.MEASUREMENT
    entities: list[SensorEntity] = [
        TargetTemperature(rt, "target_temperature", "Target temperature"),
        NativeTemperature(rt, "native_temperature", "Native temperature"),
        *(PeriodSetpoint(rt, i) for i in range(len(PERIOD_HOURS))),
        SimpleSensor(rt, "elevation", "Sun elevation", DEGREE, "mdi:weather-sunny", None, m, 1),
        SimpleSensor(rt, "azimuth", "Sun azimuth", DEGREE, "mdi:compass-outline", None, m, 1),
        SimpleSensor(rt, "brightness", "Brightness", PERCENTAGE, "mdi:brightness-4", None, m, 0),
        SimpleSensor(rt, "sunrise", "Sunrise local time", None, "mdi:weather-sunset-up"),
        SimpleSensor(rt, "solar_noon", "Solar noon local time", None, "mdi:white-balance-sunny"),
        SimpleSensor(rt, "sunset", "Sunset local time", None, "mdi:weather-sunset-down"),
        SimpleSensor(rt, "day_length", "Day length", UnitOfTime.HOURS, "mdi:timelapse", SensorDeviceClass.DURATION, m, 2),
    ]
    async_add_entities(entities)
