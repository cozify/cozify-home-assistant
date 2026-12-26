"""Fixtures for the Cozify HAN entry tests: a HAN on the network, mocked."""
import pytest

HOST = "192.0.2.10"

UUID = "00000000-0000-0000-0000-0000000000a1"
HAN_INFO = {"uuid": UUID, "name": "Cozify HAN", "version": "1.0.1.17", "serial": "SN-TEST", "mac": "aa:bb:cc:dd:ee:ff"}
METER = {"ic": 1000.5, "ec": 0.0, "p": [600, 200, 200, 200], "pi": [600, 200, 200, 200],
         "pe": [0, 0, 0, 0], "u": [230, 231, 232], "i": [1.0, 1.1, 1.2], "r": [0, 0, 0, 0], "ts": 1735682400}
CONFIG = {"p": 10.0, "t": "Europe/Helsinki", "v": "1.0.1.17", "s": True, "m": {"f": 25}}
PRICES = {
    "type": "HAN_PRICES_MESSAGE",
    "price": 8.123456,
    "currency": "EUR",
    "prices": [[1735682400000, 8.123456], [1735683300000, 9.234567]],
}


@pytest.fixture
def mock_han(aioclient_mock):
    """Return a function that mocks all HAN endpoints.

    Call it with a /prices JSON body, or with a status code (e.g. 404) to
    simulate firmware without the /prices endpoint.
    """

    def _mock(prices=PRICES, prices_status=200, sse=404):
        """sse: status for GET /sse (404 = firmware without the stream), or None to mock it yourself."""
        aioclient_mock.clear_requests()
        aioclient_mock.get(f"http://{HOST}/han", json=HAN_INFO)
        aioclient_mock.get(f"http://{HOST}/meter", json=METER)
        aioclient_mock.get(f"http://{HOST}/configuration", json=CONFIG)
        aioclient_mock.get(f"http://{HOST}/meter/id", json={})
        aioclient_mock.get(f"http://{HOST}/prices", json=prices, status=prices_status)
        if sse is not None:
            aioclient_mock.get(f"http://{HOST}/sse", status=sse)
        return aioclient_mock

    return _mock


async def setup_han(hass, options, tmp_path=None):
    """A Cozify HAN entry, set up against the mocked HAN (call mock_han first)."""
    from homeassistant.const import CONF_HOST

    from custom_components.cozify.const import DOMAIN, KIND, KIND_HAN

    from ..common import MockConfigEntry

    if tmp_path is not None:
        hass.config.config_dir = str(tmp_path)
    entry = MockConfigEntry(domain=DOMAIN, data={KIND: KIND_HAN, CONF_HOST: HOST}, options=options, entry_id="han_entry", unique_id=UUID)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def han_form(hass):
    """The integration's menu, then the Cozify HAN form (the address)."""
    from homeassistant.config_entries import SOURCE_USER

    from custom_components.cozify.const import DOMAIN

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "han"})
    assert result["step_id"] == "han"
    return result
