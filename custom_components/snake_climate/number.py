"""Settings numbers for Snake Climate."""
from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NUMBERS
from .entity import SnakeEntity

CONFIG_KEYS = {"variation", "seasonal_depth", "ramp_minutes", "brightness_ref_elevation", "brightness_min"}


class SnakeNumber(SnakeEntity, RestoreNumber):
    _attr_mode = NumberMode.BOX

    def __init__(self, runtime, key: str) -> None:
        name, unit, lo, hi, step, _default, icon, _cat = NUMBERS[key]
        super().__init__(runtime, key, name)
        self._attr_native_unit_of_measurement = unit
        self._attr_native_min_value = lo
        self._attr_native_max_value = hi
        self._attr_native_step = step
        self._attr_icon = icon
        self._attr_entity_category = EntityCategory.CONFIG if key in CONFIG_KEYS else None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self.runtime.set_value(self.key, float(last.native_value))
        else:
            self.runtime.set_value(self.key, self.runtime.default_for(self.key))

    @property
    def native_value(self) -> float:
        return self.runtime.values[self.key]

    async def async_set_native_value(self, value: float) -> None:
        self.runtime.set_value(self.key, float(value))


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([SnakeNumber(entry.runtime_data, k) for k in NUMBERS])
