"""Round events drawn at end of round (stochastic)."""

from __future__ import annotations

from .rng import GameRNG

EVENTS = ("calm", "cold_snap", "scavengers")


def draw_event(rng: GameRNG) -> str:
    return rng.choice(list(EVENTS))
