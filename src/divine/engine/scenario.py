"""Scenario definitions: the swappable content (cards, events, projects, perks, tuning).

The engine only reads mechanical fields from these; names, flavour and icons are for the UI.
Effects are plain typed fields rather than code, so a scenario is pure data (see
``divine.scenarios`` for the TOML files they are loaded from).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property

ANY_CATEGORY = "any"  # a project protecting "any" category guards against every event


class CardKind(StrEnum):
    RESOURCE = "resource"
    RELIC = "relic"
    CONSUMABLE = "consumable"


class Target(StrEnum):
    """Who a night event affects (always among non-mortal gods)."""

    ALL = "all"
    RANDOM = "random"  # one god, chosen at random
    WEAKEST = "weakest"  # the god with the least faith (earliest seat on ties)


@dataclass(frozen=True)
class CardDef:
    id: str
    name: str
    kind: CardKind
    copies: int  # how many of this card are in the resource deck
    private: bool = False  # content visible only to the holder
    provides: str | None = None  # resource tag that project requirements match
    faith: int = 0  # faith restored when consumed (consumables only)
    flavor: str = ""
    icon: str = ""
    image: str = ""  # path inside the scenario's asset folder


@dataclass(frozen=True)
class CategoryDef:
    id: str
    name: str
    icon: str = ""


@dataclass(frozen=True)
class EventDef:
    """A night event. Built projects protecting its category cancel only its harmful part."""

    id: str
    name: str
    category: str
    copies: int = 1
    target: Target = Target.ALL
    faith: int = 0  # faith change per affected god
    draw: int = 0  # cards each affected god draws
    lose_cards: int = 0  # random cards each affected god discards
    flavor: str = ""
    story: str = ""
    image: str = ""  # path inside the scenario's asset folder

    @property
    def harmful(self) -> bool:
        return self.faith < 0 or self.lose_cards > 0


@dataclass(frozen=True)
class Requirement:
    tag: str
    count: int


@dataclass(frozen=True)
class ProjectDef:
    id: str
    name: str
    requires: tuple[Requirement, ...]
    protects: tuple[str, ...] = ()  # event categories (or ANY_CATEGORY) it guards against
    single_use: bool = False  # used up the first time it protects or boosts a gathering
    gather_bonus: int = 0  # extra cards for every god who gathers with at least 1 faith
    nightly_faith: int = 0  # faith every non-mortal god regains at each night once built
    flavor: str = ""
    icon: str = ""


@dataclass(frozen=True)
class PerkDef:
    id: str
    name: str
    nickname: str = ""
    flavor: str = ""
    extra_draw: int = 0  # extra cards when gathering...
    extra_draw_min: int = 1  # ...with at least this much faith sacrificed...
    extra_draw_max: int | None = None  # ...and at most this much
    event_shield: int = 0  # reduces faith lost to night events
    consume_bonus: int = 0  # extra faith when consuming
    image: str = ""  # portrait, path inside the scenario's asset folder

    def draw_bonus(self, sacrificed: int) -> int:
        too_much = self.extra_draw_max is not None and sacrificed > self.extra_draw_max
        return 0 if sacrificed < self.extra_draw_min or too_much else self.extra_draw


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
    categories: tuple[CategoryDef, ...] = ()
    settings: Settings = field(default_factory=Settings)
    tagline: str = ""
    victory: str = ""
    defeat: str = ""
    asset_dir: str = ""  # folder holding the images; served to clients as /assets/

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

    @cached_property
    def _categories(self) -> dict[str, CategoryDef]:
        return {c.id: c for c in self.categories}

    def card(self, card_id: str) -> CardDef:
        return self._cards[card_id]

    def event(self, event_id: str) -> EventDef:
        return self._events[event_id]

    def project(self, project_id: str) -> ProjectDef:
        return self._projects[project_id]

    def perk(self, perk_id: str | None) -> PerkDef | None:
        return None if perk_id is None else self._perks[perk_id]

    def category(self, category_id: str) -> CategoryDef:
        return self._categories.get(category_id) or CategoryDef(category_id, category_id.title())

    def resource_name(self, tag: str) -> str:
        """Display name of a resource tag (the first resource card providing it)."""
        return next((c.name for c in self.cards if c.provides == tag), tag)
