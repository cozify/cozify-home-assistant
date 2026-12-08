"""How a Cozify HUB entry reaches its hub: local first, the cloud relay as the fallback.

- A local entry (``connection_mode`` local) polls the hub's local API at ``hub_host``. When that address stops
  answering, the entry stays local: its entities go unavailable (setup retries, or the coordinator's unreachable
  state), and the address is updated by the hub's mDNS announcement (config_flow) or by adding the hub again with the
  new address. It never turns remote by itself: a glitch on the local network would otherwise move every poll to the
  cloud, and remote use is a paid feature that may not be there.
- A remote entry (``connection_mode`` cloud, made when the hub was not found on the network and the user chose the
  relay) keeps looking for the hub on the local network: at every setup, every LOCAL_SEARCH_INTERVAL while loaded,
  and whenever the hub announces itself over mDNS. As soon as a local address answers as the hub, the entry turns
  local with that address and reloads.
- The relay's refusals, no remote use (402) and no role or an inactive hub (403), are a repair issue, and the relay
  is asked again only after REMOTE_REFUSED_FIRST, doubling up to REMOTE_REFUSED_MAX. The count is kept per entry
  in hass.data, so it carries over setup retries (each makes a new coordinator). From Home Assistant 2026.12 the
  setup retry waits that long itself (ConfigEntryNotReady retry_after); before, a retry before the wait is over only
  looks for the hub locally. Unloading a loaded entry forgets the refusals: the next setup asks at once.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import inspect
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import CozifyHubAuth
from .const import (
    API_ENVIRONMENT_PRODUCTION,
    CONF_API_ENVIRONMENT,
    CONF_CLOUD_TOKEN,
    CONF_CONNECTION_MODE,
    CONF_HUB_HOST,
    CONF_HUB_ID,
    CONF_HUB_NAME,
    CONF_HUB_VERSION,
    CONNECTION_MODE_LOCAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

LOCAL_SEARCH_INTERVAL = timedelta(minutes=10)
# After the relay refuses (402/403): 10 min, 20, 40, then every hour. It only changes when remote use is turned on
# for the hub, and the entry turns local by itself as soon as the hub is found.
REMOTE_REFUSED_FIRST = timedelta(minutes=10)
REMOTE_REFUSED_MAX = timedelta(hours=1)
# ConfigEntryNotReady takes retry_after from Home Assistant 2026.12; before that setup retries follow Home
# Assistant's own backoff (at most 10 min), and a retry before the wait is over does not ask the relay.
RETRY_AFTER_HONOURED = "retry_after" in inspect.signature(ConfigEntryNotReady.__init__).parameters
# the repair issues of the relay's refusals (api.CozifyHubRemoteRefused.reason)
REMOTE_ISSUES = ("remote_not_allowed", "remote_refused")


async def async_find_local(hass: HomeAssistant, entry: ConfigEntry) -> tuple[str, dict[str, Any]] | None:
    """The hub's local address, if one of the cloud's LAN candidates answers as this entry's hub."""
    hub_id = entry.data.get(CONF_HUB_ID) or entry.unique_id
    token = entry.data.get(CONF_CLOUD_TOKEN)
    if not hub_id or not token:
        return None
    auth = CozifyHubAuth(async_get_clientsession(hass), entry.data.get(CONF_API_ENVIRONMENT, API_ENVIRONMENT_PRODUCTION),
                         hub_version=entry.data.get(CONF_HUB_VERSION))
    found = (await auth.find_hubs(token, wanted={hub_id})).get(hub_id)
    _LOGGER.debug("Looking for the hub on the local network: %s", "found" if found else "not found")
    return found


@callback
def async_use_local(hass: HomeAssistant, entry: ConfigEntry, host: str, info: dict[str, Any]) -> None:
    """Turn the entry local with the address found (the caller reloads it, or is setting it up)."""
    _LOGGER.info("Cozify HUB found on the local network: switching from the cloud relay to the local connection")
    version = info.get("version")
    hass.config_entries.async_update_entry(entry, data={
        **entry.data, CONF_CONNECTION_MODE: CONNECTION_MODE_LOCAL, CONF_HUB_HOST: host,
        **({CONF_HUB_VERSION: version} if version else {}),
    })
    async_clear_refusal(hass, entry)


@dataclass
class Refusal:
    """The relay's refusals in a row for one entry, and when it may be asked again."""

    reason: str
    count: int
    not_before: datetime


def _refusals(hass: HomeAssistant) -> dict[str, Refusal]:
    return hass.data.setdefault(DOMAIN, {}).setdefault("hub_refusals", {})


def refusal_wait(count: int) -> timedelta:
    """The wait after the count-th refusal in a row (count from 1)."""
    return min(REMOTE_REFUSED_FIRST * 2 ** min(max(count - 1, 0), 8), REMOTE_REFUSED_MAX)


@callback
def async_record_refusal(hass: HomeAssistant, entry: ConfigEntry, reason: str) -> timedelta:
    """One more refusal: the repair issue, and the wait before the relay is asked again."""
    previous = _refusals(hass).get(entry.entry_id)
    count = (previous.count if previous else 0) + 1
    wait = refusal_wait(count)
    _refusals(hass)[entry.entry_id] = Refusal(reason, count, dt_util.utcnow() + wait)
    async_raise_remote_issue(hass, entry, reason)
    return wait


@callback
def async_refusal(hass: HomeAssistant, entry: ConfigEntry) -> Refusal | None:
    """The refusal still waited out, if any."""
    refusal = _refusals(hass).get(entry.entry_id)
    return refusal if refusal is not None and dt_util.utcnow() < refusal.not_before else None


@callback
def async_clear_refusal(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The hub answers (or is local, or gone): forget the refusals and their issues."""
    _refusals(hass).pop(entry.entry_id, None)
    async_clear_remote_issues(hass, entry)


def remote_not_ready(refusal: Refusal) -> ConfigEntryNotReady:
    """Setup waits for the refusal's time; Home Assistant honours the delay where it can."""
    left = max((refusal.not_before - dt_util.utcnow()).total_seconds(), 0)
    message = f"The Cozify cloud refused remote use ({refusal.reason}); asking again in {round(left / 60)} min"
    if RETRY_AFTER_HONOURED:
        return ConfigEntryNotReady(message, retry_after=left)
    return ConfigEntryNotReady(message)


def _issue_id(reason: str, entry: ConfigEntry) -> str:
    return f"{reason}_{entry.entry_id}"


@callback
def async_raise_remote_issue(hass: HomeAssistant, entry: ConfigEntry, reason: str) -> None:
    """The relay refused (no remote use, or no role / an inactive hub): tell the user once, as a repair issue."""
    for other in REMOTE_ISSUES:
        if other != reason:
            ir.async_delete_issue(hass, DOMAIN, _issue_id(other, entry))
    ir.async_create_issue(
        hass, DOMAIN, _issue_id(reason, entry), is_fixable=False, severity=ir.IssueSeverity.WARNING,
        translation_key=reason,
        translation_placeholders={"hub_name": entry.data.get(CONF_HUB_NAME) or entry.title},
    )


@callback
def async_clear_remote_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    for reason in REMOTE_ISSUES:
        ir.async_delete_issue(hass, DOMAIN, _issue_id(reason, entry))
