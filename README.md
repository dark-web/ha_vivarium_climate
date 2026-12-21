# Snake Climate (Home Assistant custom integration)

One device per snake. It produces a target vivarium temperature that follows the
snake's native seasonal and day/night cycle, scaled into your own min–max range,
plus native sun position and light brightness.

## Install
1. Copy `custom_components/snake_climate` into your HA config folder
   (`/config/custom_components/snake_climate`).
2. Restart Home Assistant.
3. Settings > Devices & services > Add integration > "Snake Climate".
   Do this once per snake: name, species preset, then pick the native location on the map.
   30-year (1991–2020) temperature normals and the time zone are fetched once from Open-Meteo.
   If that fails, and the point is within 100 km of the preset, bundled station normals are used.
4. To move a location later: the integration's Configure button.

## How the model works
- **Native clock on the UK clock.** At 14:00 here the model uses 14:00 native local time.
  Southern-hemisphere sites are shifted 6 months (season alignment: auto).
- **Seasonal max/min** come from monthly normals, interpolated by day.
- **Scaling.** The native annual range (coldest monthly min to hottest monthly max) is mapped
  linearly onto Minimum–Maximum (or Brumation minimum–maximum when Brumation is on).
  Results are then hard-clamped to that range.
- **Seasonal depth** (0–100 %) shrinks the seasonal swing toward the annual mean. Lower it to
  keep winter days warmer; this also leaves more room for the day/night swing.
- **Daily curve.** Parton & Logan model: sine rise from sunrise to a peak ~1.9 h after solar
  noon, exponential fall after sunset to the next sunrise.
- **Daily variation.** Repeatable random offsets for each day's max and min (seeded by
  date, carried over 3 days so warm/cool spells persist), clipped to ± Daily variation.
- **Period setpoints (00, 03 … 21).** For each EVO period, the mean of the curve over the
  part of the period after the ramp. Set Thermostat ramp time to match the EVO.
  At 180 min this is the curve value at the end of the period.
- **Brightness.** Real sun elevation at the mapped native time ÷ reference elevation (80°)
  × 100, floored at Minimum day brightness while the sun is up, 0 at night.
  Same behaviour as the existing template sensors.

## Entities (for a snake named Hoggy)
- `sensor.hoggy_climate_target_temperature` (attributes: today's max/min, offsets, active range,
  schedule_today, schedule_tomorrow)
- `sensor.hoggy_climate_period_00_00_setpoint` … `period_21_00_setpoint`
- `sensor.hoggy_climate_native_temperature` (diagnostic; unscaled native air temp, climate data)
- `sensor.hoggy_climate_sun_elevation`, `_sun_azimuth`, `_brightness`, `_day_length`
- `sensor.hoggy_climate_sunrise_local_time`, `_solar_noon_local_time`, `_sunset_local_time` (HH:MM:SS)
- `binary_sensor.hoggy_climate_daylight`
- `switch.hoggy_climate_brumation`
- `number.hoggy_climate_minimum_temperature`, `_maximum_temperature`, `_brumation_minimum`,
  `_brumation_maximum`, `_daily_variation`, `_seasonal_depth`, `_thermostat_ramp_time`,
  `_brightness_reference_elevation`, `_minimum_day_brightness`

Values update every 5 minutes and immediately when a setting changes.
