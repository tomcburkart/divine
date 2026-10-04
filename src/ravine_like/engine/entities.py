"""Entities that live inside the game state."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    supplies: int = 3
    health: int = 3
    acted: bool = False

    @property
    def alive(self) -> bool:
        return self.health > 0
