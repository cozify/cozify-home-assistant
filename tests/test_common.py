"""Entity naming across Home Assistant versions."""

import pytest
from homeassistant.helpers import typing as ha_typing

from custom_components.cozify import common


@pytest.mark.parametrize("name", [
    None, object(), ha_typing.Undefined if hasattr(ha_typing, "Undefined") else ha_typing.UNDEFINED,
])
def test_undefined_english_name_uses_the_platform_default(name):
    class Base:
        suggested_object_id = "fallback"

        def _name_internal(self, *args):
            return name

    class Named(common.EntityNamesMixin, Base):
        has_entity_name = True

        def _english(self):
            return None, {}

    assert Named().suggested_object_id == "fallback"
