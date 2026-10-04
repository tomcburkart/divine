"""Agents depend only on the engine, never on UI or networking."""

from __future__ import annotations

import random
from typing import Protocol

from ..engine import Action, Observation


class PlayerAgent(Protocol):
    def act(self, observation: Observation, legal_actions: list[Action]) -> Action: ...


class RandomAgent:
    def __init__(self, seed: int = 0) -> None:
        self._random = random.Random(seed)

    def act(self, observation: Observation, legal_actions: list[Action]) -> Action:
        return self._random.choice(legal_actions)
