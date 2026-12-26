"""Only a complete reader UUID identifies a HAN."""
from __future__ import annotations

from ipaddress import ip_address
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class AnotherHan(Exception):
    """The reader at the address did not confirm the configured UUID."""


def reader_uuid(value: object) -> str | None:
    """Normalize TXT and HTTP values alike. Reject malformed and nil identifiers."""
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if not _UUID.fullmatch(value) or value == "00000000-0000-0000-0000-000000000000":
        return None
    return value


def uuid_from_info(info: dict[str, Any] | None) -> str | None:
    return reader_uuid(info.get("uuid")) if isinstance(info, dict) else None


def is_another_han(entry: ConfigEntry, info: dict[str, Any] | None) -> bool:
    expected = reader_uuid(entry.unique_id)
    return expected is None or expected != uuid_from_info(info)


def is_reader_address(host: str) -> bool:
    """Allow an IP literal with an optional port, including bracketed IPv6."""
    match = re.fullmatch(r"(?:\[([0-9a-fA-F:]+)\]|([0-9.]+))(?::([0-9]{1,5}))?", host)
    if not match:
        return False
    try:
        address = ip_address(match[1] or match[2])
    except ValueError:
        return False
    return address.version == (6 if match[1] else 4) and (not match[3] or 0 < int(match[3]) <= 65535)
