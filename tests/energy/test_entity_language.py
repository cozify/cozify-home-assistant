"""Appliance learning entity names follow the language; the entity ids are made from the English names."""
from homeassistant.helpers import entity_registry as er

from custom_components.cozify.energy.const import DOMAIN

from .test_appliance_learning import _setup


async def test_entity_names_follow_the_language_and_the_ids_do_not(hass, mock_meter, tmp_path):
    hass.config.language = "fi"
    mock_meter()
    await _setup(hass, {}, tmp_path)
    reg = er.async_get(hass)
    ids = {e.unique_id.removeprefix("nilm_entry_"): e.entity_id for e in reg.entities.values()
           if e.platform == DOMAIN}
    assert ids["nilm_unknown"] == "sensor.cozify_energy_unknown_appliance_events"        # from the English name
    assert ids["nilm_pick"] == "select.cozify_energy_event_to_name"
    state = hass.states.get("sensor.cozify_energy_unknown_appliance_events")
    assert state.attributes["friendly_name"] == "Cozify Energy Tuntemattomat laitetapahtumat"
