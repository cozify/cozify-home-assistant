"""Require matching HAN UUIDs at discovery, setup and while running."""
import json
from datetime import timedelta
from ipaddress import ip_address
from pathlib import Path
from unittest.mock import patch

import aiohttp
import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.util import dt as dt_util

from custom_components.cozify.han import coordinator as coordinator_mod
from custom_components.cozify.han import identity
from custom_components.cozify.han.const import DOMAIN
from custom_components.cozify.han.report import scrub
from custom_components.cozify.const import KIND, KIND_HAN

from ..common import MockConfigEntry, async_fire_time_changed
from .conftest import han_form, CONFIG, HAN_INFO, HOST, METER, PRICES

UUID = HAN_INFO["uuid"]
MAC = HAN_INFO["mac"]
SERIAL = HAN_INFO["serial"]
OLD_HOST = "192.0.2.20"
MAC_CONNECTION = (dr.CONNECTION_NETWORK_MAC, MAC)
MANIFEST = Path(__file__).resolve().parents[2] / "custom_components" / DOMAIN / "manifest.json"


def _mock(aioclient_mock, han=HAN_INFO, han_status=200, host=HOST):
    aioclient_mock.clear_requests()
    if han_status is None:
        aioclient_mock.get(f"http://{host}/han", exc=aiohttp.ClientError("no route"))
    else:
        aioclient_mock.get(f"http://{host}/han", json=han, status=han_status)
    aioclient_mock.get(f"http://{host}/meter", json=METER)
    aioclient_mock.get(f"http://{host}/configuration", json=CONFIG)
    aioclient_mock.get(f"http://{host}/meter/id", json={})
    aioclient_mock.get(f"http://{host}/prices", json=PRICES)
    aioclient_mock.get(f"http://{host}/sse", status=404)


def _cozify_zeroconf(host=HOST, txt_uuid=UUID.upper()):
    """What the firmware announces on _cozify._tcp (Discovery.cpp). Home Assistant lowercases the values."""
    name = "Cozify-HAN-A01-0000"
    return ZeroconfServiceInfo(
        ip_address=ip_address(host), ip_addresses=[ip_address(host)], port=80,
        hostname=f"{name}.local.", type="_cozify._tcp.local.", name=f"{name}._cozify._tcp.local.",
        properties={"vendor": "cozify", "model": "han", "uuid": txt_uuid, "serial": "sn-a01-0000"})


def _old_entry(hass, entry_id="old", unique_id=SERIAL, host=HOST, title="Cozify HAN"):
    """An entry and its device as Cozify HAN 1.1.x left them (imported here as they were): unique id =
    serial, device identified by the MAC."""
    entry = MockConfigEntry(domain=DOMAIN, data={KIND: KIND_HAN, CONF_HOST: host}, entry_id=entry_id, unique_id=unique_id,
                            title=title, options={"prefer_sse": False})
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, MAC)}, name="Cozify HAN",
        manufacturer="Cozify", model="HAN Reader")
    return entry, device


async def _setup(hass, entry):
    result = await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return result


def _devices(hass, entry):
    return dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)


# --- discovery and new entries ------------------------------------------------------------------

def test_the_manifest_discovers_the_han_by_vendor_and_model():
    zeroconf = json.loads(MANIFEST.read_text())["zeroconf"]
    assert {"type": "_cozify._tcp.local.", "properties": {"vendor": "cozify*", "model": "han*"}} in zeroconf


async def test_zeroconf_requires_the_same_uuid_in_both_sources(hass, aioclient_mock):
    _mock(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_cozify_zeroconf())
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "discovery_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.unique_id == UUID
    await hass.async_block_till_done()
    devices = _devices(hass, entry)
    assert len(devices) == 1
    assert devices[0].identifiers == {(DOMAIN, UUID)} and MAC_CONNECTION not in devices[0].connections


async def test_zeroconf_for_a_known_uuid_follows_the_new_address(hass, aioclient_mock):
    _mock(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data={KIND: KIND_HAN, CONF_HOST: OLD_HOST}, unique_id=UUID)
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_cozify_zeroconf())
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == HOST and entry.unique_id == UUID


async def test_a_han_that_does_not_tell_its_identity_is_not_added(hass, aioclient_mock):
    _mock(aioclient_mock, han={"name": "Cozify HAN"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_cozify_zeroconf())
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "no_identity"


def test_the_identity_helpers():
    assert identity.uuid_from_info({"uuid": " 00000000-0000-0000-0000-0000000000A1 "}) == UUID
    assert identity.uuid_from_info({"uuid": ""}) is None and identity.uuid_from_info(None) is None
    assert identity.uuid_from_info({"mac": "AA:BB:CC:DD:EE:FF"}) is None
    assert identity.uuid_from_info({}) is None


def test_the_problem_report_hides_the_uuid():
    assert UUID not in scrub(f"device {UUID} answered")


async def test_a_different_han_at_a_bound_entrys_address_is_not_taken_over(hass, aioclient_mock):
    """The entry is on its HAN's uuid; after a restart another HAN answers at the address (a reused IP)."""
    _mock(aioclient_mock)
    entry, device = _old_entry(hass, unique_id=UUID)
    dr.async_get(hass).async_update_device(device.id, new_identifiers={(DOMAIN, UUID)})
    other = {**HAN_INFO, "uuid": "00000000-0000-0000-0000-0000000000b2", "serial": "SN-OTHER",
             "mac": "aa:bb:cc:dd:ee:00"}
    _mock(aioclient_mock, han=other)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.unique_id == UUID
    assert dr.async_get(hass).async_get(device.id).identifiers == {(DOMAIN, UUID)}
    assert not er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_adding_by_address_a_device_without_identity_is_refused(hass, aioclient_mock):
    _mock(aioclient_mock, han={"name": "Cozify HAN"})
    result = await han_form(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.FORM and result["errors"] == {"base": "no_identity"}


OTHER_HAN = {**HAN_INFO, "uuid": "00000000-0000-0000-0000-0000000000b2", "serial": "SN-OTHER",
             "mac": "aa:bb:cc:dd:ee:00"}


async def test_another_han_at_the_address_while_running_stops_the_readings(hass, aioclient_mock, caplog):
    """The IP is given to another HAN while Home Assistant runs: the entry reloads and waits for its own."""
    _mock(aioclient_mock)
    entry, device = _old_entry(hass, unique_id=UUID)
    dr.async_get(hass).async_update_device(device.id, new_identifiers={(DOMAIN, UUID)})
    assert await _setup(hass, entry)
    assert entry.unique_id == UUID
    _mock(aioclient_mock, han=OTHER_HAN)
    with patch.object(coordinator_mod, "monotonic", return_value=10**9):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=10))
        await hass.async_block_till_done()
    assert "A different Cozify HAN answers" in caplog.text
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert dr.async_get(hass).async_get(device.id).identifiers == {(DOMAIN, UUID)}
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("txt,reported,reason", [
    (None, UUID, "no_identity"), ("", UUID, "no_identity"), (UUID, None, "no_identity"),
    ("broken", "broken", "no_identity"), (UUID, OTHER_HAN["uuid"], "another_han"),
    (OTHER_HAN["uuid"], UUID, "another_han"),
])
async def test_invalid_discovery_never_moves_an_entry(hass, aioclient_mock, txt, reported, reason):
    _mock(aioclient_mock, han={**HAN_INFO, "uuid": reported, "hostname": "ignored"})
    entry = MockConfigEntry(domain=DOMAIN, data={KIND: KIND_HAN, CONF_HOST: OLD_HOST}, unique_id=UUID)
    entry.add_to_hass(hass)
    discovery = _cozify_zeroconf(txt_uuid=txt)
    if txt is None:
        discovery.properties.pop("uuid")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=discovery)
    assert result["type"] is FlowResultType.ABORT and result["reason"] == reason
    assert entry.data[CONF_HOST] == OLD_HOST
    assert hass.config_entries.async_entries(DOMAIN) == [entry]


@pytest.mark.parametrize("saved", [None, SERIAL, MAC, "cozify-han", OTHER_HAN["uuid"]])
def test_no_fallback_to_old_identifiers(saved):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=saved)
    assert identity.is_another_han(entry, HAN_INFO)


async def test_manual_setup_refuses_serial_and_mac_without_uuid(hass, aioclient_mock):
    _mock(aioclient_mock, han={**HAN_INFO, "uuid": None})
    form = await han_form(hass)
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {CONF_HOST: HOST})
    assert result["errors"] == {"base": "no_identity"}


@pytest.mark.parametrize("host", ["meter.local", "example.com", "192.0.2.1:0", "192.0.2.1:65536",
                                  "192.0.2.1/path", "user@192.0.2.1", "300.0.0.1"])
def test_addresses_cannot_use_names_or_change_the_request(host):
    assert not identity.is_reader_address(host)


@pytest.mark.parametrize("host", ["192.0.2.1", "192.0.2.1:8080", "[2001:db8::1]:8080"])
def test_literal_addresses(host):
    assert identity.is_reader_address(host)


async def test_discovery_uses_the_advertised_port_and_ip_only(hass, aioclient_mock):
    discovery = _cozify_zeroconf()
    discovery.port = 8080
    aioclient_mock.get(f"http://{HOST}:8080/han", json={**HAN_INFO, "hostname": "ignored"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=discovery)
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"] == {"host": f"{HOST}:8080", "name": f"Cozify HAN {SERIAL}"}
