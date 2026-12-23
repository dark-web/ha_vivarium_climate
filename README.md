# Vivarium Climate

A Home Assistant custom integration that gives each reptile a device with a target
vivarium temperature following its native habitat's seasonal and day/night cycle,
scaled into a safe range you set. It also provides native sun position and light brightness.

Built for driving 8-period thermostat schedules (00, 03 … 21) with ramping, such as the
Microclimate Evo range, but the target sensor works with any thermostat.

## Install (HACS)
1. HACS → ⋮ → Custom repositories → add `https://github.com/dark-web/ha_vivarium_climate`,
   type **Integration**.
2. Download "Vivarium Climate", then restart Home Assistant.
3. Settings → Devices & services → Add integration → **Vivarium Climate**.
   Do this once per animal: name, species preset, then pick the native location on the map.
4. To move a location later, use the integration's **Configure** button.

Manual install: copy `custom_components/snake_climate` into `<config>/custom_components/`
and restart.

## Species presets
Western hognose (eastern Colorado), corn snake (Charleston, SC), royal python (northern Benin),
Children's python (Darwin, NT). A preset sets the starting temperatures and map location;
you can move the location anywhere.

## How the model works
- **Native clock on the local clock.** At 14:00 here the model uses 14:00 native local time.
  Southern-hemisphere sites are shifted 6 months (season alignment: auto), so native autumn
  falls in northern autumn.
- **Seasonal max/min** come from 1991–2020 monthly normals for the chosen location,
  interpolated by day.
- **Scaling.** The native annual range (coldest monthly min to hottest monthly max) is mapped
  linearly onto Minimum–Maximum, or Brumation minimum–maximum when Brumation is on, then
  hard-clamped to that range.
- **Seasonal depth** (0–100 %) shrinks the seasonal swing toward the annual mean. Lower values
  keep winter days warmer and leave more room for the day/night swing.
- **Daily curve.** Parton & Logan (1981): sine rise from sunrise to a peak ~1.9 h after solar
  noon, exponential fall after sunset to the next sunrise.
- **Daily variation.** Repeatable random offsets for each day's max and min (seeded by date,
  carried over 3 days so warm and cool spells persist), clipped to ± Daily variation.
- **Period setpoints.** For each 3-hour period, the mean of the curve over the part of the
  period before the ramp to the next one starts. This suits thermostats that finish the ramp at
  the period's time, such as the Evo. Set Thermostat ramp time to match your thermostat.
- **Brightness.** Sun elevation at the mapped native time ÷ reference elevation (default 80°)
  × 100, floored at Minimum day brightness while the sun is up, 0 at night.

## Entities (for an animal named Rex)
- `sensor.rex_climate_target_temperature` (attributes: today's max/min, offsets, active range,
  `schedule_today`, `schedule_tomorrow`, and `curve_today`: the target every 15 minutes from
  00:00 to 24:00, which is not kept in history)
- `sensor.rex_climate_period_00_00_setpoint` … `period_21_00_setpoint`
- `sensor.rex_climate_native_temperature` (diagnostic: unscaled native air temperature,
  monthly normals, climate source)
- `sensor.rex_climate_sun_elevation`, `_sun_azimuth`, `_brightness`, `_day_length`
- `sensor.rex_climate_sunrise_local_time`, `_solar_noon_local_time`, `_sunset_local_time`
- `binary_sensor.rex_climate_daylight`
- `switch.rex_climate_brumation`
- `number.rex_climate_minimum_temperature`, `_maximum_temperature`, `_brumation_minimum`,
  `_brumation_maximum`, `_daily_variation`, `_seasonal_depth`, `_thermostat_ramp_time`,
  `_brightness_reference_elevation`, `_minimum_day_brightness`

Values update every 5 minutes and immediately when a setting changes.

## Safety
The default ranges are starting points for a probe at or near the basking spot. Check them
against current husbandry guidance for your animal, and keep an independent thermostat or
cut-out as a hard limit. This software is provided without warranty (see LICENSE).

## Data sources and attribution
- Climate normals and time zones are fetched at setup from the
  [Open-Meteo Historical Weather API](https://open-meteo.com/) (ERA5 reanalysis),
  licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Fallback normals bundled for the presets (used only if Open-Meteo can't be reached):
  - Eads, Colorado and Charleston, South Carolina: NOAA NCEI 1991–2020 U.S. Climate Normals
    (public domain). Charleston March–May are approximate.
  - Darwin Airport: © Commonwealth of Australia, Bureau of Meteorology, CC BY 4.0.
  - Kandi, Benin: January–June from published 1991–2020 normals; July–December approximate.
- Sun positions: [astral](https://github.com/sffjunkie/astral) (bundled with Home Assistant).

## Licence
MIT — see [LICENSE](LICENSE).
