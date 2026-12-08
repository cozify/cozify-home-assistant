"""Constants of the Cozify HUB entries (kind "hub")."""
from datetime import timedelta

from ..const import DOMAIN, KIND, KIND_HAN, KIND_HUB  # noqa: F401
MANUFACTURER = "Cozify"

# API Configuration
# The Cozify cloud. One account and one sign-in serve both production addresses; a hub talks to the one its
# firmware knows, so the remote relay to a hub goes there: before 1.14.15 api.cozify.fi, from 1.14.15 cloudapi.cozify.io.
CLOUD_URL = "https://cloudapi.cozify.io/ui/0.2"
CLOUD_URL_LEGACY = "https://api.cozify.fi/ui/0.2"
CLOUD_URL_DEVELOPMENT = "https://testapi.cozify.fi/ui/0.2"
CLOUD_URL_SINCE = (1, 14, 15)
# Hub API prefix when the hub's version is not known: /cc/<first two version components>/
DEFAULT_API_VERSION = "1.14"
COZIFY_LOCAL_API_PORT = 8893

# Connection modes
CONNECTION_MODE_CLOUD = "cloud"
CONNECTION_MODE_LOCAL = "local"

# API environments
API_ENVIRONMENT_PRODUCTION = "production"
API_ENVIRONMENT_DEVELOPMENT = "development"

# Scan intervals
DEFAULT_SCAN_INTERVAL_CLOUD = timedelta(seconds=30)
DEFAULT_SCAN_INTERVAL_LOCAL = timedelta(seconds=10)

# Configuration keys
CONF_CONNECTION_MODE = "connection_mode"
CONF_API_ENVIRONMENT = "api_environment"
CONF_CLOUD_TOKEN = "cloud_token"
CONF_HUB_ID = "hub_id"
CONF_HUB_TOKEN = "hub_token"
CONF_HUB_NAME = "hub_name"
CONF_HUB_HOST = "hub_host"
CONF_HUB_PORT = "hub_port"  # 0.0.x only; removed by the migration to version 2
CONF_EMAIL = "email"
CONF_CLOUD_URL = "cloud_url"  # the cloud whose relay last answered for a remote hub
CONF_HUB_VERSION = "hub_version"  # firmware version the hub last reported, e.g. 1.14.12.20

# Platforms: the hub's devices', and the ones only the appliance learning of its meters has (select, text, button)
PLATFORMS = [
    "binary_sensor",
    "climate",
    "cover",
    "fan",
    "light",
    "scene",
    "sensor",
    "switch",
    "valve",
    "select",
    "text",
    "button",
]

# Capability → platform mapping
CAPABILITY_PLATFORM_MAP = {
    "TEMPERATURE": "sensor",
    "HUMIDITY": "sensor",
    "PRESSURE": "sensor",
    "LUX": "sensor",
    "CO2": "sensor",
    "VOC": "sensor",
    "ACTIVE_POWER": "sensor",
    "MEASURE_POWER": "sensor",
    "POWER_METER": "sensor",
    "FLOW": "sensor",
    "FLOW_VOLUME": "sensor",
    "FLOW_TEMPERATURE": "sensor",
    "RSSI": "sensor",
    "BATTERY_U": "sensor",
    "BATTERY_C": "sensor",
    "MOTION": "binary_sensor",
    "SELF_MOTION": "binary_sensor",
    "CONTACT": "binary_sensor",
    "SMOKE": "binary_sensor",
    "MOISTURE": "binary_sensor",
    "TWILIGHT": "binary_sensor",
    "LOW_TEMP": "binary_sensor",
    "HIGH_TEMP": "binary_sensor",
    "CO": "binary_sensor",
    "GENERATE_ALERT": "binary_sensor",
    "ON_OFF": "switch",
    "SIGNAL": "switch",
    "BRIGHTNESS": "light",
    "COLOR_HS": "light",
    "COLOR_TEMP": "light",
    "THERMOSTAT": "climate",
    "HVAC": "climate",
    "CONTROL_TEMPERATURE": "climate",
    "AIRCON": "climate",
    "BLINDS": "cover",
    "LIFT": "cover",
    "TILT": "cover",
    "SHUTTER": "cover",
    "VU": "fan",
    "FAN_MODE": "fan",
    "VALVE": "valve",
}
