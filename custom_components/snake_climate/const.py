"""Constants and species presets for Snake Climate."""
from __future__ import annotations

DOMAIN = "snake_climate"

CONF_SPECIES = "species"
CONF_LOCATION = "location"
CONF_SEASON_MODE = "season_mode"  # auto | north | south
CONF_TIMEZONE = "timezone"
CONF_TMAX = "tmax"
CONF_TMIN = "tmin"
CONF_CLIMATE_SOURCE = "climate_source"

SEASON_AUTO = "auto"
SEASON_NORTH = "north"
SEASON_SOUTH = "south"
SOUTH_SHIFT_DAYS = 182

UPDATE_MINUTES = 5

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
NORMALS_START = "1991-01-01"
NORMALS_END = "2020-12-31"

# Fallback climate normals (°C, Jan..Dec, native calendar), used only when
# Open-Meteo can't be reached and the location is still near the preset.
#  - Eads, CO: NOAA 1991-2020 via usclimatedata.com
#  - Charleston, SC: NOAA 1991-2020 (SC State Climatology / climatestotravel);
#    Mar-May estimated
#  - Kandi, Benin: 1991-2020 normals (climate-zone.com) Jan-Jun; Jul-Dec
#    estimated from WeatherSpark
#  - Darwin Airport: BOM all-years means
PRESETS: dict[str, dict] = {
    "western_hognose": {
        "label": "Western hognose (eastern Colorado)",
        "name": "Hoggy",
        "latitude": 38.6473,
        "longitude": -102.9564,
        "timezone": "America/Denver",
        "tmax": (7.2, 8.9, 14.4, 18.9, 23.9, 30.6, 32.8, 31.7, 27.8, 20.6, 12.8, 7.2),
        "tmin": (-8.9, -7.2, -2.8, 1.7, 7.8, 13.3, 16.7, 15.6, 10.6, 2.8, -3.9, -8.3),
        "defaults": {"min_temp": 21.0, "max_temp": 33.0, "brumation_min": 10.0, "brumation_max": 15.0, "seasonal_depth": 30.0},
    },
    "corn_snake": {
        "label": "Corn snake (Charleston, SC)",
        "name": "Micky",
        "latitude": 32.78,
        "longitude": -79.93,
        "timezone": "America/New_York",
        "tmax": (15.7, 17.7, 21.1, 25.0, 28.6, 30.9, 32.3, 31.7, 29.2, 25.0, 20.6, 16.3),
        "tmin": (3.8, 5.3, 8.3, 12.2, 16.9, 20.4, 22.3, 21.9, 19.5, 13.2, 7.9, 4.1),
        "defaults": {"min_temp": 20.0, "max_temp": 31.0, "brumation_min": 10.0, "brumation_max": 15.0, "seasonal_depth": 30.0},
    },
    "royal_python": {
        "label": "Royal python (northern Benin)",
        "name": "Monty",
        "latitude": 11.8474,
        "longitude": 3.9436,
        "timezone": "Africa/Porto-Novo",
        "tmax": (33.9, 36.7, 39.4, 39.4, 36.7, 33.3, 31.1, 30.0, 30.6, 33.3, 35.0, 33.9),
        "tmin": (17.8, 21.1, 25.6, 26.7, 25.6, 23.9, 23.3, 22.8, 22.8, 22.2, 18.9, 17.2),
        "defaults": {"min_temp": 25.0, "max_temp": 35.0, "brumation_min": 22.0, "brumation_max": 28.0, "seasonal_depth": 50.0},
    },
    "childrens_python": {
        "label": "Children's python (Darwin, NT)",
        "name": "Dundee",
        "latitude": -12.4239,
        "longitude": 130.8925,
        "timezone": "Australia/Darwin",
        "tmax": (31.8, 31.5, 32.0, 32.8, 32.1, 30.8, 30.7, 31.5, 32.7, 33.4, 33.4, 32.8),
        "tmin": (24.9, 24.8, 24.6, 24.1, 22.2, 20.0, 19.3, 20.3, 23.0, 25.0, 25.4, 25.4),
        "defaults": {"min_temp": 22.0, "max_temp": 32.0, "brumation_min": 18.0, "brumation_max": 26.0, "seasonal_depth": 50.0},
    },
}

# key: (name, unit, min, max, step, default or None to use species default, icon, category)
NUMBERS: dict[str, tuple] = {
    "min_temp": ("Minimum temperature", "°C", 5.0, 40.0, 0.5, None, "mdi:thermometer-low", None),
    "max_temp": ("Maximum temperature", "°C", 5.0, 40.0, 0.5, None, "mdi:thermometer-high", None),
    "brumation_min": ("Brumation minimum", "°C", 5.0, 40.0, 0.5, None, "mdi:snowflake-thermometer", None),
    "brumation_max": ("Brumation maximum", "°C", 5.0, 40.0, 0.5, None, "mdi:snowflake-thermometer", None),
    "variation": ("Daily variation", "°C", 0.0, 3.0, 0.1, 1.0, "mdi:dice-multiple", None),
    "seasonal_depth": ("Seasonal depth", "%", 0.0, 100.0, 5.0, None, "mdi:calendar-sync", None),
    "ramp_minutes": ("Thermostat ramp time", "min", 0.0, 180.0, 5.0, 60.0, "mdi:chart-line-variant", None),
    "brightness_ref_elevation": ("Brightness reference elevation", "°", 10.0, 90.0, 1.0, 80.0, "mdi:angle-acute", None),
    "brightness_min": ("Minimum day brightness", "%", 0.0, 100.0, 1.0, 20.0, "mdi:brightness-5", None),
}
