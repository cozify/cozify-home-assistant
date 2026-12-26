"""Moving from the Cozify HAN (cozify_han) and Cozify HUB (cozify_hub) integrations: the entries are
imported, every entity moves here with its entity id (and so its history), and the devices are made again
with the user's names, areas and labels. The old registries here are shaped as the old integrations' last
releases leave them. The appliance learning of a Cozify HAN 1.1 is in tests/energy/test_takeover.py."""
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryDisabler, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr

from custom_components.cozify import takeover
from custom_components.cozify.energy import takeover as learning
from custom_components.cozify.config_flow import CozifyConfigFlow
from custom_components.cozify.const import DOMAIN, EFFECT_TARIFF_NAMES, MOVED_FROM, TAKEOVER

from .common import MockConfigEntry
from .han.conftest import HAN_INFO, HOST, mock_han  # noqa: F401 - the fixture
from .hub.conftest import DEVICES, HUB_ID, entry_data, hub_api  # noqa: F401 - the fixture

UUID = HAN_INFO["uuid"]
MAC = HAN_INFO["mac"]
HAN_ID = "old_han_0001"
SERIAL = "SN-A01-0000"
HUB_ENTRY = "old_hub_0001"
# what the hub reports of the HAN behind it: the same HAN as HAN_INFO, by its uuid (the serial number
# match is in tests/hub/test_han_link.py)
HAN_READER = {"name": "Cozify HAN", "type": "HAN_READER", "manufacturer": "Cozify", "model": "HAN", "uuid": UUID,
              "capabilities": {"values": ["MEASURE_POWER", "PHASE_P", "RSSI"]},
              "state": {"type": "STATE_POWER_METER", "activePower": 1500, "totalPower": 12345.6,
                        "phaseP": [500, 400, 600], "rssi": -60, "reachable": True}}
HAN_ENTITIES = {"pi_0": "sensor.cozify_han_power_import_total", "pi_1": "sensor.cozify_han_power_import_l1",
                "ic": "sensor.cozify_han_energy_import", "price_total": "sensor.cozify_han_electricity_price",
                "u_1": "sensor.cozify_han_voltage_l1", "cheap_now": "binary_sensor.cozify_han_cheap_now"}


def _old_han(hass, *, disabled=True, options=None):
    """A Cozify HAN 1.12 entry as its last release leaves it: on the HAN's uuid, the device on the uuid with
    its MAC as a connection, in a room and renamed by the user; one entity disabled by the user."""
    han = MockConfigEntry(domain="cozify_han", entry_id=HAN_ID, title="Cozify HAN", unique_id=UUID,
                          data={"host": HOST}, options=options or {"prefer_sse": False, "price_margin": 0.5},
                          version=1, minor_version=3,
                          disabled_by=ConfigEntryDisabler.USER if disabled else None)
    han.add_to_hass(hass)
    area = ar.async_get(hass).async_get_or_create("Utility room")
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(config_entry_id=HAN_ID, identifiers={("cozify_han", UUID)},
                                         connections={(dr.CONNECTION_NETWORK_MAC, MAC)}, name="Cozify HAN",
                                         manufacturer="Cozify", model="HAN Reader",
                                         serial_number=HAN_INFO["serial"])
    devices.async_update_device(device.id, area_id=area.id, name_by_user="Meter")
    reg = er.async_get(hass)
    for key, entity_id in HAN_ENTITIES.items():
        domain, object_id = entity_id.split(".", 1)
        reg.async_get_or_create(
            domain, "cozify_han", f"{HAN_ID}_{key}", config_entry=han, device_id=device.id,
            suggested_object_id=object_id,
            # disabling the entry disables its entities "by config entry"; the user had disabled the voltage
            disabled_by=er.RegistryEntryDisabler.USER if key == "u_1"
            else er.RegistryEntryDisabler.CONFIG_ENTRY if disabled else None)
    return han, device, area


def _old_hub(hass, *, version=2, han_device=None, disabled=True):
    """A Cozify HUB entry as its last release leaves it: the hub, a light and a plug behind it, a scene; with a
    HAN that a Cozify HAN entry also shows, the hub's signal strength entity of it on that HAN's device,
    hidden by the integration."""
    data = entry_data()
    data.pop("kind")
    if version == 1:
        data = {"email": data["email"], "hub_host": data["hub_host"], "hub_port": 8893,
                "cloud_token": data["cloud_token"], "hub_token": data["hub_token"], "hub_id": HUB_ID}
    hub = MockConfigEntry(domain="cozify_hub", entry_id=HUB_ENTRY, title="Cozify HUB", unique_id=HUB_ID, data=data,
                          version=version, disabled_by=ConfigEntryDisabler.USER if disabled else None)
    hub.add_to_hass(hass)
    devices, reg = dr.async_get(hass), er.async_get(hass)
    area = ar.async_get(hass).async_get_or_create("Hall")
    own = devices.async_get_or_create(config_entry_id=HUB_ENTRY, identifiers={("cozify_hub", HUB_ID)},
                                      name="Home hub", manufacturer="Cozify")
    light = devices.async_get_or_create(config_entry_id=HUB_ENTRY, identifiers={("cozify_hub", "dev-light")},
                                        name="Ceiling")
    label = lr.async_get(hass).async_create("Lights")
    # via the hub, set by update: async_get_or_create takes via_device_id only from HA 2026.8
    devices.async_update_device(light.id, area_id=area.id, labels={label.label_id}, via_device_id=own.id)
    plug = devices.async_get_or_create(config_entry_id=HUB_ENTRY, identifiers={("cozify_hub", "dev-plug")},
                                       name="Plug")
    devices.async_update_device(plug.id, via_device_id=own.id)
    off = er.RegistryEntryDisabler.CONFIG_ENTRY if disabled else None
    prefix = "cozify_hub_" if version == 1 else ""
    ids = {
        "light": reg.async_get_or_create("light", "cozify_hub", f"{prefix}dev-light", config_entry=hub,
                                         device_id=light.id, suggested_object_id="ceiling", disabled_by=off),
        "power": reg.async_get_or_create("sensor", "cozify_hub",
                                         f"{prefix}dev-plug_{'activePower' if version == 1 else 'active_power'}",
                                         config_entry=hub, device_id=plug.id, suggested_object_id="plug_power",
                                         disabled_by=off),
        "scene": reg.async_get_or_create("scene", "cozify_hub", "cozify_hub_scene_scene-1", config_entry=hub,
                                         suggested_object_id="evening", disabled_by=off),
    }
    if han_device is not None:
        ids["rssi"] = reg.async_get_or_create(
            "sensor", "cozify_hub", "dev-han_rssi", config_entry=hub, device_id=han_device.id,
            suggested_object_id="cozify_han_signal_strength", disabled_by=off,
            hidden_by=er.RegistryEntryHider.INTEGRATION)
    return hub, own, area, {k: v.entity_id for k, v in ids.items()}


async def _move(hass, old_id):
    """Add → Cozify → Move from …, pick the old entry."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU and result["menu_options"][0] == "move"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "move"})
    assert result["step_id"] == "move"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"old_entry": old_id})


async def _moved(hass, old_id):
    result = await _move(hass, old_id)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    return result["result"]


def _entities(hass, entry_id):
    return {e.entity_id: e for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id)}


# --- Cozify HAN ---------------------------------------------------------------------------------------

async def test_a_cozify_han_entry_moves_with_its_entities_and_device(hass, mock_han):  # noqa: F811
    mock_han()
    _old_han(hass)
    entry = await _moved(hass, HAN_ID)
    assert entry.state is ConfigEntryState.LOADED and entry.title == "Cozify HAN" and entry.unique_id == UUID
    assert entry.data == {"host": HOST, "kind": "han", MOVED_FROM: HAN_ID,             # the move is done
                          "learning_options_taken": True}
    assert entry.options == {"prefer_sse": False, "price_margin": 0.5, "entity_names": "language"}   # the names it had

    moved = _entities(hass, entry.entry_id)
    assert set(HAN_ENTITIES.values()) <= set(moved)                                    # the same entity ids
    reg = er.async_get(hass)
    for key, entity_id in HAN_ENTITIES.items():
        e = reg.async_get(entity_id)
        assert (e.platform, e.unique_id) == (DOMAIN, f"{entry.entry_id}_{key}"), entity_id
    assert reg.async_get(HAN_ENTITIES["pi_0"]).disabled_by is None                     # enabled again
    assert reg.async_get(HAN_ENTITIES["u_1"]).disabled_by is er.RegistryEntryDisabler.USER   # the user's choice
    assert hass.states.get(HAN_ENTITIES["pi_0"]).state not in ("unavailable", "unknown")
    assert _entities(hass, HAN_ID) == {}

    device, = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.identifiers == {(DOMAIN, UUID)} and (dr.CONNECTION_NETWORK_MAC, MAC) in device.connections
    assert (device.name_by_user, device.serial_number) == ("Meter", HAN_INFO["serial"])
    assert ar.async_get(hass).async_get_area(device.area_id).name == "Utility room"
    assert dr.async_entries_for_config_entry(dr.async_get(hass), HAN_ID) == []          # the old one is gone
    assert {e.device_id for e in moved.values()} == {device.id}

    # imported once: not offered again, and the next start changes nothing
    assert takeover.candidates(hass) == []
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert menu["menu_options"] == ["han", "hub", "energy"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _entities(hass, entry.entry_id).keys() == moved.keys()


async def test_the_learning_switch_of_the_settings_tab_becomes_the_learnings_own(hass, mock_han):  # noqa: F811
    """Cozify HAN 1.2 has the learning's switch on its Settings tab (hidden in the device view): it moves as the
    learning's own switch here, shown, with its entity id; no second switch beside it."""
    mock_han()
    old, device, _area = _old_han(hass)
    reg = er.async_get(hass)
    reg.async_get_or_create("switch", "cozify_han", f"{HAN_ID}_setting_appliance_learning", config_entry=old,
                            device_id=device.id, suggested_object_id="cozify_han_appliance_learning",
                            disabled_by=er.RegistryEntryDisabler.CONFIG_ENTRY,
                            hidden_by=er.RegistryEntryHider.INTEGRATION)
    entry = await _moved(hass, HAN_ID)
    switch = reg.async_get("switch.cozify_han_appliance_learning")
    assert (switch.platform, switch.unique_id) == (DOMAIN, f"{entry.entry_id}_nilm_learning")
    assert switch.hidden_by is None and switch.disabled_by is None
    assert reg.async_get("switch.cozify_han_appliance_learning_2") is None


async def test_moved_shared_library_switch_still_controls_the_meter(hass, mock_han):  # noqa: F811
    from custom_components.cozify.energy.library_sync import SHARED_LIBRARY

    mock_han()
    old, device, _area = _old_han(hass)
    switch = er.async_get(hass).async_get_or_create(
        "switch", "cozify_han", f"{HAN_ID}_setting_share", config_entry=old, device_id=device.id,
        suggested_object_id="my_library", disabled_by=er.RegistryEntryDisabler.CONFIG_ENTRY)
    entry = await _moved(hass, HAN_ID)
    assert hass.states.get(switch.entity_id).state == "off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch.entity_id}, blocking=True)
    await hass.async_block_till_done()
    assert entry.options[SHARED_LIBRARY] is True
    assert hass.states.get(switch.entity_id).state == "on"


async def test_the_alarm_settings_of_the_old_han_come_along(hass, mock_han, hass_storage):  # noqa: F811
    mock_han()
    _old_han(hass)
    hass_storage[f"cozify_han_alarms_{HAN_ID}"] = {
        "version": 1, "minor_version": 1, "key": f"cozify_han_alarms_{HAN_ID}",
        "data": {"month": "2026-01", "peak_w": 4200.0, "warn_pct": 70.0, "effect_limit_w": 6000.0, "periods": 2.0}}
    entry = await _moved(hass, HAN_ID)
    alarms = entry.runtime_data.alarms.alarms
    assert (alarms.warn_pct, alarms.effect_limit_w, alarms.periods) == (70.0, 6000.0, 2.0)
    entry.runtime_data.alarms.set_option("warn_pct", 85.0)
    assert await hass.config_entries.async_reload(entry.entry_id)      # from here on its own settings count
    await hass.async_block_till_done()
    alarms = entry.runtime_data.alarms.alarms
    assert (alarms.warn_pct, alarms.effect_limit_w) == (85.0, 6000.0)


ALARM_ENTITIES = {"alarm_effect": "binary_sensor.cozify_han_effect_tariff_alarm",
                  "setting_alarm_effect_limit_w": "number.cozify_han_effect_tariff_limit",
                  "setting_alarm_periods": "number.cozify_han_effect_tariff_periods"}


def _alarm_names(hass, entry):
    """What the three entities are called, by key: the entity id and the name the integration gives."""
    reg = er.async_get(hass)
    ids = {key: reg.async_get_entity_id(old_id.split(".")[0], DOMAIN, f"{entry.entry_id}_{key}")
           for key, old_id in ALARM_ENTITIES.items()}
    return ids, [reg.async_get(entity_id).original_name for entity_id in ids.values()]


async def test_the_effect_tariff_entities_of_cozify_han_1_2_keep_their_names(hass, mock_han):  # noqa: F811
    mock_han()
    old, device, _area = _old_han(hass, options={"entity_names": "english"})
    reg = er.async_get(hass)
    for key, entity_id in ALARM_ENTITIES.items():
        domain, object_id = entity_id.split(".")
        reg.async_get_or_create(domain, "cozify_han", f"{HAN_ID}_{key}", config_entry=old, device_id=device.id,
                                suggested_object_id=object_id, disabled_by=er.RegistryEntryDisabler.CONFIG_ENTRY)
    entry = await _moved(hass, HAN_ID)
    english = ["Effect Tariff Alarm", "Effect Tariff Limit", "Effect Tariff Periods"]
    assert _alarm_names(hass, entry) == (ALARM_ENTITIES, english)
    assert await hass.config_entries.async_reload(entry.entry_id)       # and after every later start
    await hass.async_block_till_done()
    assert _alarm_names(hass, entry) == (ALARM_ENTITIES, english)
    # the language of Home Assistant, and back to English
    hass.config.language = "fi"
    hass.config_entries.async_update_entry(entry, options={**entry.options, "entity_names": "language"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _alarm_names(hass, entry) == (ALARM_ENTITIES,
                                         ["Tehomaksuhälytys", "Tehomaksun raja", "Tehomaksu, vartteja"])
    hass.config_entries.async_update_entry(entry, options={**entry.options, "entity_names": "english"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _alarm_names(hass, entry) == (ALARM_ENTITIES, english)


async def test_a_han_moved_from_a_release_without_the_alarms_gets_the_new_names(hass, mock_han):  # noqa: F811
    mock_han()
    _old_han(hass)
    entry = await _moved(hass, HAN_ID)
    ids, names = _alarm_names(hass, entry)
    assert names == ["Demand Charge Alarm", "Demand Charge Limit", "Demand Charge Periods"]
    assert ids["alarm_effect"] == "binary_sensor.cozify_han_demand_charge_alarm"
    assert EFFECT_TARIFF_NAMES not in entry.data


async def test_a_loaded_old_entry_is_refused_in_the_form(hass, mock_han):  # noqa: F811
    mock_han()
    old, _device, _area = _old_han(hass, disabled=False)
    old.mock_state(hass, ConfigEntryState.LOADED)
    with patch.object(CozifyConfigFlow, "_installed", return_value=True):
        result = await _move(hass, HAN_ID)
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": "old_still_loaded"}
    assert result["description_placeholders"] == {"title": "Cozify HAN"}
    # once the old integration is removed its entry never loads again: then it can be imported as it is
    old.mock_state(hass, ConfigEntryState.NOT_LOADED)
    result = await _move(hass, HAN_ID)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_the_move_waits_while_the_old_entry_is_loaded(hass, mock_han):  # noqa: F811
    """Loaded again after the form (or before a restart): nothing moves and nothing is made twice."""
    mock_han()
    old, _device, _area = _old_han(hass, disabled=False)
    old.mock_state(hass, ConfigEntryState.LOADED)
    data, options = takeover.import_entry(old)
    entry = MockConfigEntry(domain=DOMAIN, title=old.title, unique_id=UUID, data=data, options=options)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY and entry.data[TAKEOVER] == HAN_ID
    assert entry.reason and "Cozify HAN" in entry.reason
    assert len(_entities(hass, HAN_ID)) == len(HAN_ENTITIES) and _entities(hass, entry.entry_id) == {}

    old.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await hass.config_entries.async_set_disabled_by(old.entry_id, ConfigEntryDisabler.USER)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED and TAKEOVER not in entry.data
    assert set(HAN_ENTITIES.values()) <= set(_entities(hass, entry.entry_id))


async def test_an_entity_still_loaded_waits_and_the_rest_moves(hass, mock_han):  # noqa: F811
    mock_han()
    old, _device, _area = _old_han(hass)
    data, options = takeover.import_entry(old)
    entry = MockConfigEntry(domain=DOMAIN, title=old.title, unique_id=UUID, data=data, options=options)
    entry.add_to_hass(hass)
    busy = HAN_ENTITIES["ic"]
    with patch.object(takeover, "entity_sources", return_value={busy: {}}):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    reg = er.async_get(hass)
    assert reg.async_get(busy).platform == "cozify_han" and reg.async_get(HAN_ENTITIES["pi_0"]).platform == DOMAIN
    assert await hass.config_entries.async_reload(entry.entry_id)                     # let go of: it moves now
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED and reg.async_get(busy).platform == DOMAIN
    assert dr.async_entries_for_config_entry(dr.async_get(hass), HAN_ID) == []


async def test_nothing_to_move(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["menu_options"] == ["han", "hub", "energy"]          # nothing offered
    old, _device, _area = _old_han(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["menu_options"][0] == "move"
    await hass.config_entries.async_remove(old.entry_id)                # gone while the menu was open
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "move"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "nothing_to_move"
    ignored = MockConfigEntry(domain="cozify_han", source="ignore", unique_id=UUID)
    ignored.add_to_hass(hass)
    assert takeover.candidates(hass) == []                    # an ignored discovery is not an entry to move


async def test_an_old_entry_imported_twice_is_refused(hass, mock_han):  # noqa: F811
    mock_han()
    _old_han(hass)
    data, options = takeover.import_entry(hass.config_entries.async_get_entry(HAN_ID))
    MockConfigEntry(domain=DOMAIN, unique_id=UUID, data={**data, TAKEOVER: None}).add_to_hass(hass)
    assert takeover.candidates(hass) == []
    # the same HAN added anew while the old entry waits: the move is refused rather than made twice
    other = MockConfigEntry(domain="cozify_han", title="Second", unique_id=UUID, data={"host": HOST},
                            disabled_by=ConfigEntryDisabler.USER)
    other.add_to_hass(hass)
    result = await _move(hass, other.entry_id)
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


# --- Cozify HUB ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("version", [1, 2])
async def test_a_cozify_hub_entry_moves_with_its_entities_and_devices(hass, hub_api, version):  # noqa: F811
    """Version 2 (0.1 and later) and version 1 (0.0.x, other keys, a port, prefixed unique ids)."""
    hub_api["get_scenes"].return_value = {"scene-1": {"id": "scene-1", "name": "Evening"}}
    _old, _own, area, ids = _old_hub(hass, version=version)
    entry = await _moved(hass, HUB_ENTRY)
    assert entry.state is ConfigEntryState.LOADED and entry.unique_id == HUB_ID
    assert entry.data["kind"] == "hub" and entry.data["hub_id"] == HUB_ID and "hub_port" not in entry.data
    assert entry.data["connection_mode"] == "local" and entry.data[MOVED_FROM] == HUB_ENTRY
    reg = er.async_get(hass)
    assert reg.async_get(ids["light"]).unique_id == "hub_dev-light"
    assert reg.async_get(ids["power"]).unique_id == "hub_dev-plug_active_power"
    assert reg.async_get(ids["scene"]).unique_id == "hub_scene_scene-1"
    assert hass.states.get(ids["power"]).state == "12.5" and hass.states.get(ids["light"]).state == "on"
    # the scene is the same entity, not a second one beside it
    assert [e.entity_id for e in _entities(hass, entry.entry_id).values() if e.domain == "scene"] == [ids["scene"]]
    devices = {next(iter(d.identifiers))[1]: d for d in
               dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    light = devices["hub_dev-light"]
    assert light.area_id == area.id and light.labels == {"lights"}
    assert light.via_device_id == devices[f"hub_{HUB_ID}"].id
    assert dr.async_entries_for_config_entry(dr.async_get(hass), HUB_ENTRY) == []
    assert _entities(hass, HUB_ENTRY) == {}


# --- found or added again while the old entry is still there ------------------------------------------

def _han_zeroconf(host=HOST):
    from ipaddress import ip_address

    from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
    return ZeroconfServiceInfo(
        ip_address=ip_address(host), ip_addresses=[ip_address(host)], port=80, hostname="Cozify-HAN-A01-0000.local.",
        type="_cozify._tcp.local.", name="Cozify-HAN-A01-0000._cozify._tcp.local.",
        properties={"vendor": "Cozify", "model": "HAN"})


def _hub_zeroconf():
    from ipaddress import ip_address

    from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

    from .hub.conftest import HUB_IP
    return ZeroconfServiceInfo(
        ip_address=ip_address(HUB_IP), ip_addresses=[ip_address(HUB_IP)], port=8893, hostname="cozify-hub.local.",
        type="_cozify._tcp.local.", name="cozify-hub._cozify._tcp.local.", properties={"Cozify Hub": HUB_ID})


async def _confirm_move(hass, result):
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "move_found", result
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    return result["result"]


@pytest.mark.parametrize("disabled", [False, True], ids=["in-use", "disabled"])
async def test_a_han_found_again_moves_its_old_entry(hass, mock_han, disabled):  # noqa: F811
    """Found over mDNS while Cozify HAN still has it: the move is offered, not a second HAN. Confirming
    disables the old entry (if it is not already) and moves it, entity ids and all."""
    mock_han()
    old, _device, _area = _old_han(hass, disabled=disabled)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "zeroconf"}, data=_han_zeroconf())
    assert result["description_placeholders"] == {"title": "Cozify HAN", "integration": "Cozify HAN"}
    entry = await _confirm_move(hass, result)
    assert old.disabled_by is ConfigEntryDisabler.USER
    assert entry.data[MOVED_FROM] == HAN_ID and entry.unique_id == UUID and entry.state is ConfigEntryState.LOADED
    assert set(HAN_ENTITIES.values()) <= set(_entities(hass, entry.entry_id))
    assert _entities(hass, HAN_ID) == {}
    # found again after the move: already here
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"}, data=_han_zeroconf())
    assert again["type"] is FlowResultType.ABORT and again["reason"] == "already_configured"


async def test_a_han_added_by_address_moves_its_old_entry(hass, mock_han):  # noqa: F811
    mock_han()
    _old_han(hass, disabled=False)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "han"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST})
    entry = await _confirm_move(hass, result)
    assert entry.data[MOVED_FROM] == HAN_ID


@pytest.mark.parametrize("old_unique_id", [SERIAL, HAN_INFO["serial"], MAC, None],
                         ids=["other-serial", "serial", "mac", "none"])
def test_old_han_entries_of_every_release_are_recognised(hass, old_unique_id):
    """By the uuid (1.1.1 and later), the serial or the MAC (earlier) or, without a unique id, by the address."""
    old = MockConfigEntry(domain="cozify_han", entry_id=HAN_ID, unique_id=old_unique_id, data={"host": HOST})
    old.add_to_hass(hass)
    found = takeover.old_han_entry(hass, HAN_INFO, HOST)
    assert found is (None if old_unique_id == SERIAL else old)        # SERIAL is another HAN's
    assert takeover.old_han_entry(hass, HAN_INFO, "192.0.2.99") is (old if old_unique_id not in (SERIAL, None)
                                                                    else None)


def test_an_old_han_without_a_unique_id_is_recognised_by_its_devices_mac(hass):
    old = MockConfigEntry(domain="cozify_han", entry_id=HAN_ID, unique_id=None, data={"host": "192.0.2.99"})
    old.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(config_entry_id=HAN_ID, identifiers={("cozify_han", MAC.upper())})
    assert takeover.old_han_entry(hass, HAN_INFO, HOST) is old


def test_an_old_han_whose_device_has_another_mac_is_not_taken_by_its_address(hass):
    """An address can have been given to another HAN since: a MAC that does not match wins over it."""
    old = MockConfigEntry(domain="cozify_han", entry_id=HAN_ID, unique_id=None, data={"host": HOST})
    old.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(config_entry_id=HAN_ID,
                                           connections={(dr.CONNECTION_NETWORK_MAC, "11:22:33:44:55:66")})
    assert takeover.old_han_entry(hass, HAN_INFO, HOST) is None


async def test_the_moved_han_takes_the_address_it_answered_at(hass, mock_han):  # noqa: F811
    """The old entry may hold an address that is no longer the HAN's; the move keeps the one just checked."""
    mock_han()
    old, _device, _area = _old_han(hass, disabled=False)
    hass.config_entries.async_update_entry(old, data={"host": "192.0.2.99"})
    entry = await _confirm_move(hass, await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "zeroconf"}, data=_han_zeroconf()))
    assert entry.data["host"] == HOST and entry.state is ConfigEntryState.LOADED


async def test_an_ignored_or_moved_old_entry_is_not_offered(hass, mock_han):  # noqa: F811
    mock_han()
    MockConfigEntry(domain="cozify_han", entry_id=HAN_ID, unique_id=UUID, data={"host": HOST},
                    source="ignore").add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "zeroconf"}, data=_han_zeroconf())
    assert result["step_id"] == "discovery_confirm"


async def test_a_hub_found_again_moves_its_old_entry(hass, hub_api):  # noqa: F811
    """Found over mDNS while Cozify HUB still has it: moved with its own sign-in, no new code needed."""
    from custom_components.cozify.hub.api import CozifyHubAuth

    old, _own, _area, ids = _old_hub(hass, disabled=False)
    hass.config_entries.async_update_entry(old, data={**old.data, "hub_host": "192.0.2.99"})   # a stale address
    with patch.object(CozifyHubAuth, "get_hub_info_local", return_value={"reachable": True, "hubId": HUB_ID}):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "zeroconf"}, data=_hub_zeroconf())
    assert result["description_placeholders"] == {"title": "Cozify HUB", "integration": "Cozify HUB"}
    entry = await _confirm_move(hass, result)
    assert entry.unique_id == HUB_ID and entry.data[MOVED_FROM] == HUB_ENTRY
    assert entry.data["connection_mode"] == "local" and entry.data["hub_host"] == _hub_zeroconf().host
    assert er.async_get(hass).async_get(ids["light"]).platform == DOMAIN


@pytest.mark.parametrize("host", ["192.0.2.50", None], ids=["local", "remote"])
async def test_a_hub_picked_after_signing_in_moves_with_that_sign_in_and_connection(hass, host):
    """Picked from the account's hubs (or reached through the relay): the old entry moves with the fresh sign-in
    and the connection that was chosen, not its old address."""
    old = MockConfigEntry(domain="cozify_hub", entry_id=HUB_ENTRY, unique_id=HUB_ID,
                          data={**entry_data(), "hub_host": "192.0.2.99"})
    old.add_to_hass(hass)
    flow = CozifyConfigFlow()
    flow.hass, flow.context = hass, {"source": SOURCE_USER}
    flow._email, flow._cloud_token, flow._hub_keys = "new@example.com", "new-cloud", {HUB_ID: "new-key"}
    flow._remote_cloud = "https://relay.invalid"
    result = await flow._create_entry(HUB_ID, host, {"version": "1.14.20"})
    assert result["step_id"] == "move_found"
    updates = flow._move_updates
    assert updates["hub_host"] == host and updates["hub_version"] == "1.14.20"
    assert (updates["email"], updates["cloud_token"], updates["hub_token"]) == ("new@example.com", "new-cloud", "new-key")
    assert updates["connection_mode"] == ("local" if host else "cloud")
    assert ("cloud_url" in updates) is (host is None)


def test_an_old_hub_is_recognised_by_its_hub_id(hass):
    old = MockConfigEntry(domain="cozify_hub", entry_id=HUB_ENTRY, unique_id=None, data={"hub_id": HUB_ID})
    old.add_to_hass(hass)
    assert takeover.old_hub_entry(hass, HUB_ID) is old
    assert takeover.old_hub_entry(hass, "another-hub") is None


# --- a HAN behind a hub: one device -------------------------------------------------------------------

async def test_hub_reloading_during_han_move_keeps_learning_switch_ids(hass, mock_han, hub_api):
    from custom_components.cozify import han

    mock_han()
    hub_api["get_devices"].return_value = {**DEVICES, "dev-han": HAN_READER}
    _, device, _ = _old_han(hass)
    _old_hub(hass, han_device=device)
    hub = await _moved(hass, HUB_ENTRY)
    reg = er.async_get(hass)
    switches = {key: reg.async_get_entity_id("switch", DOMAIN, f"hub_dev-han_{key}")
                for key in ("nilm_learning", "nilm_show_in_dashboard")}
    assert all(switches.values())

    async def unload_during_move(hass, entry):
        # The hub has no runtime data during a reload. Only the hub knew the reader's UUID.
        assert await hass.config_entries.async_unload(hub.entry_id)
        await takeover.async_take_over(hass, entry)

    with patch.object(han, "async_take_over", unload_during_move):
        direct = await _moved(hass, HAN_ID)
    assert await hass.config_entries.async_setup(hub.entry_id)
    await hass.async_block_till_done()
    for key, entity_id in switches.items():
        assert reg.async_get_entity_id("switch", DOMAIN, f"{direct.entry_id}_{key}") == entity_id
        assert reg.async_get_entity_id("switch", DOMAIN, f"hub_dev-han_{key}") is None


@pytest.mark.parametrize("han_first", [True, False])
@pytest.mark.parametrize("match", ["uuid", "serial"])
async def test_a_han_behind_the_hub_stays_one_device_in_either_order(hass, mock_han, hub_api, han_first, match):  # noqa: F811
    """The old hub had put its signal strength entity of the HAN on the old HAN integration's device, hidden.
    Whichever entry is imported first, it ends on the new HAN device, still hidden, and the hub makes no
    device or measurements of its own for that HAN. The hub tells the HAN by its uuid, or (as the old hub
    releases matched it) only by the serial number in its model."""
    reader = HAN_READER
    if match == "serial":
        reader = {k: v for k, v in HAN_READER.items() if k != "uuid"} | {"model": f"HAN {SERIAL}"}
    with patch.dict(HAN_INFO, {"serial": SERIAL}):
        mock_han()
        await _han_behind_the_hub(hass, hub_api, reader, han_first)


async def _han_behind_the_hub(hass, hub_api, reader, han_first):
    hub_api["get_devices"].return_value = {**DEVICES, "dev-han": reader}
    _han, han_device, _area = _old_han(hass)
    _hub, _own, _area, ids = _old_hub(hass, han_device=han_device)
    order = (HAN_ID, HUB_ENTRY) if han_first else (HUB_ENTRY, HAN_ID)
    for old_id in order:
        await _moved(hass, old_id)
        await hass.async_block_till_done()
    han = next(e for e in hass.config_entries.async_entries(DOMAIN) if e.data["kind"] == "han")
    hub = next(e for e in hass.config_entries.async_entries(DOMAIN) if e.data["kind"] == "hub")
    assert han.state is ConfigEntryState.LOADED and hub.state is ConfigEntryState.LOADED
    new_han_device, = dr.async_entries_for_config_entry(dr.async_get(hass), han.entry_id)
    rssi = er.async_get(hass).async_get(ids["rssi"])
    assert (rssi.platform, rssi.unique_id, rssi.config_entry_id) == (DOMAIN, "hub_dev-han_rssi", hub.entry_id)
    assert rssi.device_id == new_han_device.id and rssi.hidden_by is er.RegistryEntryHider.INTEGRATION
    hub_ids = {e.unique_id for e in _entities(hass, hub.entry_id).values()}
    assert {u for u in hub_ids if u.startswith("hub_dev-han")} == {"hub_dev-han_rssi"}      # no second set
    assert not [d for d in dr.async_entries_for_config_entry(dr.async_get(hass), hub.entry_id)
                if (DOMAIN, "hub_dev-han") in d.identifiers]
    assert dr.async_get(hass).async_get(han_device.id) is None


# --- the unique id scheme -----------------------------------------------------------------------------

def test_the_learning_switch_of_cozify_han_1_2_is_the_learnings_own_switch_here():
    old = MockConfigEntry(domain="cozify_han", entry_id=HAN_ID)
    new = MockConfigEntry(domain=DOMAIN, entry_id="NEW")
    assert takeover.han_unique_id(old, new, f"{HAN_ID}_setting_appliance_learning") == "NEW_nilm_learning"
    assert takeover.han_unique_id(old, new, f"{HAN_ID}_setting_prefer_sse") == "NEW_setting_prefer_sse"


def test_the_unique_ids_of_the_kinds_never_meet():
    old_han = MockConfigEntry(domain="cozify_han", entry_id="01OLDHAN")
    old_hub = MockConfigEntry(domain="cozify_hub", entry_id="01OLDHUB", version=2)
    new = MockConfigEntry(domain=DOMAIN, entry_id="01NEW")
    assert takeover.han_unique_id(old_han, new, "01OLDHAN_pi_1") == "01NEW_pi_1"
    assert takeover.han_unique_id(old_han, new, "01OLDHAN_nilm_status") is None        # the learning's own
    assert takeover.han_unique_id(old_han, new, "someone_else") is None
    # the settings and alarms of a Cozify HAN have no learning prefix: they would pass through unchanged
    for key in ("alarm_fuse", "alarm_effect", "setting_alarm_warn_pct", "setting_alarm_effect_limit_w",
                "setting_alarm_periods", "setting_update_interval", "setting_price_margin", "setting_electricity_tax",
                "setting_fee_energy_month", "setting_fee_transfer_month", "setting_dashboard_advanced",
                "setting_prefer_sse"):
        assert takeover.han_unique_id(old_han, new, f"01OLDHAN_{key}") == f"01NEW_{key}"
        assert not key.startswith(learning.LEARNING_PREFIXES)
    assert takeover.hub_unique_id(old_hub, new, "dev-1_power") == "hub_dev-1_power"
    assert takeover.hub_unique_id(old_hub, new, "cozify_hub_scene_s1") == "hub_scene_s1"
    v1 = MockConfigEntry(domain="cozify_hub", version=1)
    assert takeover.hub_unique_id(v1, new, "cozify_hub_dev-1_selfMotion") == "hub_dev-1_motion"
    assert takeover.hub_unique_id(v1, new, "cozify_hub_dev-1") == "hub_dev-1"
    assert takeover.han_identifier(old_han, new, "01OLDHAN") == "01NEW"
    assert takeover.han_identifier(old_han, new, UUID) == UUID
    assert takeover.hub_identifier(old_hub, new, HUB_ID) == f"hub_{HUB_ID}"
