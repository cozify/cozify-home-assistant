"""Reading the Cozify HAN: the device information, the coordinator and its caches."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import timedelta
import logging
from time import monotonic
from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

try:    # Home Assistant 2026.12+: the coordinator logs an unreachable device once, at info level
    from homeassistant.helpers.update_coordinator import UpdateFailedUnreachable
except ImportError:     # older releases log the first failure (once) themselves
    UpdateFailedUnreachable = UpdateFailed

from .const import DEFAULT_INTERVAL, DOMAIN
from .identity import AnotherHan, is_another_han, is_reader_address, reader_uuid, uuid_from_info

_LOGGER = logging.getLogger(__name__)

# The HAN price (/prices) only changes at price slot boundaries, so there is no need to poll it as often
# as the meter readings. Device status (/han), configuration (/configuration) and meter identity
# (/meter/id) change rarely: read them every 5 minutes, not on every poll.
PRICES_REFRESH_SECONDS = 60
SLOW_REFRESH_SECONDS = 300
KEEP_ON_MISS_SECONDS = 60   # how long the earlier readings are shown when the meter does not answer


@dataclass
class HanData:
    """What one Cozify HAN entry keeps while it is loaded (ConfigEntry.runtime_data)."""

    coordinator: DataUpdateCoordinator
    device_info: dict[str, Any]
    host: str
    session: Any
    extras: Any                       # async_extras(current, pushed): everything except the meter readings
    options: dict[str, Any] = field(default_factory=dict)   # the options the entry was loaded with
    device_identifiers: set[tuple[str, str]] = field(default_factory=set)
    alarms: Any = None                # AlarmRuntime (alarm_entities.py): the fuse and effect tariff alarms


type HanConfigEntry = ConfigEntry[HanData]


async def async_setup_han(hass: HomeAssistant, entry: ConfigEntry) -> HanData:
    """Read the HAN once and start its coordinator; raises ConfigEntryNotReady if it does not answer."""
    host = entry.data[CONF_HOST]
    if not reader_uuid(entry.unique_id) or not is_reader_address(host):
        raise ConfigEntryError("A HAN entry requires a UUID and an IP address")
    session = async_get_clientsession(hass)

    # Latest /prices response, refreshed at most every PRICES_REFRESH_SECONDS
    price_cache = {"data": {}, "fetched": None}

    async def async_fetch_prices():
        """Return the /prices response; empty dict if the HAN does not offer it."""
        last = price_cache["fetched"]
        if last is not None and monotonic() - last < PRICES_REFRESH_SECONDS:
            return price_cache["data"]
        # Also throttles retries when the endpoint is missing or failing
        price_cache["fetched"] = monotonic()
        try:
            r_prices = await session.get(f"http://{host}/prices", ssl=False)
            if r_prices.status == 200:
                price_cache["data"] = await r_prices.json(content_type=None)
            else:
                price_cache["data"] = {}
        except Exception as err:
            _LOGGER.debug("Could not read the prices: %s", err)
            price_cache["data"] = {}
        return price_cache["data"]

    def _check_same_han(status: dict) -> None:
        """Raise AnotherHan when another HAN answers at the address (a reused IP). A loaded entry is reloaded:
        its setup then refuses the other HAN and retries, so no reading of the other HAN reaches the entities."""
        if not is_another_han(entry, status):
            return
        slow_cache["data"], slow_cache["fetched"] = {}, None
        if entry.state is ConfigEntryState.LOADED:
            _LOGGER.warning("A different Cozify HAN answers at %s; %s waits for its own HAN", host, entry.title)
            hass.config_entries.async_schedule_reload(entry.entry_id)
        raise AnotherHan(f"A different Cozify HAN answers at {host}")

    # Rarely changing endpoints, refreshed at most every SLOW_REFRESH_SECONDS
    slow_cache = {"data": {}, "fetched": None}

    async def async_fetch_slow(force_ok_required: bool = False) -> dict:
        """Return config, status and meter_id, read again only every few minutes.

        If a refresh fails and we have earlier values, keep those: only the meter
        readings decide whether the HAN counts as unavailable.
        """
        last = slow_cache["fetched"]
        if last is not None and monotonic() - last < SLOW_REFRESH_SECONDS:
            return slow_cache["data"]
        have_cache = bool(slow_cache["data"])
        try:
            r_conf = await session.get(f"http://{host}/configuration", ssl=False)
            r_conf.raise_for_status()           # an error page must not replace the last good values
            config = await r_conf.json()
            # A reader can be busy just after boot. Retry only the initial connection.
            for attempt in range(4):
                try:
                    r_han = await session.get(f"http://{host}/han", ssl=False, allow_redirects=False)
                    r_han.raise_for_status()
                    if r_han.status != 200:
                        raise UpdateFailed("Unexpected HAN response")
                    status = await r_han.json()
                    break
                except (ClientError, TimeoutError):
                    if have_cache or attempt == 3:
                        raise
                    await asyncio.sleep(2)
            _check_same_han(status)
        except AnotherHan:
            raise
        except Exception as err:
            if have_cache and not force_ok_required:
                _LOGGER.debug("Status/configuration refresh failed, keeping earlier values: %s", err)
                slow_cache["fetched"] = monotonic()
                return slow_cache["data"]
            raise
        meter_id = {}
        try:
            r_meter_id = await session.get(f"http://{host}/meter/id", ssl=False)
            if r_meter_id.status == 200:
                meter_id = await r_meter_id.json()
        except Exception as err:
            _LOGGER.debug("Could not read the meter identity: %s", err)
        slow_cache["data"] = {"config": config, "status": status, "meter_id": meter_id}
        slow_cache["fetched"] = monotonic()
        return slow_cache["data"]

    async def async_extras(_current: dict | None = None, pushed: dict | None = None) -> dict:
        """Everything except the meter readings (used by polling and by the live stream).

        Status or configuration the HAN just pushed replaces the cached copy, so the next message
        does not bring the old values back before the cache is read again from the HAN.
        """
        if pushed and isinstance(pushed.get("status"), dict):
            _check_same_han(pushed["status"])
        if pushed and slow_cache["data"]:
            slow_cache["data"] = {**slow_cache["data"],
                                  **{k: v for k, v in pushed.items() if k in ("status", "config")}}
        out = {}
        try:
            out.update(await async_fetch_slow())
        except AnotherHan:
            raise
        except Exception as err:
            _LOGGER.debug("Status/configuration not available: %s", err)
        out["prices"] = await async_fetch_prices()
        return out

    # 2. Coordinator: the meter readings on every poll, the rest only when due
    # A meter that many things read at once does not always answer in time. One missed reading
    # must not turn every sensor "unavailable": the earlier values are kept for up to a minute.
    # "data" is what the coordinator held when the misses began: a stream message in between
    # replaces it, and the next miss starts a new minute.
    missed = {"since": None, "count": 0, "data": None}

    async def async_update_data():
        combined_data = {}
        try:
            async with asyncio.timeout(10):
                # the meter readings
                r_meter = await session.get(f"http://{host}/meter", ssl=False)
                combined_data["realtime"] = await r_meter.json()
                # configuration, status and the meter identity (cached)
                combined_data.update(await async_fetch_slow())
                # the electricity price (the spot price when spot pricing is on)
                combined_data["prices"] = await async_fetch_prices()
                if missed["count"]:
                    _LOGGER.debug("The meter answers again after %s missed readings", missed["count"])
                missed["since"], missed["count"], missed["data"] = None, 0, None
                return combined_data
        except Exception as err:
            earlier = coordinator.data if coordinator is not None else None
            if missed["since"] is not None and earlier is not missed["data"]:
                missed["since"], missed["count"] = None, 0      # the stream delivered in between
            missed["count"] += 1
            if missed["since"] is None:
                missed["since"], missed["data"] = monotonic(), earlier
            if earlier and monotonic() - missed["since"] < KEEP_ON_MISS_SECONDS:
                _LOGGER.debug("No answer from the meter (%s in a row), keeping the earlier values: %r",
                              missed["count"], err)
                return earlier
            # Not logged here: the coordinator logs the first failure and the recovery, once each
            raise UpdateFailedUnreachable(f"No connection to the device: {err or type(err).__name__}") from err

    coordinator = None

    scan_interval = entry.options.get("update_interval", DEFAULT_INTERVAL)

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name="Cozify HAN sensor",
        update_method=async_update_data,
        update_interval=timedelta(seconds=scan_interval),
    )

    await coordinator.async_config_entry_first_refresh()
    # The first refresh verified this exact response against the entry UUID.
    status = coordinator.data["status"]
    return HanData(coordinator=coordinator, device_info=status, host=host, session=session,
                   extras=async_extras, options=dict(entry.options),
                   device_identifiers={(DOMAIN, uuid_from_info(status))})
