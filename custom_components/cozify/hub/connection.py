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
- The relay's refusals, no remote use (402) and no role or an inactive hub (403), are a repair issue, and the
  coordinator backs off (coordinator.py) instead of asking again every 30 s.
"""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession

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
    found = (await auth.find_hubs(token)).get(hub_id)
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
    async_clear_remote_issues(hass, entry)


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
