"""A Cozify HUB found over mDNS (_cozify._tcp): identified by its own /hub, then the sign-in with it chosen."""
import asyncio
from ipaddress import ip_address
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from custom_components.cozify.han.const import DOMAIN
from custom_components.cozify.hub.config_flow import HubFlow

from ..common import MockConfigEntry
from .conftest import EMAIL, HUB_ID, HUB_IP, HUB_VERSION, entry_data

OTHER_ID = "00000000-0000-0000-0000-000000000002"
NEW_IP = "192.0.2.80"
HUB_INFO = {"reachable": True, "online": True, "hubId": HUB_ID, "name": "Home hub", "version": HUB_VERSION}

# today's firmware: the static file (key only) or the file written with the hub id
OLD_STYLE = [{"Cozify Hub": None}, {"Cozify Hub": HUB_ID}]
# the HAN's style, expected from later firmware
NEW_STYLE = {"vendor": "Cozify", "model": "HUB", "uuid": HUB_ID, "version": HUB_VERSION, "serial": "SN-0000"}


def _zeroconf(properties, host=HUB_IP, port=8893, extra=()):
    addresses = [ip_address(a) for a in (*extra, host)]
    return ZeroconfServiceInfo(
        ip_address=addresses[0], ip_addresses=addresses, port=port, hostname="cozify-hub.local.",
        type="_cozify._tcp.local.", name="cozify-hub._cozify._tcp.local.", properties=properties)


async def _discover(hass, properties, **kw):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_zeroconf(properties, **kw))


@pytest.fixture
def found(cloud):
    cloud["get_hub_info_local"].return_value = dict(HUB_INFO)
    return cloud


@pytest.mark.parametrize("properties", [*OLD_STYLE, NEW_STYLE, {}], ids=["key", "key=id", "vendor-model", "none"])
async def test_hub_is_discovered(hass, found, properties):
    result = await _discover(hass, properties)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "hub_discovery"
    assert result["description_placeholders"] == {"hub_name": "Home hub", "host": HUB_IP}
    flow = hass.config_entries.flow.async_get(result["flow_id"])
    assert flow["context"]["unique_id"] == HUB_ID
    assert flow["context"]["title_placeholders"] == {"name": "Cozify HUB (Home hub)"}
    found["get_hub_info_local"].assert_awaited_with(HUB_IP)


async def test_the_hub_answering_decides_not_the_txt_value(hass, found):
    found["get_hub_info_local"].return_value = {**HUB_INFO, "hubId": OTHER_ID}
    result = await _discover(hass, {"Cozify Hub": HUB_ID})
    assert hass.config_entries.flow.async_get(result["flow_id"])["context"]["unique_id"] == OTHER_ID


@pytest.mark.parametrize("answer", [{"reachable": False, "online": False}, {"reachable": True, "online": False}])
@pytest.mark.parametrize("properties", [OLD_STYLE[0], NEW_STYLE, {}])
async def test_nothing_answering_as_a_hub_aborts(hass, found, answer, properties):
    found["get_hub_info_local"].return_value = answer
    result = await _discover(hass, properties)
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "not_a_hub"


async def test_an_ipv6_only_announcement_aborts(hass, found):
    result = await _discover(hass, OLD_STYLE[0], host="2001:db8::1")
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "not_a_hub"
    found["get_hub_info_local"].assert_not_awaited()


async def test_the_ipv4_address_is_used(hass, found):
    result = await _discover(hass, OLD_STYLE[0], extra=("2001:db8::1", "169.254.1.1"))
    assert result["step_id"] == "hub_discovery"
    found["get_hub_info_local"].assert_awaited_with(HUB_IP)


async def test_a_known_hub_follows_its_new_address(hass, found):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HUB_ID, data=entry_data(hub_host="192.0.2.1"))
    entry.add_to_hass(hass)
    found["get_hub_info_local"].return_value = dict(HUB_INFO)
    result = await _discover(hass, OLD_STYLE[1], host=NEW_IP)
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data["hub_host"] == NEW_IP
    found["request_otp"].assert_not_awaited()


async def test_an_ignored_hub_stays_ignored(hass, found):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=HUB_ID, source=config_entries.SOURCE_IGNORE, data={})
    entry.add_to_hass(hass)
    result = await _discover(hass, OLD_STYLE[0])
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.source == config_entries.SOURCE_IGNORE and "kind" not in entry.data


async def test_the_discovered_hub_can_be_ignored(hass, found):
    result = await _discover(hass, OLD_STYLE[0])
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_IGNORE}, data={"unique_id": HUB_ID, "title": "Home hub"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []
    result = await _discover(hass, OLD_STYLE[0])
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


async def test_full_discovered_flow_creates_the_entry(hass, found, hub_api):
    result = await _discover(hass, OLD_STYLE[0])
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    assert result["step_id"] == "otp"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "123456"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home hub" and result["result"].unique_id == HUB_ID
    assert result["data"] == entry_data(hub_name="Home hub", hub_version=HUB_VERSION)
    found["get_lan_addresses"].assert_not_awaited()  # no list, no address step: the hub and address are known
    assert found["get_hub_info_local"].await_count == 2  # identified, then checked again before the entry
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(result["result"].entry_id)
    await hass.async_block_till_done()


async def test_discovered_hub_not_on_the_account_aborts(hass, found):
    found["get_hub_keys"].return_value = {OTHER_ID: "key"}
    found["get_all_hub_keys"].return_value = {OTHER_ID: "key"}
    result = await _discover(hass, OLD_STYLE[0])
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "123456"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "hub_not_on_account"
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_discovered_hub_moved_meanwhile_asks_its_address(hass, found, hub_api):
    result = await _discover(hass, OLD_STYLE[0])
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    found["get_hub_info_local"].return_value = {"reachable": False, "online": False}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"otp": "123456"})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "hub_ip"
    assert result["description_placeholders"] == {"hub_name": "Home hub"}
    found["get_hub_info_local"].return_value = dict(HUB_INFO)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"hub_ip": NEW_IP})
    assert result["type"] is FlowResultType.CREATE_ENTRY and result["data"]["hub_host"] == NEW_IP
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(result["result"].entry_id)
    await hass.async_block_till_done()


async def test_the_hub_version_picks_the_cloud(hass, found):
    """The discovered hub's version is known before the first cloud call, as in a reauth."""
    with patch("custom_components.cozify.hub.config_flow.CozifyHubAuth", wraps=None) as auth:
        auth.return_value.get_hub_info_local = AsyncMock(return_value=dict(HUB_INFO, version="1.13.0"))
        auth.return_value.request_otp = AsyncMock()
        result = await _discover(hass, NEW_STYLE)
        await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL})
    assert auth.call_args_list[-1].kwargs["hub_version"] == "1.13.0"


async def test_a_han_announcement_goes_to_the_han(hass, found):
    """The HAN's announcement matches two of the manifest's entries: the HAN's steps, and one flow only."""
    with patch("custom_components.cozify.han.config_flow.async_fetch_han_info",
               AsyncMock(return_value={"uuid": "han-uuid", "hostname": "Cozify-HAN-A01-0000"})):
        data = ZeroconfServiceInfo(
            ip_address=ip_address(HUB_IP), ip_addresses=[ip_address(HUB_IP)], port=80,
            hostname="Cozify-HAN-A01-0000.local.", type="_cozify._tcp.local.",
            name="Cozify-HAN-A01-0000._cozify._tcp.local.", properties={"vendor": "Cozify", "model": "HAN"})
        results = await asyncio.gather(*(hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=data) for _ in range(2)))
    forms = [r for r in results if r["type"] is FlowResultType.FORM]
    assert [r["step_id"] for r in forms] == ["discovery_confirm"]
    assert len(hass.config_entries.flow.async_progress_by_handler(DOMAIN)) == 1
    found["get_hub_info_local"].assert_not_awaited()


def test_hub_flow_has_no_zeroconf_step_of_its_own():
    """Dispatching is the integration's flow's: HubFlow only offers the hub's part."""
    assert not hasattr(HubFlow, "async_step_zeroconf")
