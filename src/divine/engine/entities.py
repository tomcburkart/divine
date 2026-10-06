"""Entities that live inside the game state."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Card:
    """One physical card. ``uid`` is unique per game; ``def_id`` points into the scenario."""

    uid: int
    def_id: str


@dataclass(frozen=True)
class Pledge:
    player_id: str
    card: Card


@dataclass(frozen=True)
class Project:
    """The project currently being built this evening."""

    def_id: str
    pledges: tuple[Pledge, ...] = ()


@dataclass(frozen=True)
class Gathering:
    """One god's result from today's gathering, revealed to everyone at once."""

    player_id: str
    sacrificed: int
    found: tuple[Card, ...] = ()
    fell: bool = False  # sacrificed their last faith and turned mortal before gathering


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    faith: int
    perk: str | None = None
    hand: tuple[Card, ...] = ()
    plan: int | None = None  # faith locked in for today's gathering; hidden from others
    character: int | None = None  # the character card (slot) this god flipped
    perk_used: int = 0  # times the perk has worked (matters for perks with limited uses)

    @property
    def mortal(self) -> bool:
        return self.faith <= 0
