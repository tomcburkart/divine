"""Transport-free message hub: turns client messages into ``GameRoom`` calls and says which
connection gets which reply. Contains no game rules.

Both ways of hosting use it: ``app.py`` (FastAPI WebSockets) and ``browser_host.py`` (the
host phone, under Pyodide, over WebRTC). It must not import FastAPI or anything else that
can't run in the browser.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from ..engine import Scenario
from . import protocol
from .rooms import GameRoom, RoomError, RoomManager


@dataclass(frozen=True)
class Send:
    conn_id: str
    msg: dict[str, Any]


@dataclass(frozen=True)
class Close:
    conn_id: str


type Output = Send | Close


def scenario_info(
    scenario: Scenario, mode: Literal["server", "static"], url: str | None = None
) -> dict[str, str | None]:
    """What the page needs before it connects: the theme's name, tagline and backdrop, how
    it is hosted, and (server mode) the address other devices should open."""
    backdrop = (scenario.camp.backdrop or scenario.camp.image) if scenario.camp else ""
    return {
        "id": scenario.id,
        "name": scenario.name,
        "tagline": scenario.tagline,
        "backdrop": backdrop,
        "mode": mode,
        "url": url,
    }


@dataclass
class _Conn:
    room: GameRoom
    player_id: str | None = None


class Hub:
    def __init__(self, manager: RoomManager) -> None:
        self.manager = manager
        self._conns: dict[str, _Conn] = {}
        # Per room: which connection holds each seat.
        self._seats: dict[str, dict[str, str]] = {}

    # --- Connection events ------------------------------------------------------------

    def open(self, conn_id: str, room_id: str) -> list[Output]:
        room = self.manager.get(room_id)
        if room is None:
            return [Send(conn_id, protocol.error("no such room")), Close(conn_id)]
        self._conns[conn_id] = _Conn(room)
        return [Send(conn_id, self.room_info(room))]  # repeated when the seats change

    def receive_text(self, conn_id: str, text: str) -> list[Output]:
        try:
            msg = json.loads(text)
        except ValueError:
            return [Send(conn_id, protocol.error("malformed message"))]
        return self.receive(conn_id, msg)

    def receive(self, conn_id: str, msg: object) -> list[Output]:
        conn = self._conns.get(conn_id)
        if conn is None:
            return []
        room = conn.room
        kind = msg.get("type") if isinstance(msg, dict) else None
        data: dict[str, Any] = msg if isinstance(msg, dict) else {}
        pid = conn.player_id
        try:
            if pid is None:
                if kind != protocol.JOIN_GAME:
                    return [Send(conn_id, protocol.error("join first"))]
                return self._join(conn_id, conn, data)
            if kind == protocol.READY:
                if room.set_ready(pid):
                    return [*self._broadcast(room, protocol.message(protocol.GAME_STARTED)),
                            *self._states(room), *self._watchers(room)]
                return self._broadcast(room, self.lobby_message(room))
            if kind == protocol.SET_DIFFICULTY:
                room.set_difficulty(pid, data.get("difficulty"))
                return self._broadcast(room, self.lobby_message(room))
            if kind == protocol.PLAYER_ACTION:
                room.act(pid, data.get("action") or {})
                return self._states(room)
            if kind == protocol.LEAVE_GAME:
                return [*self.close(conn_id), Close(conn_id)]
        except RoomError as exc:
            return [Send(conn_id, protocol.error(str(exc)))]
        return [Send(conn_id, protocol.error(f"unknown message type: {kind!r}"))]

    def close(self, conn_id: str) -> list[Output]:
        """The connection is gone (or left). Safe to call more than once."""
        conn = self._conns.pop(conn_id, None)
        if conn is None or conn.player_id is None:
            return []
        room, pid = conn.room, conn.player_id
        seats = self._seats.get(room.room_id, {})
        if seats.get(pid) == conn_id:
            del seats[pid]
        room.disconnect(pid)
        out = self._broadcast(
            room,
            protocol.message(
                protocol.PLAYER_LEFT,
                player_id=pid,
                players=room.lobby_view(),
                difficulty=room.difficulty_level,
                paused=room.paused,
            ),
        )
        if room.started:  # the seat is now free, and absent gods may have auto-acted
            out += self._states(room)
        return out + self._watchers(room)

    def resume(self, room_id: str) -> list[Output]:
        """End a restored room's pause (the browser host calls this; it is no wire message)."""
        room = self.manager.get(room_id)
        if room is None:
            return []
        room.resume()
        out = self._broadcast(room, self.lobby_message(room))
        if room.started:
            out += self._states(room)
        return out + self._watchers(room)

    # --- Messages ---------------------------------------------------------------------

    @staticmethod
    def room_info(room: GameRoom) -> dict[str, Any]:
        return protocol.message(
            protocol.ROOM_INFO,
            room_id=room.room_id,
            started=room.started,
            players=room.lobby_view(),
            difficulty=room.difficulty_level,
            paused=room.paused,
        )

    @staticmethod
    def lobby_message(room: GameRoom) -> dict[str, Any]:
        """The lobby changed: seats, readiness, difficulty or the pause."""
        return protocol.message(
            protocol.PLAYER_JOINED,
            players=room.lobby_view(),
            difficulty=room.difficulty_level,
            paused=room.paused,
        )

    def _join(self, conn_id: str, conn: _Conn, data: dict[str, Any]) -> list[Output]:
        room = conn.room
        player = room.join(str(data.get("name", "")), data.get("player_id"))
        conn.player_id = player.id
        self._seats.setdefault(room.room_id, {})[player.id] = conn_id
        welcome = protocol.message(
            protocol.PLAYER_JOINED,
            you=player.id,
            room_id=room.room_id,
            players=room.lobby_view(),
            difficulty=room.difficulty_level,
            paused=room.paused,
        )
        out: list[Output] = [Send(conn_id, welcome)]
        out += self._broadcast(room, self.lobby_message(room))
        if room.started:
            out += self._states(room)
        return out + self._watchers(room)

    def _broadcast(self, room: GameRoom, msg: dict[str, Any]) -> list[Output]:
        seats = self._seats.get(room.room_id, {})
        return [Send(seats[pid], msg) for pid in room.players if pid in seats]

    def _watchers(self, room: GameRoom) -> list[Output]:
        """Connections that haven't joined (say, looking for a free seat) learn of changes
        to the seats through a fresh ``room_info``."""
        info = self.room_info(room)
        return [
            Send(cid, info)
            for cid, c in self._conns.items()
            if c.room is room and c.player_id is None
        ]

    def _states(self, room: GameRoom) -> list[Output]:
        seats = self._seats.get(room.room_id, {})
        return [
            Send(seats[pid], protocol.message(protocol.GAME_STATE, **room.state_view(pid)))
            for pid in room.players
            if pid in seats
        ]
