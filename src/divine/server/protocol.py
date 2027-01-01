"""Versioned wire protocol. Explicit JSON messages; no Python objects cross the wire."""

from __future__ import annotations

from typing import Any

PROTOCOL_VERSION = 4

# Client -> server
JOIN_GAME = "join_game"
PLAYER_ACTION = "player_action"
READY = "ready"
SET_DIFFICULTY = "set_difficulty"  # the leader, before the start
LEAVE_GAME = "leave_game"

# Server -> client
ROOM_INFO = "room_info"  # sent as soon as a connection opens, before join_game
GAME_STATE = "game_state"
PLAYER_JOINED = "player_joined"
PLAYER_LEFT = "player_left"
GAME_STARTED = "game_started"
ERROR = "error"


def message(msg_type: str, **payload: Any) -> dict[str, Any]:
    return {"v": PROTOCOL_VERSION, "type": msg_type, **payload}


def error(text: str) -> dict[str, Any]:
    return message(ERROR, message=text)
