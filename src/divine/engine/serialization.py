"""JSON-friendly (de)serialization of full states (for saving/resuming) and actions.

A serialized state contains hidden information; send clients ``views.player_view`` instead.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .actions import ACTION_TYPES, Action
from .entities import Card, Gathering, Player, Pledge, Project
from .state import GameState, Phase, Status


def action_to_dict(action: Action) -> dict[str, Any]:
    return {"type": action.kind, **asdict(action)}


def action_from_dict(data: dict[str, Any]) -> Action:
    cls = ACTION_TYPES.get(str(data.get("type")))
    if cls is None:
        raise ValueError(f"unknown action type: {data.get('type')!r}")
    try:
        return cls(**{k: v for k, v in data.items() if k != "type"})
    except TypeError as exc:
        raise ValueError(f"bad action fields: {exc}") from exc


def state_to_dict(state: GameState) -> dict[str, Any]:
    return asdict(state)


def _cards(items: list[dict[str, Any]]) -> tuple[Card, ...]:
    return tuple(Card(**c) for c in items)


def state_from_dict(data: dict[str, Any]) -> GameState:
    d = dict(data)
    d["rng_state"] = tuple(d["rng_state"])
    d["players"] = tuple(Player(**{**p, "hand": _cards(p["hand"])}) for p in d["players"])
    d["phase"] = Phase(d["phase"])
    d["status"] = Status(d["status"])
    for key in ("deck", "discard", "loot"):
        d[key] = _cards(d[key])
    for key in (
        "characters", "event_deck", "event_discard", "completed_projects", "night_report", "log"
    ):
        d[key] = tuple(d[key])
    d["gatherings"] = tuple(
        Gathering(**{**g, "found": _cards(g["found"])}) for g in d["gatherings"]
    )
    if d["project"] is not None:
        pledges = tuple(
            Pledge(pl["player_id"], Card(**pl["card"])) for pl in d["project"]["pledges"]
        )
        d["project"] = Project(d["project"]["def_id"], pledges)
    return GameState(**d)
