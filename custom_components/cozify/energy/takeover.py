"""Taking over the appliance learning of a Cozify HAN (the cozify_han integration before it became part
of this one).

Cozify HAN 1.1 ran the appliance learning itself, on the HAN. Here, too, a Cozify HAN entry learns by itself
(learning.py), so what the old entry learned comes to the HAN entry imported from it (../takeover.py):

1. the learning options come with the HAN's options (../takeover.py import_entry);
2. the learning database moves to the HAN entry's name, at its setup, before anything opens it;
3. every learning entity moves to this integration with the same entity id, so its history stays; the unique
   id becomes `{HAN entry id}_<same suffix>` (the scheme of Cozify HAN 1.1).

The old entry must be disabled first, so that none of its entities is loaded while they move: while one is,
the HAN entry waits (ConfigEntryNotReady). Each step can run again: a database already moved and entities
already moved are left alone, so an interrupted take-over finishes at the next start. A HAN entry imported
before this (a release candidate) takes the learning over the same way at its next start.
"""
from __future__ import annotations

import logging
import os

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources

from ..const import MOVED_FROM
from ..takeover import finish_device, new_device_of, move_entity
from .const import DOMAIN, HAN_DOMAIN

_LOGGER = logging.getLogger(__name__)

# Unique id suffixes of the learning entities ({han entry id}_<suffix>); everything else stays with the HAN
LEARNING_PREFIXES = ("nilm_", "appliance_")
SUFFIXES = ("-journal", "-wal", "-shm")


def han_db(hass: HomeAssistant, han_id: str) -> str:
    return hass.config.path(f".storage/{HAN_DOMAIN}_appliances_{han_id}.db")


def han_legacy_db(hass: HomeAssistant) -> str:
    """Before Cozify HAN 1.1.0: one database for every HAN."""
    return hass.config.path(f".storage/{HAN_DOMAIN}_appliances.db")


def learning_entities(hass: HomeAssistant, han_id: str) -> list[er.RegistryEntry]:
    prefix = f"{han_id}_"
    return [e for e in er.async_entries_for_config_entry(er.async_get(hass), han_id)
            if e.platform == HAN_DOMAIN and (e.unique_id or "").startswith(prefix)
            and e.unique_id[len(prefix):].startswith(LEARNING_PREFIXES)]


def still_learning(hass: HomeAssistant, han_entry) -> bool:
    """The old Cozify HAN runs the learning itself while it is loaded: its database is open and its entities
    loaded."""
    if han_entry.state is ConfigEntryState.LOADED or getattr(getattr(han_entry, "runtime_data", None), "nilm", None):
        return True
    loaded = entity_sources(hass)
    return any(e.entity_id in loaded for e in learning_entities(hass, han_entry.entry_id))


def move_db(sources: list[str], target: str) -> str | None:
    """Executor: the first database that exists becomes target. The database file moves last, so an
    interrupted move is simply done again. Never overwrites: an existing target wins."""
    if os.path.exists(target):
        return None
    for source in sources:
        if not os.path.exists(source):
            continue
        for suffix in (*SUFFIXES, ""):
            if os.path.exists(source + suffix) and not os.path.exists(target + suffix):
                os.replace(source + suffix, target + suffix)
        return source
    return None


async def async_take_over(hass: HomeAssistant, entry) -> None:
    """Finish taking over the learning of the Cozify HAN 1.1 entry a HAN entry was imported from: the database
    and the entities (idempotent). Raises ConfigEntryNotReady while the old entry still has them loaded."""
    old_id = entry.data.get(MOVED_FROM)
    if not old_id:
        return
    old = hass.config_entries.async_get_entry(old_id)
    if old is not None and old.domain != HAN_DOMAIN:
        return
    from .nilm_runtime import db_path

    if old is not None and still_learning(hass, old):
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="han_still_learning")
    # before Cozify HAN 1.1.0 one database served every HAN: it belongs to an entry that learned
    sources = [han_db(hass, old_id), *([han_legacy_db(hass)] if old is not None and old.options.get("appliance_learning") else [])]
    if await hass.async_add_executor_job(move_db, sources, db_path(hass, entry.entry_id)):
        _LOGGER.info("The appliance learning database of Cozify HAN %s moved here", old_id)
    if old is None:
        return
    reg = er.async_get(hass)
    moved = 0
    old_devices: set[str] = set()
    for e in learning_entities(hass, old_id):
        new_id = f"{entry.entry_id}_{e.unique_id[len(old_id) + 1:]}"
        if reg.async_get_entity_id(e.domain, DOMAIN, new_id) is not None:
            continue                # made here already (a take-over that was interrupted)
        move_entity(reg, e, entry, new_id, new_device_of(hass, e.device_id))
        if e.device_id:
            old_devices.add(e.device_id)
        moved += 1
    # the old HAN's device, empty now, lets go of the old entry (the HAN entry has the device of its own)
    dev_reg = dr.async_get(hass)
    for device_id in old_devices:
        if (dev := dev_reg.async_get(device_id)) is not None and (new := new_device_of(hass, device_id)):
            finish_device(hass, dev, new)
    if moved:
        _LOGGER.info("Took over %s appliance learning entities from Cozify HAN", moved)
