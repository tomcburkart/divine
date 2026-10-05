"""Scenario definitions: the swappable content (cards, events, projects, perks, tuning).

The engine only reads mechanical fields from these; names and texts are flavour for the UI.
Effects are plain typed fields rather than code, so a scenario is pure data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property


class CardKind(StrEnum):
    RESOURCE = "resource"
    RELIC = "relic"
    CONSUMABLE = "consumable"


@dataclass(frozen=True)
class CardDef:
    id: str
    name: str
    kind: CardKind
    copies: int  # how many of this card are in the resource deck
    private: bool = False  # content visible only to the holder
    provides: str | None = None  # resource tag that project requirements match
    faith: int = 0  # faith restored when consumed (consumables only)
    text: str = ""


@dataclass(frozen=True)
class EventDef:
    """A night event. Effects apply to every non-mortal god unless ``prevented_by`` is built."""

    id: str
    name: str
    copies: int
    text: str = ""
    faith: int = 0  # faith change per god
    draw: int = 0  # cards each god draws
    lose_cards: int = 0  # random cards each god discards
    prevented_by: str | None = None  # project id that cancels the whole event


@dataclass(frozen=True)
class Requirement:
    tag: str
    count: int


@dataclass(frozen=True)
class ProjectDef:
    id: str
    name: str
    requires: tuple[Requirement, ...]
    text: str = ""
    nightly_faith: int = 0  # faith every non-mortal god regains at each night once built


@dataclass(frozen=True)
class PerkDef:
    id: str
    name: str
    text: str = ""
    extra_draw: int = 0  # extra cards when gathering with at least 1 faith
    event_shield: int = 0  # reduces faith lost to night events
    consume_bonus: int = 0  # extra faith when consuming


@dataclass(frozen=True)
class Settings:
    days: int = 8
    start_faith: int = 3
    max_faith: int = 6
    relics_per_apotheosis: int = 3
    restored_faith: int = 3


@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    cards: tuple[CardDef, ...]
    events: tuple[EventDef, ...]
    projects: tuple[ProjectDef, ...]
    perks: tuple[PerkDef, ...]
    settings: Settings = field(default_factory=Settings)

    @cached_property
    def _cards(self) -> dict[str, CardDef]:
        return {c.id: c for c in self.cards}

    @cached_property
    def _events(self) -> dict[str, EventDef]:
        return {e.id: e for e in self.events}

    @cached_property
    def _projects(self) -> dict[str, ProjectDef]:
        return {p.id: p for p in self.projects}

    @cached_property
    def _perks(self) -> dict[str, PerkDef]:
        return {p.id: p for p in self.perks}

    def card(self, card_id: str) -> CardDef:
        return self._cards[card_id]

    def event(self, event_id: str) -> EventDef:
        return self._events[event_id]

    def project(self, project_id: str) -> ProjectDef:
        return self._projects[project_id]

    def perk(self, perk_id: str | None) -> PerkDef | None:
        return None if perk_id is None else self._perks[perk_id]
