from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from custom_components.snake_climate.const import DOMAIN, PRESETS

async def test_flow_and_entities(hass):
    p = PRESETS["childrens_python"]
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert r["type"] == FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"name": "Nipper", "species": "childrens_python"})
    assert r["step_id"] == "location"
    with patch("custom_components.snake_climate.config_flow.async_fetch_normals",
               return_value=(p["tmax"], p["tmin"], "Australia/Darwin")):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"location": {"latitude": -12.4, "longitude": 130.9}, "season_mode": "auto"})
    assert r["type"] == FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    states = {s.entity_id: s for s in hass.states.async_all() if "nipper" in s.entity_id}
    for eid, s in sorted(states.items()):
        print(eid, s.state, s.attributes.get("unit_of_measurement"))
    t = hass.states.get("sensor.nipper_climate_target_temperature")
    assert t and float(t.state) > 0
    print(t.attributes["schedule_today"])
    curve = t.attributes["curve_today"]
    assert [curve[0]["time"], curve[1]["time"], curve[-1]["time"], len(curve)] == ["00:00", "00:15", "24:00", 97]
    assert max(p["temperature"] for p in curve) == pytest.approx(t.attributes["today_max"], abs=0.1)
    assert "curve_today" in t.state_info["unrecorded_attributes"]
    # brumation switch changes target range
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.nipper_climate_brumation"}, blocking=True)
    await hass.async_block_till_done()
    t2 = hass.states.get("sensor.nipper_climate_target_temperature")
    assert t2.attributes["range_high"] == 26.0
    await hass.services.async_call("number", "set_value", {"entity_id": "number.nipper_climate_maximum_temperature", "value": 31}, blocking=True)
    # options flow: move location, fetch fails -> far away -> error; near -> fallback ok
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    from custom_components.snake_climate.climate import ClimateFetchError
    r = await hass.config_entries.options.async_init(entry.entry_id)
    with patch("custom_components.snake_climate.config_flow.async_fetch_normals", side_effect=ClimateFetchError("x")):
        r2 = await hass.config_entries.options.async_configure(r["flow_id"], {"location": {"latitude": 50, "longitude": 0}, "season_mode": "auto"})
        assert r2["errors"] == {"base": "climate_fetch_failed"}
        r3 = await hass.config_entries.options.async_configure(r["flow_id"], {"location": {"latitude": -12.5, "longitude": 130.95}, "season_mode": "auto"})
    assert r3["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.nipper_climate_native_temperature").attributes["climate_source"].startswith("Bundled")
    # restored values survive reload
    assert float(hass.states.get("number.nipper_climate_maximum_temperature").state) == 31
    assert hass.states.get("switch.nipper_climate_brumation").state == "on"

async def test_fetch_parse(hass, aioclient_mock):
    from custom_components.snake_climate.climate import async_fetch_normals, ARCHIVE_URL
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    times = [f"2000-{m:02d}-{d:02d}" for m in range(1,13) for d in (1,2)]
    aioclient_mock.get(ARCHIVE_URL, json={"timezone": "Australia/Darwin", "daily": {"time": times,
        "temperature_2m_max": [30.0]*24, "temperature_2m_min": {"unit": "C", "data": [20.0]*23 + [None]}}})
    mx, mn, tz = await async_fetch_normals(async_get_clientsession(hass), -12.4, 130.9)
    assert tz == "Australia/Darwin" and mx[0] == 30.0 and mn[11] == 20.0
