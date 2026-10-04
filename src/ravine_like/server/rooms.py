"""Lightweight in-memory rooms. They vanish when the server stops."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Any

from ..engine import (
    Game,
    InvalidAction,
    action_from_dict,
    action_to_dict,
    state_to_dict,
)


class RoomError(Exception):
    pass


@dataclass
class LobbyPlayer:
    id: str
    name: str
    ready: bool = False
    connected: bool = True


@dataclass
class GameRoom:
    room_id: str
    players: dict[str, LobbyPlayer] = field(default_factory=dict)
    game: Game | None = None
    seed: int | None = None

    @property
    def started(self) -> bool:
        return self.game is not None

    def join(self, name: str, player_id: str | None = None) -> LobbyPlayer:
        """Join (or rejoin with a previously issued player id)."""
        if player_id and player_id in self.players:
            if self.players[player_id].connected:
                raise RoomError("player already connected")
            self.players[player_id].connected = True
            return self.players[player_id]
        if self.started:
            raise RoomError("game already started")
        name = name.strip()[:24] or "Player"
        player = LobbyPlayer(id=secrets.token_hex(4), name=name)
        self.players[player.id] = player
        return player

    def disconnect(self, player_id: str) -> None:
        if player_id in self.players:
            if self.started:
                self.players[player_id].connected = False
            else:
                del self.players[player_id]

    def set_ready(self, player_id: str) -> bool:
        """Mark ready; returns True if this started the game."""
        if player_id not in self.players:
            raise RoomError("unknown player")
        self.players[player_id].ready = True
        if not self.started and all(p.ready for p in self.players.values()):
            self.game = Game(
                [(p.id, p.name) for p in self.players.values()],
                seed=self.seed if self.seed is not None else 0,
            )
            return True
        return False

    def act(self, player_id: str, raw_action: dict[str, Any]) -> None:
        if self.game is None:
            raise RoomError("game not started")
        try:
            self.game.step(player_id, action_from_dict(raw_action))
        except (InvalidAction, ValueError) as exc:
            raise RoomError(str(exc)) from exc

    def lobby_view(self) -> list[dict[str, Any]]:
        return [
            {"id": p.id, "name": p.name, "ready": p.ready, "connected": p.connected}
            for p in self.players.values()
        ]

    def state_view(self, player_id: str) -> dict[str, Any]:
        assert self.game is not None
        obs = self.game.observe(player_id)
        return {
            "state": state_to_dict(obs.state),
            "legal_actions": [action_to_dict(a) for a in self.game.legal_actions(player_id)],
        }


class RoomManager:
    def __init__(self) -> None:
        self.rooms: dict[str, GameRoom] = {}

    def create(self, seed: int | None = None) -> GameRoom:
        room_id = secrets.token_hex(2).upper()
        while room_id in self.rooms:
            room_id = secrets.token_hex(2).upper()
        room = GameRoom(room_id, seed=seed if seed is not None else secrets.randbits(32))
        self.rooms[room_id] = room
        return room

    def get(self, room_id: str) -> GameRoom | None:
        return self.rooms.get(room_id.upper())
