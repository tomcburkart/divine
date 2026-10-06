"""Lightweight in-memory rooms. They vanish when the server stops."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Any

from ..engine import (
    MAX_DIFFICULTY,
    MAX_PLAYERS,
    MIN_DIFFICULTY,
    ChooseCharacter,
    Game,
    InvalidAction,
    Sacrifice,
    Scenario,
    SetLeader,
    action_from_dict,
    action_to_dict,
)
from ..scenarios import DEFAULT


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
    players: dict[str, LobbyPlayer] = field(default_factory=dict)  # seats, in join order
    game: Game | None = None
    seed: int | None = None
    scenario: Scenario = DEFAULT
    difficulty: float | None = None  # None: the scenario's default

    @property
    def difficulty_level(self) -> float:
        return self.scenario.settings.difficulty if self.difficulty is None else self.difficulty

    @property
    def started(self) -> bool:
        return self.game is not None

    def join(self, name: str, player_id: str | None = None) -> LobbyPlayer:
        """Join the lobby, or take a free seat (by its player id) in a started game."""
        if player_id and player_id in self.players:
            if self.players[player_id].connected:
                raise RoomError("that seat is taken")
            self.players[player_id].connected = True
            self._maintain()
            return self.players[player_id]
        if self.started:
            raise RoomError("game already started; pick a free seat")
        if len(self.players) >= MAX_PLAYERS:
            raise RoomError(f"room is full ({MAX_PLAYERS} players)")
        name = name.strip()[:24] or "Player"
        player = LobbyPlayer(id=secrets.token_hex(4), name=name)
        self.players[player.id] = player
        return player

    def disconnect(self, player_id: str) -> None:
        """Before the start a player just leaves; afterwards their seat becomes free."""
        if player_id in self.players:
            if self.started:
                self.players[player_id].connected = False
                self._maintain()
            else:
                del self.players[player_id]

    def set_difficulty(self, player_id: str, value: object) -> None:
        """The leader (the first seat) picks the difficulty before the game starts."""
        if self.started:
            raise RoomError("the game has already started")
        if not self.players or player_id != next(iter(self.players)):
            raise RoomError("only the leader can set the difficulty")
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise RoomError("difficulty must be a number")
        if not MIN_DIFFICULTY <= value <= MAX_DIFFICULTY:
            raise RoomError(f"difficulty must be between {MIN_DIFFICULTY:g} and {MAX_DIFFICULTY:g}")
        self.difficulty = round(float(value), 1)

    def set_ready(self, player_id: str) -> bool:
        """Mark ready; returns True if this started the game."""
        if player_id not in self.players:
            raise RoomError("unknown player")
        self.players[player_id].ready = True
        if not self.started and all(p.ready for p in self.players.values()):
            self.game = Game(
                [(p.id, p.name) for p in self.players.values()],
                self.scenario,
                seed=self.seed if self.seed is not None else 0,
                difficulty=self.difficulty,
            )
            self._maintain()
            return True
        return False

    def act(self, player_id: str, raw_action: dict[str, Any]) -> None:
        if self.game is None:
            raise RoomError("game not started")
        try:
            self.game.step(player_id, action_from_dict(raw_action))
        except (InvalidAction, ValueError) as exc:
            raise RoomError(str(exc)) from exc
        self._maintain()

    def _maintain(self) -> None:
        """Keep the game moving despite absent players. Runs after every change.

        Absent gods get a character card and lock in a zero sacrifice; a free leader seat
        hands leadership to a connected god. The automatic moves go through ``Game.step``
        like any other, so they are recorded in the history and the game still replays
        exactly.
        """
        game = self.game
        if game is None or game.is_over:
            return
        leader = game.state.leader_id
        if not self.players[leader].connected:
            heirs = [
                p.id
                for p in game.state.players
                if p.id != leader and not p.mortal and self.players[p.id].connected
            ]
            if heirs:
                game.step(leader, SetLeader(secrets.choice(heirs)))
        # Absent gods get the first free character card, so choosing never stalls.
        while absent := [p for p in game.state.awaiting_character if not self.players[p].connected]:
            game.step(absent[0], ChooseCharacter(game.state.free_characters()[0]))
        # Re-check after every step: the last plan resolves the day and ends the loop.
        while absent := [p for p in game.state.awaiting_plan if not self.players[p].connected]:
            game.step(absent[0], Sacrifice(0))

    def lobby_view(self) -> list[dict[str, Any]]:
        return [
            {"id": p.id, "name": p.name, "ready": p.ready, "connected": p.connected}
            for p in self.players.values()
        ]

    def state_view(self, player_id: str) -> dict[str, Any]:
        """Everything one player may see: never the raw game state."""
        assert self.game is not None
        return {
            "view": self.game.observe(player_id).view,
            "legal_actions": [action_to_dict(a) for a in self.game.legal_actions(player_id)],
            "seats": self.lobby_view(),
        }


class RoomManager:
    def __init__(self, scenario: Scenario = DEFAULT) -> None:
        self.scenario = scenario
        self.rooms: dict[str, GameRoom] = {}

    def create(self, seed: int | None = None) -> GameRoom:
        room_id = secrets.token_hex(2).upper()
        while room_id in self.rooms:
            room_id = secrets.token_hex(2).upper()
        seed = seed if seed is not None else secrets.randbits(32)
        room = GameRoom(room_id, seed=seed, scenario=self.scenario)
        self.rooms[room_id] = room
        return room

    def get(self, room_id: str) -> GameRoom | None:
        return self.rooms.get(room_id.upper())
