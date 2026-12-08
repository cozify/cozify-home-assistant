"""Unloading a Cozify HAN entry stops what it started; a reload brings everything back."""
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState

from custom_components.cozify.han.stream import HanStream

from .conftest import setup_han

POWER_L1 = "sensor.cozify_han_power_import_l1"
SOURCE = "sensor.cozify_han_data_source"


async def test_unload_stops_the_stream_and_reload_restores_it(hass, mock_han, tmp_path):
    mock_han()
    stopped = []
    original = HanStream.stop

    def stop(self):
        stopped.append(self)
        original(self)

    with patch.object(HanStream, "stop", stop):
        entry = await setup_han(hass, {"prefer_sse": True}, tmp_path)
    assert hass.states.get(SOURCE) is not None

    assert stopped == []
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(POWER_L1).state == "unavailable"
    assert len(stopped) == 1 and stopped[0].status == "stopped"  # the live stream ended with the entry

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(POWER_L1).state not in ("unavailable", "unknown")


async def test_the_coordinator_keeps_running_when_the_platforms_refuse_to_unload(hass, mock_han, tmp_path):
    mock_han()
    entry = await setup_han(hass, {}, tmp_path)
    coordinator = entry.runtime_data.coordinator
    with patch.object(hass.config_entries, "async_unload_platforms", AsyncMock(return_value=False)):
        assert not await hass.config_entries.async_unload(entry.entry_id)
    assert entry.runtime_data.coordinator is coordinator
    # the entry cannot be unloaded after a failed unload: stop what runs, so no timer is left behind
    await coordinator.async_shutdown()
    await hass.async_block_till_done()
