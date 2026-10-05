"""Per-player views: the only game data that may leave the server.

Other players' private cards show only their kind, other players' plans only whether they
are locked in, and the deck order, seed and RNG state are never included.
"""

from __future__ import annotations

from typing import Any

from .entities import Card, Player
from .scenario import Scenario
from .state import GameState

LOG_TAIL = 40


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
        "text": d.text,
    }


def _held_card(scenario: Scenario, card: Card, visible: bool) -> dict[str, Any]:
    if visible or not scenario.card(card.def_id).private:
        return card_view(scenario, card)
    return {"hidden": True, "kind": str(scenario.card(card.def_id).kind)}


def _player_view(scenario: Scenario, p: Player, viewer: str) -> dict[str, Any]:
    perk = scenario.perk(p.perk)
    mine = p.id == viewer
    return {
        "id": p.id,
        "name": p.name,
        "faith": p.faith,
        "mortal": p.mortal,
        "perk": None if perk is None else {"id": perk.id, "name": perk.name, "text": perk.text},
        "hand": [_held_card(scenario, c, mine) for c in p.hand],
        "locked_in": p.plan is not None,
        "plan": p.plan if mine else None,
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
            "id": d.id,
            "name": d.name,
            "text": d.text,
            "requires": [
                {"tag": r.tag, "count": r.count, "pledged": pledged.get(r.tag, 0)}
                for r in d.requires
            ],
            "pledges": [
                {"player_id": pl.player_id, "card": card_view(scenario, pl.card)}
                for pl in state.project.pledges
            ],
        }
    event = scenario.event(state.last_event) if state.last_event else None
    s = scenario.settings
    return {
        "you": viewer,
        "scenario": scenario.name,
        "day": state.day,
        "days": s.days,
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
        "projects": [
            {
                "id": p.id,
                "name": p.name,
                "text": p.text,
                "requires": [{"tag": r.tag, "count": r.count} for r in p.requires],
                "completed": p.id in state.completed_projects,
            }
            for p in scenario.projects
        ],
        "last_event": (
            None if event is None else {"id": event.id, "name": event.name, "text": event.text}
        ),
        "log": list(state.log[-LOG_TAIL:]),
    }
