"""Scenario content packs: one TOML file per theme in this directory.

Switch themes by pointing the server at a different file (``divine server --scenario``);
the mechanics stay the same.
"""

from __future__ import annotations

from pathlib import Path

from ..engine.scenario import Scenario
from .loader import ScenarioError, load_scenario, parse_scenario

SCENARIO_DIR = Path(__file__).parent
SCENARIOS: dict[str, Scenario] = {
    s.id: s for s in (load_scenario(p) for p in sorted(SCENARIO_DIR.glob("*.toml")))
}
DEFAULT = SCENARIOS["exile"]
PLACEHOLDER = SCENARIOS["placeholder"]


def resolve(name_or_path: str) -> Scenario:
    """A bundled scenario by id, or any scenario file by path."""
    if name_or_path in SCENARIOS:
        return SCENARIOS[name_or_path]
    path = Path(name_or_path)
    if not path.is_file():
        raise ScenarioError(f"no scenario {name_or_path!r}; bundled: {sorted(SCENARIOS)}")
    return load_scenario(path)


__all__ = [
    "DEFAULT",
    "PLACEHOLDER",
    "SCENARIOS",
    "ScenarioError",
    "load_scenario",
    "parse_scenario",
    "resolve",
]
