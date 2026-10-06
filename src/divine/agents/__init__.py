"""Agents depend only on the engine, never on UI or networking."""

from __future__ import annotations

import random
from typing import Protocol

from ..engine import Action, EndGame, Observation, SetLeader
from .scripted import STRATEGIES, ScriptedAgent, Strategy, parse_strategy

__all__ = [
    "STRATEGIES",
    "PlayerAgent",
    "RandomAgent",
    "ScriptedAgent",
    "Strategy",
    "parse_strategy",
]


class PlayerAgent(Protocol):
    def act(self, observation: Observation, legal_actions: list[Action]) -> Action | None:
        """Pick an action, or None to pass until something changes."""
        ...


class RandomAgent:
    """Picks any legal action, except ending the game or handing over leadership."""

    def __init__(self, seed: int = 0) -> None:
        self._random = random.Random(seed)

    def act(self, observation: Observation, legal_actions: list[Action]) -> Action | None:
        playable = [a for a in legal_actions if not isinstance(a, EndGame | SetLeader)]
        return self._random.choice(playable) if playable else None
