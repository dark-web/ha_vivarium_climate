"""Config and options flows for Snake Climate."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .climate import ClimateFetchError, async_fetch_normals, preset_fallback
from .const import (
    CONF_CLIMATE_SOURCE,
    CONF_LOCATION,
    CONF_SEASON_MODE,
    CONF_SPECIES,
    CONF_TIMEZONE,
    CONF_TMAX,
    CONF_TMIN,
    DOMAIN,
    PRESETS,
    SEASON_AUTO,
    SEASON_NORTH,
    SEASON_SOUTH,
)

SEASON_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[
            selector.SelectOptionDict(value=SEASON_AUTO, label="Auto (shift 6 months if south of the equator)"),
            selector.SelectOptionDict(value=SEASON_NORTH, label="No shift"),
            selector.SelectOptionDict(value=SEASON_SOUTH, label="Shift 6 months"),
        ],
        mode=selector.SelectSelectorMode.DROPDOWN,
    )
)


def _location_schema(lat: float, lon: float, season: str) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_LOCATION, default={CONF_LATITUDE: lat, CONF_LONGITUDE: lon}): selector.LocationSelector(
                selector.LocationSelectorConfig(radius=False)
            ),
            vol.Required(CONF_SEASON_MODE, default=season): SEASON_SELECTOR,
        }
    )


async def _resolve_climate(hass, species: str, lat: float, lon: float) -> dict[str, Any] | None:
    try:
        tmax, tmin, tz = await async_fetch_normals(async_get_clientsession(hass), lat, lon)
        source = "Open-Meteo Historical Weather API (ERA5), 1991-2020, CC BY 4.0"
    except ClimateFetchError:
        fb = preset_fallback(species, lat, lon)
        if fb is None:
            return None
        tmax, tmin, tz = fb
        source = "Bundled station normals (fallback)"
    return {
        CONF_LATITUDE: lat,
        CONF_LONGITUDE: lon,
        CONF_TIMEZONE: tz,
        CONF_TMAX: list(tmax),
        CONF_TMIN: list(tmin),
        CONF_CLIMATE_SOURCE: source,
    }


class SnakeClimateConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._name: str = ""
        self._species: str = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._name = user_input[CONF_NAME].strip()
            self._species = user_input[CONF_SPECIES]
            await self.async_set_unique_id(self._name.lower())
            self._abort_if_unique_id_configured()
            return await self.async_step_location()

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): selector.TextSelector(),
                vol.Required(CONF_SPECIES): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[selector.SelectOptionDict(value=k, label=v["label"]) for k, v in PRESETS.items()],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_location(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        preset = PRESETS[self._species]
        errors: dict[str, str] = {}
        if user_input is not None:
            loc = user_input[CONF_LOCATION]
            climate = await _resolve_climate(self.hass, self._species, loc[CONF_LATITUDE], loc[CONF_LONGITUDE])
            if climate is None:
                errors["base"] = "climate_fetch_failed"
            else:
                return self.async_create_entry(
                    title=self._name,
                    data={
                        CONF_NAME: self._name,
                        CONF_SPECIES: self._species,
                        CONF_SEASON_MODE: user_input[CONF_SEASON_MODE],
                        **climate,
                    },
                )
        return self.async_show_form(
            step_id="location",
            data_schema=_location_schema(preset["latitude"], preset["longitude"], SEASON_AUTO),
            errors=errors,
            description_placeholders={"species": preset["label"]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SnakeClimateOptionsFlow()


class SnakeClimateOptionsFlow(OptionsFlow):
    """Move the native location (refetches climate normals)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        data = dict(self.config_entry.data)
        errors: dict[str, str] = {}
        if user_input is not None:
            loc = user_input[CONF_LOCATION]
            climate = await _resolve_climate(self.hass, data[CONF_SPECIES], loc[CONF_LATITUDE], loc[CONF_LONGITUDE])
            if climate is None:
                errors["base"] = "climate_fetch_failed"
            else:
                data.update(climate)
                data[CONF_SEASON_MODE] = user_input[CONF_SEASON_MODE]
                self.hass.config_entries.async_update_entry(self.config_entry, data=data)
                return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="init",
            data_schema=_location_schema(data[CONF_LATITUDE], data[CONF_LONGITUDE], data.get(CONF_SEASON_MODE, SEASON_AUTO)),
            errors=errors,
        )
