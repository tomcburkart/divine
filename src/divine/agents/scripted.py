"""Deterministic scripted strategies, for balance testing.

Each god plays one strategy, which decides how much faith it gathers with and whether it
builds:

- ``idle`` never gathers and never builds (a baseline: how far does doing nothing get you?)
- ``hoarder`` gathers with the faith above a reserve of 2, eats whatever restores faith, and
  never spends building materials (it hands them to the builders instead)
- ``investor`` gathers with everything above a reserve of 1 and pledges every building
  material it can to the open project
- ``steward`` invests like an investor, but passes food to the gods whose perk makes it
  restore more (the best strategy found so far, see ``docs/balance.md``)

A spec like ``"investor:2"`` overrides the reserve, and ``"investor:efficient=1"`` any
other field of ``Strategy``. On top of their strategy, all scripted gods follow the
same team conventions, the kind a table agrees on out loud:

- restore a mortal teammate as soon as someone holds enough relics, and pool relics with
  whoever holds the most
- take all loot before it is discarded
- give a consumable to a teammate in danger if you can spare it
- the leader starts the most useful project the team can pay for right now

Agents read only their own observation, the scenario (everyone knows the card list) and the
team's strategies (everyone knows how the others play).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from typing import Any

from ..engine import (
    AbandonProject,
    Action,
    Apotheosis,
    ChooseCharacter,
    Consume,
    GiveCard,
    Observation,
    Pledge,
    Sacrifice,
    Scenario,
    StartProject,
    TakeLoot,
)
from ..engine.scenario import ANY_CATEGORY, ProjectDef, Target

CARD_VALUE = 0.5  # rough faith-equivalent of one card, for weighing projects
DANGER = 2  # a god at this much faith or less is in danger of turning mortal tonight


@dataclass(frozen=True)
class Strategy:
    name: str
    reserve: int | None  # faith kept back when gathering; None: never gathers
    builds: bool  # pledges building materials to projects
    efficient: bool = False  # gather for the most cards per faith, not the most cards
    feed_gluttons: bool = False  # give food to gods whose perk adds faith when eating

    @property
    def gathers(self) -> bool:
        return self.reserve is not None

    @property
    def scripted(self) -> bool:
        return self.name != "random"


STRATEGIES = {
    "random": Strategy("random", 0, False),
    "idle": Strategy("idle", None, False),
    "hoarder": Strategy("hoarder", 2, False),
    "investor": Strategy("investor", 1, True),
    "steward": Strategy("steward", 1, True, feed_gluttons=True),
}

OPTIONS = {f.name: f.type for f in fields(Strategy) if f.name != "name"}



def parse_strategy(spec: str) -> Strategy:
    """``"hoarder"``, ``"hoarder:3"`` (with a different reserve), or with more overrides:
    ``"investor:efficient=1:feed_gluttons=1"`` (``none`` for no reserve)."""
    name, *options = spec.split(":")
    if name not in STRATEGIES:
        raise ValueError(f"unknown strategy {name!r}; choose from {sorted(STRATEGIES)}")
    strategy = STRATEGIES[name]
    for option in options:
        key, _, value = option.rpartition("=")
        key = key or "reserve"
        if key not in OPTIONS:
            raise ValueError(f"unknown strategy option {key!r}; choose from {sorted(OPTIONS)}")
        parsed: Any = None if value == "none" else int(value)
        changes: dict[str, Any] = {key: bool(parsed) if OPTIONS[key] == "bool" else parsed}
        strategy = replace(strategy, **changes)
    return strategy


Json = dict[str, Any]


class ScriptedAgent:
    def __init__(self, scenario: Scenario, strategy: Strategy, team: Mapping[str, Strategy]):
        self.scenario = scenario
        self.strategy = strategy
        self.team = team
        self._given: set[int] = set()  # food this god gave away; never again, or it bounces

    def act(self, observation: Observation, legal_actions: list[Action]) -> Action | None:
        v = observation.view
        me = next(p for p in v["players"] if p["id"] == v["you"])
        match v["phase"]:
            case "choose":
                return next((a for a in legal_actions if isinstance(a, ChooseCharacter)), None)
            case "day":
                if any(isinstance(a, Sacrifice) for a in legal_actions):
                    return Sacrifice(self._sacrifice(v, me))
            case "evening":
                return self._evening(v, me, legal_actions)
        return None  # the night, and anything else, is the leader's to end

    # --- Day ---------------------------------------------------------------------------

    def _sacrifice(self, v: Json, me: Json) -> int:
        """Draw as many cards as the faith above the reserve allows, for the least faith."""
        reserve = self.strategy.reserve
        if reserve is None:
            return 0
        budget = max(0, me["faith"] - reserve)
        perk = self.scenario.perk(me["perk"]["id"]) if me["perk"] else None
        if me["perk"] and me["perk"].get("uses_left") == 0:
            perk = None
        bonus = sum(
            self.scenario.project(p["id"]).gather_bonus for p in v["projects"] if p["completed"]
        )

        def cards(n: int) -> int:
            return 0 if n == 0 else n + bonus + (perk.draw_bonus(n) if perk else 0)

        if self.strategy.efficient:
            return max(range(budget + 1), key=lambda n: (cards(n) / max(n, 1), cards(n), -n))
        return max(range(budget + 1), key=lambda n: (cards(n), -n))

    # --- Evening -----------------------------------------------------------------------

    def _evening(self, v: Json, me: Json, legal: list[Action]) -> Action | None:
        def first(kind: type[Action]) -> Action | None:
            return next((a for a in legal if isinstance(a, kind)), None)

        if action := first(Apotheosis) or first(TakeLoot):
            return action
        alive = [p for p in v["players"] if not p["mortal"]]
        others = [p for p in alive if p["id"] != me["id"]]
        mine = me["hand"]
        food = sorted((c for c in mine if c["kind"] == "consumable"), key=lambda c: c["faith"])
        spare = [c for c in food if c["uid"] not in self._given]

        # Feed a teammate in danger who has nothing to eat, if I can spare it.
        hungry = [
            p
            for p in others
            if p["faith"] <= DANGER
            and me["faith"] >= p["faith"] + 2
            and not any(c["kind"] == "consumable" for c in p["hand"])
        ]
        if spare and hungry:
            weakest = min(hungry, key=lambda p: p["faith"])
            return self._give(spare[0], weakest)

        # Food goes further with a glutton.
        bonus = self._consume_bonus(me)
        if self.strategy.feed_gluttons and spare and not bonus and me["faith"] >= 2:
            for p in others:
                extra = self._consume_bonus(p)
                room = v["max_faith"] - p["faith"]
                fits = [c for c in spare if c["faith"] + extra <= room]
                if extra and fits and self.team[p["id"]].scripted:
                    return self._give(fits[-1], p)

        # Eat the biggest thing that fits, or anything when in danger.
        room = v["max_faith"] - me["faith"]
        fits = [c for c in food if c["faith"] + bonus <= room]
        if fits or (food and me["faith"] <= 1):
            return Consume((fits or food)[-1]["uid"])

        # Pool relics with whoever holds the most (earliest seat on ties).
        relics = [c for c in mine if c["kind"] == "relic"]
        if relics:
            keepers = [p for p in alive if self.team[p["id"]].scripted]
            keeper = max(keepers, key=lambda p: (_count(p, "relic"), -keepers.index(p)))
            if keeper["id"] != me["id"]:
                return GiveCard(relics[0]["uid"], keeper["id"])

        # Builders pledge; everyone else hands building materials to a builder.
        materials = [c for c in mine if c["kind"] == "resource"]
        builders = [p for p in alive if self.team[p["id"]].builds]
        if self.strategy.builds:
            if action := first(Pledge):
                return action
        elif materials and builders and self.strategy.scripted:
            return GiveCard(materials[0]["uid"], builders[0]["id"])

        if v["leader_id"] == me["id"] and builders:
            return self._lead_project(v, alive, legal)
        return None

    def _give(self, food: Json, to: Json) -> Action:
        self._given.add(food["uid"])
        return GiveCard(food["uid"], to["id"])

    def _capacity(self, v: Json, category: str, alive: int) -> int:
        """How many gods the built projects shelter from an event of this category."""
        built = [self.scenario.project(p["id"]) for p in v["projects"] if p["completed"]]
        return sum(b.shelters or alive for b in built if _guards(b, category))

    def _consume_bonus(self, me: Json) -> int:
        perk = self.scenario.perk(me["perk"]["id"]) if me["perk"] else None
        if perk is None or me["perk"].get("uses_left") == 0:
            return 0
        return perk.consume_bonus

    # --- Leading projects --------------------------------------------------------------

    def _lead_project(self, v: Json, alive: list[Json], legal: list[Action]) -> Action | None:
        """Start the most useful project per card that the team can pay for right now."""
        pool: Counter[str] = Counter()
        for p in alive:
            if self.team[p["id"]].scripted:
                pool.update(c["provides"] for c in p["hand"] if c.get("provides"))
        if v["project"] is not None:
            need = {r["tag"]: r["count"] - r["pledged"] for r in v["project"]["requires"]}
            if any(pool[tag] < n for tag, n in need.items()):
                return next((a for a in legal if isinstance(a, AbandonProject)), None)
            return None
        # Costs as the players see them (they grow with the group).
        costs = {p["id"]: {r["tag"]: r["count"] for r in p["requires"]} for p in v["projects"]}
        best: tuple[float, StartProject] | None = None
        for action in legal:
            if isinstance(action, StartProject):
                cost = costs[action.project]
                if any(pool[tag] < n for tag, n in cost.items()):
                    continue
                value = self._value(v, self.scenario.project(action.project), len(alive))
                ratio = value / (sum(cost.values()) or 1)
                if value > 0 and (best is None or ratio > best[0]):
                    best = (ratio, action)
        return best[1] if best else None

    def _value(self, v: Json, project: ProjectDef, alive: int) -> float:
        """Expected faith a project saves or brings over the rest of the game."""
        left = v["days"] - v["day"]  # nights (and days) still to come
        if left <= 0:
            return 0.0
        value = 0.0
        if project.protects:
            total = sum(e.copies for e in self.scenario.events)
            harm = hits = 0.0
            for e in self.scenario.events:
                if not e.harmful or not _guards(project, e.category):
                    continue
                targets = alive if e.target is Target.ALL else 1
                uncovered = max(0, targets - self._capacity(v, e.category, alive))
                sheltered = min(uncovered, project.shelters or uncovered)
                if sheltered:
                    harm += e.copies * sheltered * (max(0, -e.faith) + e.lose_cards * CARD_VALUE)
                    hits += e.copies
            if hits:
                per_night = harm / total
                if project.single_use:
                    chance = hits / total
                    value += (1 - (1 - chance) ** left) * per_night / chance
                else:
                    value += per_night * left
        if project.gather_bonus:
            gatherers = sum(
                1 for p in v["players"] if not p["mortal"] and self.team[p["id"]].gathers
            )
            days = 1 if project.single_use else left
            value += project.gather_bonus * gatherers * days * CARD_VALUE
        if project.nightly_faith:
            value += project.nightly_faith * alive * left * 0.5  # some of it overflows
        return value


def _guards(project: ProjectDef, category: str) -> bool:
    return bool({category, ANY_CATEGORY} & set(project.protects))


def _count(player: Json, kind: str) -> int:
    return sum(c["kind"] == kind for c in player["hand"])
