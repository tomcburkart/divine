"""Explicit player actions. Cards are referred to by their ``uid``."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    """Base class of all player actions."""

    @property
    def kind(self) -> str:
        return type(self).__name__


# Day


@dataclass(frozen=True)
class Sacrifice(Action):
    """Lock in how much faith to spend on gathering (1 card per faith). Irreversible."""

    amount: int


# Evening


@dataclass(frozen=True)
class GiveCard(Action):
    card: int
    target: str


@dataclass(frozen=True)
class Consume(Action):
    """Eat a consumable from your own hand to restore faith."""

    card: int


@dataclass(frozen=True)
class TakeLoot(Action):
    card: int


@dataclass(frozen=True)
class Pledge(Action):
    """Put a card toward the open project; completing it consumes all pledges."""

    card: int


@dataclass(frozen=True)
class Unpledge(Action):
    card: int


@dataclass(frozen=True)
class Apotheosis(Action):
    """Spend relics from your hand to restore a mortal god."""

    target: str


# Leader only


@dataclass(frozen=True)
class StartProject(Action):
    project: str


@dataclass(frozen=True)
class AbandonProject(Action):
    """Cancel the open project and return every pledge to its owner."""


@dataclass(frozen=True)
class EndEvening(Action):
    """Abandon any open project, discard unclaimed loot, and let night fall."""


@dataclass(frozen=True)
class SetLeader(Action):
    target: str


ACTION_TYPES: dict[str, type[Action]] = {
    c.__name__: c
    for c in (
        Sacrifice,
        GiveCard,
        Consume,
        TakeLoot,
        Pledge,
        Unpledge,
        Apotheosis,
        StartProject,
        AbandonProject,
        EndEvening,
        SetLeader,
    )
}
