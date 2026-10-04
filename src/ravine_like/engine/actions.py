"""Explicit player actions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    """Base class of all player actions."""

    @property
    def kind(self) -> str:
        return type(self).__name__


@dataclass(frozen=True)
class Gather(Action):
    """Search the surroundings for supplies (stochastic)."""


@dataclass(frozen=True)
class Fortify(Action):
    """Spend 2 supplies to advance the shared beacon."""


@dataclass(frozen=True)
class Share(Action):
    """Give one supply to another player."""

    target: str


@dataclass(frozen=True)
class Rest(Action):
    """Recover one health (up to 3)."""


ACTION_TYPES: dict[str, type[Action]] = {c.__name__: c for c in (Gather, Fortify, Share, Rest)}
