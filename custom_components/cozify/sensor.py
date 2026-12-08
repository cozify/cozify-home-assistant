"""The sensor platform: each kind of entry adds its own (see kinds.py)."""
from __future__ import annotations

from .han import sensor as han
from .hub import sensor as hub
from .energy import sensor as energy
from .kinds import platform

PARALLEL_UPDATES = 0  # read from a coordinator or the learning: no limit needed

async_setup_entry = platform(han=han, hub=hub, energy=energy)
