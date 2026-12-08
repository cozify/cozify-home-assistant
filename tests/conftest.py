"""Fixtures for the Cozify Energy tests."""
import importlib.util

import pytest

# Bind the custom_components package to this repository now: the test package later puts its own
# testing_config/custom_components on the path, and the loader would find only that one.
import custom_components.cozify_energy  # noqa: F401,E402

if importlib.util.find_spec("pytest_homeassistant_custom_component"):
    # up to Home Assistant 2026.10; pytest-homeassistant (2026.11+) loads itself and enables custom integrations
    pytest_plugins = "pytest_homeassistant_custom_component"

# A house meter shown by any integration: power per phase, export, reactive, total, energy and price
POWER = ["sensor.meter_power_l1", "sensor.meter_power_l2", "sensor.meter_power_l3"]
EXPORT = ["sensor.meter_export_l1", "sensor.meter_export_l2", "sensor.meter_export_l3"]
REACTIVE = ["sensor.meter_reactive_l1", "sensor.meter_reactive_l2", "sensor.meter_reactive_l3"]
TOTAL = "sensor.meter_power"
ENERGY = "sensor.meter_energy"
PRICE = "sensor.meter_price"
METER_DATA = {"source": "entities", "power": POWER, "export": EXPORT, "reactive": REACTIVE,
              "total_power": TOTAL, "energy": ENERGY, "price": PRICE}
W = {"unit_of_measurement": "W", "device_class": "power", "state_class": "measurement"}
VAR = {"unit_of_measurement": "var", "state_class": "measurement"}


def set_meter(hass, p=(200, 200, 200), export=(0, 0, 0), q=(0, 0, 0), energy=1000.5, price=0.08123):
    """Write the meter's states, as its own integration would."""
    for eid, v in zip(POWER, p):
        hass.states.async_set(eid, str(v), W)
    for eid, v in zip(EXPORT, export):
        hass.states.async_set(eid, str(v), W)
    for eid, v in zip(REACTIVE, q):
        hass.states.async_set(eid, str(v), VAR)
    hass.states.async_set(TOTAL, str(sum(p)), W)
    hass.states.async_set(ENERGY, str(energy), {"unit_of_measurement": "kWh", "device_class": "energy",
                                                "state_class": "total_increasing"})
    hass.states.async_set(PRICE, str(price), {"unit_of_measurement": "EUR/kWh"})


@pytest.fixture(autouse=True)
async def finish_pending_work(hass):
    """Saving options reloads the entry in the background; let it finish before Home Assistant stops."""
    yield
    await hass.async_block_till_done()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request):
    """Allow loading custom_components in every test (pytest-homeassistant does this by itself)."""
    if importlib.util.find_spec("pytest_homeassistant_custom_component"):
        request.getfixturevalue("enable_custom_integrations")
    yield


@pytest.fixture
def mock_meter(hass):
    """Return a function that writes the meter's states (call it before setting up an entry)."""

    def _mock(**kwargs):
        set_meter(hass, **kwargs)

    return _mock
