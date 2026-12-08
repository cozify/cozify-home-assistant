"""Appliance learning is part of the meters, not a device of its own: every Cozify HAN and every 3-phase meter
behind a Cozify HUB learns by itself, on its own device. One meter is the main meter; the others are group
circuits (subtracted from it) or whole-connection duplicates (compared with it)."""
import time

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.cozify.const import DOMAIN
from custom_components.cozify.energy import learning as layer

from .common import MockConfigEntry
from .han.conftest import CONFIG, HAN_INFO, HOST, METER, PRICES, mock_han, setup_han  # noqa: F401 - the fixture
from .hub.conftest import DEVICES, HUB_ID, entry_data, hub_api  # noqa: F401 - the fixture

HOST_2 = "192.0.2.11"
HAN_INFO_2 = {**HAN_INFO, "uuid": "00000000-0000-0000-0000-0000000000a2", "serial": "SN-A01-0000",
              "mac": "aa:bb:cc:dd:ee:00"}
METER_3EM = {"name": "Heat pump circuit", "type": "POWER_METER", "manufacturer": "Shelly", "model": "3EM-63",
             "capabilities": {"values": ["MEASURE_POWER", "PHASE_P", "PHASE_I", "PHASE_U"]},
             "state": {"type": "STATE_POWER_METER", "activePower": 900, "phaseP": [100, 300, 500],
                       "phaseI": [0.5, 1.3, 2.2], "phaseU": [230.1, 229.8, 231.0], "reachable": True}}


def _learning_entities(hass, entry_id):
    return [e for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
            if "_nilm_" in (e.unique_id or "") or "_appliance_" in (e.unique_id or "")]


async def _second_han(hass, aioclient_mock, options=None):
    for path, body in (("han", HAN_INFO_2), ("meter", METER), ("configuration", CONFIG), ("meter/id", {}),
                       ("prices", PRICES)):
        aioclient_mock.get(f"http://{HOST_2}/{path}", json=body)
    aioclient_mock.get(f"http://{HOST_2}/sse", status=404)
    entry = MockConfigEntry(domain=DOMAIN, data={"kind": "han", "host": HOST_2}, entry_id="han_entry_2",
                            options={"prefer_sse": False, **(options or {})})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _hub(hass, hub_api):  # noqa: F811
    hub_api["get_devices"].return_value = {**DEVICES, "dev-3em": METER_3EM}
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HUB_ID, data=entry_data(), entry_id="hub_entry")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _set_role(hass, entry, role, enabled=True):
    """The meter's options: Appliance learning, then On or off and what the meter measures."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    if result["type"] == "menu" and "learning_menu" in result["menu_options"]:
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "learning_menu"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "learning_role"})
    assert result["step_id"] == "learning_role"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"learning_role": role,
                                                                                   "learning": enabled})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()


def _feed(learning, p):
    """The latest reading a meter's live source passed on."""
    learning.live.latest = (time.monotonic(), list(p), [0.0, 0.0, 0.0])


async def test_a_cozify_han_learns_by_itself_on_its_own_device(hass, mock_han, tmp_path):  # noqa: F811
    mock_han()
    han = await setup_han(hass, {"prefer_sse": False}, tmp_path)
    learning = layer.get(hass, han.entry_id)
    assert learning is not None and learning.nilm is not None and learning.live is not None
    assert learning.runtime_data.role == layer.ROLE_MAIN
    # no device of its own: the learning's entities are on the HAN's device, and the HAN has one device
    device, = dr.async_entries_for_config_entry(dr.async_get(hass), han.entry_id)
    assert device.name == f"Cozify HAN {HAN_INFO['serial']}"
    entities = _learning_entities(hass, han.entry_id)
    assert entities and {e.device_id for e in entities} == {device.id}
    assert not [d for e in hass.config_entries.async_entries(DOMAIN)
                for d in dr.async_entries_for_config_entry(dr.async_get(hass), e.entry_id)
                if any(i[1].startswith("energy_") for i in d.identifiers)]
    # the entity ids of Cozify HAN 1.1, whatever the device is named
    switch = hass.states.get("switch.cozify_han_appliance_learning")
    assert switch is not None and switch.state == "on"
    assert hass.states.get("sensor.cozify_han_appliance_learning_status") is not None


async def test_the_switch_turns_the_learning_of_one_meter_off_and_on(hass, mock_han, tmp_path):  # noqa: F811
    mock_han()
    han = await setup_han(hass, {"prefer_sse": False}, tmp_path)
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.cozify_han_appliance_learning"},
                                   blocking=True)
    await hass.async_block_till_done()
    assert han.options["learning"] is False and han.state is ConfigEntryState.LOADED
    learning = layer.get(hass, han.entry_id)
    assert learning.nilm is None and learning.live is None
    assert hass.states.get("switch.cozify_han_appliance_learning").state == "off"   # the switch stays
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.cozify_han_appliance_learning"},
                                   blocking=True)
    await hass.async_block_till_done()
    assert layer.get(hass, han.entry_id).nilm is not None


async def test_two_hans_the_second_is_a_group_circuit_subtracted_from_the_first(hass, mock_han, aioclient_mock,  # noqa: F811
                                                                                tmp_path):
    mock_han()
    first = await setup_han(hass, {"prefer_sse": False}, tmp_path)
    second = await _second_han(hass, aioclient_mock)
    main, group = layer.get(hass, first.entry_id), layer.get(hass, second.entry_id)
    assert layer.roles(hass) == {first.entry_id: "main", second.entry_id: "group"}
    assert main.runtime_data.role == "main" and group.runtime_data.role == "group"
    # both learn their own loads, each in a database of its own
    assert main.nilm.store.path != group.nilm.store.path
    # the main meter learns from its reading less the group circuit's, phase by phase
    _feed(group, [100.0, 300.0, 500.0])
    assert main.live._adjust([1000.0, 1000.0, 1000.0], None) == ([900.0, 700.0, 500.0], None)
    # a group circuit whose reading is old makes the main meter's reading unknown: skipped, never guessed
    group.live.latest = (time.monotonic() - layer.GROUP_STALE_S - 1, [1.0, 1.0, 1.0], None)
    assert main.live._adjust([1000.0, 1000.0, 1000.0], None) is None
    # one device each, named for its HAN
    for entry in (first, second):
        assert len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)) == 1


async def test_two_hans_the_second_measures_the_whole_connection_again(hass, mock_han, aioclient_mock,  # noqa: F811
                                                                       tmp_path):
    mock_han()
    first = await setup_han(hass, {"prefer_sse": False}, tmp_path)
    second = await _second_han(hass, aioclient_mock)
    await _set_role(hass, second, "duplicate")
    assert second.options["learning_role"] == "duplicate"
    main, duplicate = layer.get(hass, first.entry_id), layer.get(hass, second.entry_id)
    assert duplicate.runtime_data.role == "duplicate" and duplicate.nilm is not None   # it still learns
    # compared, not subtracted
    _feed(duplicate, [400.0, 300.0, 300.0])
    assert main.live._adjust([350.0, 300.0, 300.0], None) == ([350.0, 300.0, 300.0], None)
    _feed(main, [350.0, 300.0, 300.0])
    assert layer.compare(hass, duplicate) == 50.0
    compare = [e for e in _learning_entities(hass, second.entry_id) if e.unique_id.endswith("_nilm_compare")]
    assert len(compare) == 1
    assert not [e for e in _learning_entities(hass, first.entry_id) if e.unique_id.endswith("_nilm_compare")]


async def test_choosing_a_new_main_meter_makes_the_old_one_a_group_circuit(hass, mock_han, aioclient_mock,  # noqa: F811
                                                                          tmp_path):
    mock_han()
    first = await setup_han(hass, {"prefer_sse": False, "learning_role": "main"}, tmp_path)
    second = await _second_han(hass, aioclient_mock)
    await _set_role(hass, second, "main")
    await hass.async_block_till_done()
    assert layer.roles(hass) == {first.entry_id: "group", second.entry_id: "main"}
    assert first.options["learning_role"] == "group"                 # exactly one main meter
    assert layer.get(hass, first.entry_id).runtime_data.role == "group"
    assert layer.get(hass, second.entry_id).runtime_data.role == "main"


async def test_a_hub_three_phase_meter_is_a_group_circuit_of_the_han(hass, mock_han, hub_api, tmp_path):  # noqa: F811
    mock_han()
    han = await setup_han(hass, {"prefer_sse": False}, tmp_path)
    hub = await _hub(hass, hub_api)
    key = "hub_dev-3em"
    assert layer.roles(hass) == {han.entry_id: "main", key: "group"}
    meter = layer.get(hass, key)
    assert meter is not None and meter.host_id == hub.entry_id and meter.nilm is not None
    # the hub's plugs and lights are not learning meters
    assert [l.key for l in layer.registered(hass)] == [han.entry_id, key]
    # on the meter's own device, not one of its own
    device = layer.meter_device(hass, meter)
    entities = _learning_entities(hass, hub.entry_id)
    assert device is not None and entities and {e.device_id for e in entities} == {device.id}
    # subtracted from the HAN's reading
    await hass.async_block_till_done()
    main = layer.get(hass, han.entry_id)
    assert main.runtime_data.role == "main"
    _feed(meter, [100.0, 300.0, 500.0])
    assert main.live._adjust([1000.0, 1000.0, 1000.0], None) == ([900.0, 700.0, 500.0], None)


async def test_without_a_han_the_hub_meter_is_the_main_meter(hass, hub_api, tmp_path):  # noqa: F811
    hass.config.config_dir = str(tmp_path)
    await _hub(hass, hub_api)
    meter = layer.get(hass, "hub_dev-3em")
    assert layer.roles(hass) == {"hub_dev-3em": "main"} and meter.runtime_data.role == "main"


async def test_a_hub_without_a_meter_learns_nothing(hass, hub_api, tmp_path):  # noqa: F811
    hass.config.config_dir = str(tmp_path)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HUB_ID, data=entry_data())
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert layer.registered(hass) == [] and _learning_entities(hass, entry.entry_id) == []


@pytest.mark.parametrize("role", ["group", "duplicate"])
async def test_a_hub_meter_role_and_switch_are_its_own(hass, hub_api, mock_han, role, tmp_path):  # noqa: F811
    mock_han()
    await setup_han(hass, {"prefer_sse": False}, tmp_path)
    hub = await _hub(hass, hub_api)
    await _set_role(hass, hub, role, enabled=role == "group")
    await hass.async_block_till_done()
    assert hub.options["meters"]["dev-3em"]["learning_role"] == role
    meter = layer.get(hass, "hub_dev-3em")
    assert meter.enabled is (role == "group") and (meter.nilm is not None) is (role == "group")


async def test_the_learning_stands_in_for_a_config_entry(hass, tmp_path):
    """What the learning code reads from a config entry comes from the host entry."""
    from homeassistant.helpers.device_registry import DeviceInfo

    hass.config.config_dir = str(tmp_path)
    host = MockConfigEntry(domain=DOMAIN, data={"kind": "han", "host": HOST}, entry_id="host")
    host.add_to_hass(hass)
    learning = layer.han_learning(host)                     # not set up: identified by the entry id
    assert layer.identifiers_of(learning.device_info) == ((DOMAIN, "host"),)
    assert layer.identifiers_of({"identifiers": {("x", "y")}}) == (("x", "y"),) and layer.identifiers_of(None) == ()
    assert learning.domain == DOMAIN and learning.disabled_by is None and learning.enabled
    unloads = []
    learning.async_on_unload(lambda: unloads.append(1))
    assert host.update_listeners == [] and unloads == []
    # no meter yet: only its switch, and a warning
    other = layer.Learning(host, "nowhere", {"source": "hub", "meter_entry": "gone", "meter_device": "x"},
                           DeviceInfo(identifiers={(DOMAIN, "nowhere")}), "Nowhere", "Nowhere")
    await layer.async_start(hass, other)
    assert other.runtime_data.meter is None and other.nilm is None
    assert layer.meter_device(hass, other) is None
    await layer.async_stop(hass, other)
    await layer.async_stop(hass, other)                     # twice: nothing left to stop
    never = layer.Learning(host, "never", {}, DeviceInfo(identifiers=set()), "Never", "Never")
    await layer.async_stop(hass, never)                     # never started


async def test_a_hub_meter_chosen_as_main_is_demoted_by_a_new_main(hass):
    hub = MockConfigEntry(domain=DOMAIN, data={"kind": "hub"}, options={"meters": {
        "a": {"learning_role": "main"}, "b": {"learning_role": "duplicate"}}})
    assert layer._demoted(hub, "hub_b")["meters"] == {"a": {"learning_role": "group"},
                                                      "b": {"learning_role": "duplicate"}}
    assert layer._demoted(hub, "hub_a") is None             # the new main meter itself is left as it is


async def test_a_group_circuit_of_one_total_power_is_not_subtracted(hass):
    from types import SimpleNamespace

    hass.data.setdefault(DOMAIN, {})["learnings"] = {
        "single": SimpleNamespace(key="single", runtime_data=SimpleNamespace(
            role="group", live=SimpleNamespace(latest=(time.monotonic(), [500.0], None)),
            meter=SimpleNamespace(phases=1)))}
    adjust = layer._subtract_groups(hass, "main")
    assert adjust([1000.0, 1000.0, 1000.0], None) == ([1000.0, 1000.0, 1000.0], None)
