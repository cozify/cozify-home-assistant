"""Fixtures for every Cozify test."""
import importlib.util

import pytest

# Bind the custom_components package to this repository now: the test package later puts its own
# testing_config/custom_components on the path, and the loader would find only that one.
import custom_components.cozify  # noqa: F401,E402

if importlib.util.find_spec("pytest_homeassistant_custom_component"):
    # up to Home Assistant 2026.10; pytest-homeassistant (2026.11+) loads itself and enables custom integrations
    pytest_plugins = "pytest_homeassistant_custom_component"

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
