"""The problem report's common parts: what it may contain, how it is masked, and the file view.

Every kind of entry that offers "Report a problem" (han/report.py, energy/report.py) builds its own report in
the shared format (docs/PROBLEM_REPORT_STANDARD.md); the warnings kept since start and the signed file link
are one for the whole integration.
"""
from __future__ import annotations

from collections import deque
from datetime import timedelta
import logging
import re

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN

# One switch turns the whole feature off for a build that must not offer it.
PROBLEM_REPORT = True

SCHEMA = 1
SUPPORT = "support@cozify.fi"
SUBJECT_WORD = "HomeAssistant"          # in every subject: how support finds these reports
BEGIN = "-----BEGIN COZIFY HOMEASSISTANT REPORT-----"
END = "-----END COZIFY HOMEASSISTANT REPORT-----"
MAILTO_MAX = 6000                        # longer links are cut by some mail apps
LINK_VALID = timedelta(minutes=30)
WHENS = {"hour": 3600, "today": None, "day": 86400, "week": 7 * 86400}
WHEN_EN = {"hour": "within the last hour", "today": "today", "day": "within the last 24 hours",
           "week": "within the last week"}
EVENTS_FILE = 2000                       # events in the file ...
EVENTS_MAIL = ((40, True), (25, True), (15, True), (8, True), (8, False), (0, False))   # (latest events, the other lists)            # ... and in the mail: as many as fit
LOG_LINES = 40

# Sensors and options that say who or where the user is are never read.
_PRIVATE = ("mac", "serial", "uuid", "ip_address", "ssid", "wifi", "host", "name", "token", "email", "area", "entit")
_SCRUB_TEXT = (                           # in free text only: a firmware version looks like an address
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<ip>"),
)
_SCRUB = (
    (re.compile(r"\b[0-9A-Fa-f]{8}-(?:[0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}\b"), "<uuid>"),
    (re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b"), "<mac>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<mail>"),
    (re.compile(r"\b(?:SN-)?[A-Z]\d{2}-\d{4}\b"), "<serial>"),
    (re.compile(r"\b(?:sensor|switch|binary_sensor|climate|select|text|button|update|light|fan|water_heater)"
                r"\.[a-z0-9_]+\b"), "<entity>"),
    (re.compile(r"\b[0-9A-HJKMNP-TV-Z]{26}\b"), "<id>"),
    (re.compile(r"\b[0-9a-f]{32}\b"), "<id>"),
)


def scrub(text: str, free: bool = False) -> str:
    for pattern, word in (*(_SCRUB_TEXT if free else ()), *_SCRUB):
        text = pattern.sub(word, text)
    return text


class _Log(logging.Handler):
    """The integration's own warnings and errors since start."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.lines: deque = deque(maxlen=LOG_LINES)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            when = dt_util.utc_from_timestamp(record.created).strftime("%m-%d %H:%M:%S")
            self.lines.append(f"{when} {record.levelname} {record.name.rsplit('.', 1)[-1]}: {record.getMessage()[:300]}")
        except Exception:  # noqa: BLE001 - a log line must never break anything
            pass


def async_setup_report(hass: HomeAssistant) -> None:
    """Once per Home Assistant: keep the warnings, and serve the report file."""
    data = hass.data.setdefault(DOMAIN, {})
    if not PROBLEM_REPORT or "report_log" in data:
        return
    data["report_log"] = handler = _Log()
    logging.getLogger(__package__).addHandler(handler)
    data["reports"] = {}
    _serve(hass)


def _serve(hass: HomeAssistant) -> bool:
    """Register the file view once the web server is there (it may start after this integration)."""
    data = hass.data.setdefault(DOMAIN, {})
    if not data.get("report_view") and getattr(hass, "http", None) is not None:
        hass.http.register_view(ReportView())
        data["report_view"] = True
    return bool(data.get("report_view"))


class ReportView(HomeAssistantView):
    """The report as a file, behind a signed link that works for half an hour."""

    url = f"/api/{DOMAIN}/report/{{token}}"
    name = f"api:{DOMAIN}:report"
    requires_auth = True

    async def get(self, request: web.Request, token: str) -> web.Response:
        got = request.app["hass"].data.get(DOMAIN, {}).get("reports", {}).get(token)
        if got is None:
            return web.Response(status=404, text="This report is no longer kept. Make a new one.")
        filename, text = got
        return web.Response(text=text, content_type="text/plain", charset="utf-8",
                            headers={"Content-Disposition": f'attachment; filename="{filename}"'})
