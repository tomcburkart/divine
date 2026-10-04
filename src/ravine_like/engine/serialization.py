"""JSON-friendly (de)serialization of states and actions."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .actions import ACTION_TYPES, Action
from .entities import Player
from .state import GameState, Phase, Status


def action_to_dict(action: Action) -> dict[str, Any]:
    return {"type": action.kind, **{k: v for k, v in asdict(action).items()}}


def action_from_dict(data: dict[str, Any]) -> Action:
    cls = ACTION_TYPES.get(str(data.get("type")))
    if cls is None:
        raise ValueError(f"unknown action type: {data.get('type')!r}")
    try:
        return cls(**{k: v for k, v in data.items() if k != "type"})
    except TypeError as exc:
        raise ValueError(f"bad action fields: {exc}") from exc


def state_to_dict(state: GameState) -> dict[str, Any]:
    data = asdict(state)
    data["rng_state"] = list(state.rng_state)
    data["current_player_id"] = state.current_player_id  # derived; ignored on load
    data["players"] = [asdict(p) for p in state.players]
    for key in ("active_events", "pending_decisions", "log"):
        data[key] = list(data[key])
    return data


def state_from_dict(data: dict[str, Any]) -> GameState:
    data = {k: v for k, v in data.items() if k != "current_player_id"}
    data["rng_state"] = tuple(data["rng_state"])
    data["players"] = tuple(Player(**p) for p in data["players"])
    data["phase"] = Phase(data["phase"])
    data["status"] = Status(data["status"])
    for key in ("active_events", "pending_decisions", "log"):
        data[key] = tuple(data[key])
    return GameState(**data)
