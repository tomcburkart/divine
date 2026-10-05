"""Scenario content packs. Each is pure data built from ``divine.engine.scenario`` types."""

from __future__ import annotations

from ..engine.scenario import Scenario
from .placeholder import PLACEHOLDER

SCENARIOS: dict[str, Scenario] = {s.id: s for s in (PLACEHOLDER,)}
DEFAULT = PLACEHOLDER

__all__ = ["DEFAULT", "PLACEHOLDER", "SCENARIOS"]
