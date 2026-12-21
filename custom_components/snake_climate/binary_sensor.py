"""Daylight binary sensor for Snake Climate."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import SnakeEntity


class Daylight(SnakeEntity, BinarySensorEntity):
    _attr_icon = "mdi:weather-sunny"

    @property
    def is_on(self):
        v = self.snap.get("daylight")
        return None if v is None else bool(v)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([Daylight(entry.runtime_data, "daylight", "Daylight")])
