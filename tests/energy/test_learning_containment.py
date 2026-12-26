"""Appliance learning is experimental: a failing start must not break the entry, and every meter learns alone."""
import os
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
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
    assert entry.runtime_data.live is None                      # nothing reads the meter for nobody
    assert [m["learning"] for m in meters(hass)] in ([], [False])


async def test_two_meters_learn_each_in_a_database_of_its_own(hass, mock_meter, tmp_path):
    mock_meter()
    first = await _setup(hass, {}, tmp_path)
    second = MockConfigEntry(domain=DOMAIN, data=METER_DATA, options={}, entry_id="second_entry")
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    assert second.state is ConfigEntryState.LOADED
    assert first.runtime_data.nilm is not None and second.runtime_data.nilm is not None
    first_db, second_db = first.runtime_data.nilm.store.path, second.runtime_data.nilm.store.path
    assert first_db != second_db
    # the first one is the main meter, the second a group circuit
    roles = {m["entry_id"]: m["role"] for m in meters(hass)}
    assert roles == {first.entry_id: "main", "second_entry": "group"}

    # unloading one leaves the other learning
    assert await hass.config_entries.async_unload(second.entry_id)
    await hass.async_block_till_done()
    assert first.runtime_data.nilm is not None and first.runtime_data.nilm.store.path == first_db
    assert os.path.basename(first_db) != os.path.basename(second_db)


async def test_with_rooms_chosen_only_devices_in_those_rooms_are_followed(hass, mock_meter, tmp_path):
    """A reading with no room (a plug or a helper sensor of another home) never feeds this home's learning."""
    from homeassistant.helpers import area_registry as ar, entity_registry as er

    mock_meter()
    home = ar.async_get(hass).async_create("Home kitchen")
    reg = er.async_get(hass)
    mine = reg.async_get_or_create("sensor", "shelly", "plug-a", suggested_object_id="home_power",
                                   original_device_class="power")
    reg.async_update_entity(mine.entity_id, area_id=home.id)
    no_room = reg.async_get_or_create("sensor", "template", "tpl-b", suggested_object_id="other_house_power",
                                      original_device_class="power")
    for e in (mine, no_room):
        hass.states.async_set(e.entity_id, "500", {"unit_of_measurement": "W", "device_class": "power"})
    entry = await _setup(hass, {"appliance_learning": True, "appliance_areas": [home.id]}, tmp_path)
    rt = entry.runtime_data.nilm
    assert mine.entity_id in rt.meters.meters and no_room.entity_id not in rt.meters.meters


async def test_the_same_kind_of_unknown_event_is_announced_once_in_a_while(hass, mock_meter, tmp_path):
    """A thermostat load that cycles every minute is one message, not sixty."""
    mock_meter()
    entry = await _setup(hass, {"appliance_learning": True}, tmp_path)
    rt = entry.runtime_data.nilm
    ev = lambda w, ph=1: {"power_w": w, "phases": ph}        # noqa: E731
    assert rt._announce_unknown(ev(1300)) is True
    assert rt._announce_unknown(ev(1310)) is False           # the same load again
    assert rt._announce_unknown(ev(250)) is False            # a small one is only counted
    assert rt._announce_unknown(ev(1300, 3)) is True         # another phase count is another kind
    assert rt._announce_unknown(ev(6000)) is True and rt._announce_unknown(ev(2200)) is True
    assert rt._announce_unknown(ev(4000)) is False           # no more than four an hour


async def test_a_whole_connection_duplicate_follows_no_devices_and_announces_nothing(hass, mock_meter, tmp_path):
    """A second meter on the same connection is a reference: no appliances of its own, no events."""
    from homeassistant.helpers import entity_registry as er

    mock_meter()
    reg = er.async_get(hass)
    plug = reg.async_get_or_create("sensor", "shelly", "plug-x", suggested_object_id="plug_power",
                                   original_device_class="power")
    hass.states.async_set(plug.entity_id, "500", {"unit_of_measurement": "W", "device_class": "power"})
    entry = await _setup(hass, {"appliance_learning": True}, tmp_path)
    rt = entry.runtime_data.nilm
    assert rt._is_duplicate() is False and rt._discover()
    rt.entry.runtime_data.role = "duplicate"
    assert rt._is_duplicate() is True and rt._discover() == []


async def test_no_guess_is_a_charger_when_the_measured_chargers_are_idle(hass, mock_meter, tmp_path):
    """The charger's own sensor says it does not charge: a 3-phase load is not offered as a Wallbox."""
    from custom_components.cozify.energy.nilm.signatures import Cycle

    mock_meter()
    entry = await _setup(hass, {"appliance_learning": True}, tmp_path)
    rt = entry.runtime_data.nilm
    cyc = Cycle(1000.0, 1100.0, [1500.0, 1500.0, 1500.0])
    guesses = [{"name": "Wallbox", "score": 0.4}, {"name": "Sauna heater", "score": 0.3}]
    assert rt._plausible(cyc, guesses) == guesses                       # no charger measured: nothing to say
    rt.meters.add("sensor.left", "Wallbox Left", role="charger")
    assert [a["name"] for a in rt._plausible(cyc, guesses)] == ["Sauna heater"]
