"""Brumation switch for Snake Climate."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import SnakeEntity


class BrumationSwitch(SnakeEntity, SwitchEntity, RestoreEntity):
    _attr_icon = "mdi:snowflake"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        self.runtime.set_value("brumation", bool(last and last.state == STATE_ON))

    @property
    def is_on(self) -> bool:
        return bool(self.runtime.values.get("brumation"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.runtime.set_value("brumation", True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.runtime.set_value("brumation", False)


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([BrumationSwitch(entry.runtime_data, "brumation", "Brumation")])
