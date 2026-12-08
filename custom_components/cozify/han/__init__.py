"""A Cozify HAN entry (kind "han"): the meter readings, the price and the cost, read over the local network.

One entry is one HAN. The HAN is identified by the uuid in its own /han answer (identity.py); readings
come from polling and, on firmware that has it, the live stream (stream.py) through one coordinator
(coordinator.py). Every HAN learns appliances from its readings (../energy/learning.py), on by default: the
learning's entities are on the HAN's device, and its options are among the entry's.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from ..takeover import async_take_over
from .coordinator import HanConfigEntry, async_setup_han
from .dashboard import async_setup_dashboard

from ..energy.learning import PLATFORMS as LEARNING_PLATFORMS

# the HAN's own platforms first, then the ones only its appliance learning has
PLATFORMS = list(dict.fromkeys(["sensor", "binary_sensor", "select", *LEARNING_PLATFORMS]))


async def async_setup_entry(hass: HomeAssistant, entry: HanConfigEntry) -> bool:
    # the registry entries of an imported Cozify HAN move here before anything creates entities
    await async_take_over(hass, entry)
    # ... and what a Cozify HAN 1.1 learned, before anything opens the learning's database
    from ..energy.takeover import async_take_over as async_take_over_learning
    await async_take_over_learning(hass, entry)
    # ... and what a release candidate's appliance learning entry learned for this HAN
    from ..energy.takeover import async_adopt_all
    await async_adopt_all(hass, entry)
    # Read the HAN first: if it does not answer, Home Assistant retries the setup later
    entry.runtime_data = await async_setup_han(hass, entry)
    # Reloads only when the options change (compared with the options the entry was loaded with)
    entry.async_on_unload(entry.add_update_listener(update_listener))

    from . import names
    await hass.async_add_executor_job(names.load)
    from .report import async_setup_report
    async_setup_report(hass)    # report a problem: the mail and file are prepared here, sent by the user

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_setup_dashboard(hass)
    # appliance learning, after the HAN's own entities exist (it finds the meter by them)
    from ..energy.learning import async_start_all, han_learning
    await async_start_all(hass, entry, [han_learning(entry)])
    return True


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply changed options. Other entry updates (a unique id set at start, the end of a take-over) must
    not restart it."""
    han = getattr(entry, "runtime_data", None)
    if han is not None and han.options == dict(entry.options):
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """The platforms first; the appliance learning stops after that."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A HAN gone: the main meter may now be another one."""
    from ..energy.learning import async_check_roles
    async_check_roles(hass)
