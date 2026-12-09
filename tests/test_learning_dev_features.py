"""The development features on top of the meters' own appliance learning (energy/learning.py): the hub's own
settings next to its meters' learning, the names option and the learning entities of a hub in read-only mode."""
from unittest.mock import patch

from homeassistant.data_entry_flow import FlowResultType

from custom_components.cozify.const import DOMAIN
from custom_components.cozify.hub.readonly import READ_ONLY_PLATFORMS

from .common import MockConfigEntry
from .han.conftest import mock_han, setup_han  # noqa: F401 - the fixture
from .hub.conftest import DEVICES, HUB_ID, entry_data, hub_api  # noqa: F401 - the fixture
from .test_learning_layer import METER_3EM, _learning_entities

METER_2 = {**METER_3EM, "name": "Sauna circuit"}


async def _hub(hass, hub_api, meters, options=None):  # noqa: F811
    hub_api["get_devices"].return_value = {**DEVICES, **meters}
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HUB_ID, data=entry_data(), entry_id="hub_entry",
                            options=options or {})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_a_hub_offers_its_settings_and_each_meter_s_learning(hass, hub_api, tmp_path):  # noqa: F811
    hass.config.config_dir = str(tmp_path)
    hub = await _hub(hass, hub_api, {"dev-3em": METER_3EM, "dev-3em-2": METER_2})
    result = await hass.config_entries.options.async_init(hub.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["hub_settings", "learning_menu", "hub_report"]
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "learning_menu"})
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "hub_meter")     # two meters: which one
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"meter": "dev-3em-2"})
    assert result["type"] is FlowResultType.MENU and result["step_id"] == "learning_menu"
    assert "names" not in result["menu_options"]        # a hub's learning entities follow the hub's own names
    flow = hass.config_entries.options._progress[result["flow_id"]]
    assert flow._learning().key == "hub_dev-3em-2"
    hass.config_entries.options.async_abort(result["flow_id"])


async def test_a_hub_without_a_meter_opens_its_settings(hass, hub_api, tmp_path):  # noqa: F811
    hass.config.config_dir = str(tmp_path)
    hub = await _hub(hass, hub_api, {})
    with patch("custom_components.cozify.hub.report.PROBLEM_REPORT", False):
        result = await hass.config_entries.options.async_init(hub.entry_id)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "hub_settings")
    hass.config_entries.options.async_abort(result["flow_id"])


async def test_a_hub_in_read_only_mode_keeps_its_meters_learning(hass, hub_api, tmp_path):  # noqa: F811
    """Read-only writes nothing to the hub; the learning writes nothing to the hub either, so it stays."""
    hass.config.config_dir = str(tmp_path)
    assert {"select", "text", "button", "switch", "sensor", "binary_sensor"} <= set(READ_ONLY_PLATFORMS)
    hub = await _hub(hass, hub_api, {"dev-3em": METER_3EM}, {"read_only": True})
    domains = {e.domain for e in _learning_entities(hass, hub.entry_id)}
    assert {"select", "text", "button", "switch", "sensor"} <= domains
    assert hass.states.get("switch.heat_pump_circuit_appliance_learning").state == "on"


async def test_a_han_s_learning_has_no_names_step_of_its_own(hass, mock_han, tmp_path):  # noqa: F811
    mock_han()
    han = await setup_han(hass, {"prefer_sse": False}, tmp_path)
    result = await hass.config_entries.options.async_init(han.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "learning_menu"})
    assert result["type"] is FlowResultType.MENU and "names" not in result["menu_options"]
    hass.config_entries.options.async_abort(result["flow_id"])

