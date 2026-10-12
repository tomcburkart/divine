"""Per-player views: the only game data that may leave the server.

Other players' private cards show only their kind, other players' plans only whether they
are locked in, and the deck order, seed and RNG state are never included.

Effect texts are generated here from the mechanical fields, so scenario files only supply
names and flavour and the rules text can never disagree with the rules.
"""

from __future__ import annotations

from typing import Any

from .entities import Card, Player
from .scenario import (
    ANY_CATEGORY,
    CardDef,
    CardKind,
    EventDef,
    PerkDef,
    ProjectDef,
    Scenario,
    Target,
)
from .state import GameState, Phase

LOG_TAIL = 40


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# --- Effect texts --------------------------------------------------------------------------


def card_effect(scenario: Scenario, d: CardDef) -> str:
    match d.kind:
        case CardKind.CONSUMABLE:
            return f"Restores {d.faith} faith."
        case CardKind.RELIC:
            return f"{scenario.settings.relics_per_apotheosis} relics restore a mortal god."
        case _:
            return "Building material for projects." if d.provides else "Not good for anything."


def event_effect(scenario: Scenario, e: EventDef) -> str:
    who = {
        Target.ALL: "Every god",
        Target.RANDOM: "One random god",
        Target.WEAKEST: "The god with the least faith",
    }[e.target]
    parts = []
    if e.faith < 0:
        parts.append(f"loses {-e.faith} faith")
    if e.faith > 0:
        parts.append(f"regains {e.faith} faith")
    if e.draw:
        parts.append(f"finds {_plural(e.draw, 'card')}")
    if e.lose_cards:
        parts.append(f"loses {_plural(e.lose_cards, 'random card')}")
    if not parts:
        return "Nothing happens."
    text = f"{who} {_join(parts)}."
    if e.harmful:
        category = scenario.category(e.category).name.lower()
        text += f" A project protecting against {category} prevents the harm."
    return text


def project_effect(scenario: Scenario, p: ProjectDef) -> str:
    parts = []
    if p.protects:
        if ANY_CATEGORY in p.protects:
            what = "any harmful night event"
        else:
            names = [scenario.category(c).name.lower() for c in p.protects]
            what = f"harmful {_join(names)} events"
        who = (
            "everyone"
            if p.shelters is None
            else f"{_plural(p.shelters, 'god')} (the weakest first)"
        )
        parts.append(f"Protects {who} from {what}" + (" once." if p.single_use else "."))
    if p.gather_bonus:
        when = "at the next gathering" if p.single_use else "whenever they gather"
        parts.append(f"Every god finds {_plural(p.gather_bonus, 'extra card')} {when}.")
    if p.nightly_faith:
        parts.append(f"Every god regains {p.nightly_faith} faith each night.")
    return " ".join(parts) or "Does absolutely nothing."


def perk_effect(p: PerkDef) -> str:
    parts = []
    if p.extra_draw:
        text = f"Find {_plural(p.extra_draw, 'extra card')} when gathering"
        if p.extra_draw_max is not None and p.extra_draw_max == p.extra_draw_min:
            text += f" with exactly {p.extra_draw_min} faith"
        elif p.extra_draw_min > 1:
            text += f" with at least {p.extra_draw_min} faith"
        parts.append(text + ".")
    if p.event_shield:
        parts.append(f"Lose {p.event_shield} less faith to night events.")
    if p.consume_bonus:
        parts.append(f"Consumables restore {p.consume_bonus} extra faith.")
    if p.uses is not None:
        times = {1: "once", 2: "twice"}.get(p.uses, f"{p.uses} times")
        parts.append(f"Works only {times}.")
    return " ".join(parts)


# --- Views ---------------------------------------------------------------------------------


def card_view(scenario: Scenario, card: Card) -> dict[str, Any]:
    d = scenario.card(card.def_id)
    return {
        "uid": card.uid,
        "id": d.id,
        "name": d.name,
        "kind": str(d.kind),
        "private": d.private,
        "provides": d.provides,
        "faith": d.faith,
        "flavor": d.flavor,
        "icon": d.icon,
        "image": d.image,
        "effect": card_effect(scenario, d),
    }


def _held_card(scenario: Scenario, card: Card, visible: bool) -> dict[str, Any]:
    if visible or not scenario.card(card.def_id).private:
        return card_view(scenario, card)
    return {"hidden": True, "kind": str(scenario.card(card.def_id).kind)}


def _perk_view(perk: PerkDef | None) -> dict[str, Any] | None:
    if perk is None:
        return None
    return {
        "id": perk.id,
        "name": perk.name,
        "nickname": perk.nickname,
        "flavor": perk.flavor,
        "image": perk.image,
        "sprites": list(perk.sprites),
        "effect": perk_effect(perk),
    }


def _player_view(scenario: Scenario, p: Player, viewer: str) -> dict[str, Any]:
    mine = p.id == viewer
    perk = scenario.perk(p.perk)
    perk_view = _perk_view(perk)
    if perk_view is not None and perk is not None and perk.uses is not None:
        perk_view["uses_left"] = max(0, perk.uses - p.perk_used)
    return {
        "id": p.id,
        "name": p.name,
        "faith": p.faith,
        "mortal": p.mortal,
        "perk": perk_view,
        "hand": [_held_card(scenario, c, mine) for c in p.hand],
        "locked_in": p.plan is not None,
        "plan": p.plan if mine else None,
    }


def _requirements(
    scenario: Scenario, p: ProjectDef, pledged: dict[str, int], state: GameState
) -> list[Any]:
    icons = {c.provides: c.icon for c in scenario.cards if c.provides}
    return [
        {
            "tag": r.tag,
            "name": scenario.resource_name(r.tag),
            "icon": icons.get(r.tag, ""),
            "count": r.count,
            "pledged": pledged.get(r.tag, 0),
        }
        for r in scenario.cost(p.id, len(state.players), state.difficulty)
    ]


def _project_def_view(scenario: Scenario, p: ProjectDef, state: GameState) -> dict[str, Any]:
    return {
        "id": p.id,
        "name": p.name,
        "icon": p.icon,
        "image": p.image,
        "flavor": p.flavor,
        "effect": project_effect(scenario, p),
        "single_use": p.single_use,
        "requires": _requirements(scenario, p, {}, state),
        "completed": p.id in state.completed_projects,
    }


def _event_view(scenario: Scenario, e: EventDef) -> dict[str, Any]:
    category = scenario.category(e.category)
    return {
        "id": e.id,
        "name": e.name,
        "category": {"id": category.id, "name": category.name, "icon": category.icon},
        "flavor": e.flavor,
        "story": e.story,
        "image": e.image,
        "effect": event_effect(scenario, e),
    }


def player_view(scenario: Scenario, state: GameState, viewer: str) -> dict[str, Any]:
    project = None
    if state.project is not None:
        d = scenario.project(state.project.def_id)
        pledged: dict[str, int] = {}
        for pl in state.project.pledges:
            tag = scenario.card(pl.card.def_id).provides
            if tag is not None:
                pledged[tag] = pledged.get(tag, 0) + 1
        project = {
            **_project_def_view(scenario, d, state),
            "requires": _requirements(scenario, d, pledged, state),
            "pledges": [
                {"player_id": pl.player_id, "card": card_view(scenario, pl.card)}
                for pl in state.project.pledges
            ],
        }
    s = scenario.settings
    owners = {p.character: p.id for p in state.players if p.character is not None}
    return {
        "you": viewer,
        "scenario": {
            "name": scenario.name,
            "tagline": scenario.tagline,
            "victory": scenario.victory,
            "defeat": scenario.defeat,
            "camp": (
                None
                if scenario.camp is None
                else {
                    "image": scenario.camp.image,
                    "fire": list(scenario.camp.fire),
                    "ring": list(scenario.camp.ring),
                }
            ),
        },
        "day": state.day,
        "days": s.days,
        "difficulty": state.difficulty,
        "max_faith": s.max_faith,
        "relics_per_apotheosis": s.relics_per_apotheosis,
        "phase": str(state.phase),
        "status": str(state.status),
        "leader_id": state.leader_id,
        "players": [_player_view(scenario, p, viewer) for p in state.players],
        "deck_size": len(state.deck),
        "discard_size": len(state.discard),
        "loot": [card_view(scenario, c) for c in state.loot],
        "project": project,
        "projects": [_project_def_view(scenario, p, state) for p in scenario.projects],
        "last_event": (
            _event_view(scenario, scenario.event(state.last_event)) if state.last_event else None
        ),
        "night_report": list(state.night_report),
        "characters": (
            [
                {
                    "slot": slot,
                    "owner": owners.get(slot),
                    # face-down cards reveal nothing until someone flips them
                    "perk": _perk_view(scenario.perk(perk)) if slot in owners else None,
                }
                for slot, perk in enumerate(state.characters)
            ]
            if state.phase is Phase.CHOOSE
            else []
        ),
        "gatherings": [
            {
                "player_id": g.player_id,
                "sacrificed": g.sacrificed,
                "fell": g.fell,
                "found": [_held_card(scenario, c, g.player_id == viewer) for c in g.found],
            }
            for g in state.gatherings
        ],
        "log": list(state.log[-LOG_TAIL:]),
    }
