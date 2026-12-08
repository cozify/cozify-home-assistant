"""Appliance learning is experimental: a failing start must not break the entry, and it runs for one meter."""
import os
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from ..common import MockConfigEntry

from custom_components.cozify.energy.const import DOMAIN
from custom_components.cozify.energy.dashboard import meters

from .conftest import METER_DATA
from .test_appliance_learning import _setup


async def test_a_failing_learning_start_leaves_the_entry_loaded(hass, mock_meter, tmp_path):
    mock_meter()
    with patch("custom_components.cozify.energy.nilm_runtime.Store", side_effect=OSError("disk full")):
        entry = await _setup(hass, {"appliance_learning": True}, tmp_path)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.nilm is None
    assert "learning_owner" not in hass.data[DOMAIN]
    assert entry.runtime_data.live is None                      # nothing reads the meter for nobody
    assert meters(hass)[0]["learning_elsewhere"] is False       # not "runs for another entry" when it failed


async def test_learning_runs_for_one_meter_at_a_time(hass, mock_meter, tmp_path):
    mock_meter()
    first = await _setup(hass, {"appliance_learning": True}, tmp_path)
    second = MockConfigEntry(domain=DOMAIN, data=METER_DATA, options={"appliance_learning": True},
                             entry_id="second_entry")
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    assert second.state is ConfigEntryState.LOADED
    assert first.runtime_data.nilm is not None
    assert second.runtime_data.nilm is None
    # the second entry's dashboard offers no learning actions (they would reach the first one)
    learning = {m["entry_id"]: (m["learning"], m["learning_elsewhere"]) for m in meters(hass)}
    assert learning == {first.entry_id: (True, False), "second_entry": (False, True)}
    first_db = first.runtime_data.nilm.store.path

    # The owner does not change because the other entry starts first (a restart, a reload)
    assert await hass.config_entries.async_unload(first.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(second.entry_id)
    await hass.async_block_till_done()
    assert second.runtime_data.nilm is None
    # Only when the first entry is disabled does the second one learn
    await hass.config_entries.async_set_disabled_by(first.entry_id, ConfigEntryDisabler.USER)
    assert await hass.config_entries.async_reload(second.entry_id)
    await hass.async_block_till_done()
    assert second.runtime_data.nilm is not None
    # ... in a database of its own: the first entry's learned appliances are left alone
    second_db = second.runtime_data.nilm.store.path
    assert second_db != first_db and os.path.exists(first_db)

