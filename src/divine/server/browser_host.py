"""The host phone's side of static mode: runs under Pyodide in the host's browser.

A thin wrapper around one ``Hub`` room. Everything goes in and out as JSON strings, so no
Pyodide proxies leak into JavaScript. The page (``web/src/host.ts``) routes each output to
a WebRTC data channel, or to its own player's screen. Contains no game rules.
"""

from __future__ import annotations

import json
from typing import Any

from ..scenarios import SCENARIOS
from .hub import Close, Hub, Output
from .rooms import GameRoom, RoomManager


class BrowserHost:
    def __init__(self, scenario_id: str) -> None:
        self.hub = Hub(RoomManager(SCENARIOS[scenario_id]))
        self.room: GameRoom | None = None

    def create_room(self) -> str:
        self.room = self.hub.manager.create()
        return self.room.room_id

    def open(self, conn_id: str) -> str:
        return _dump(self.hub.open(conn_id, self._room().room_id))

    def receive(self, conn_id: str, text: str) -> str:
        return _dump(self.hub.receive_text(conn_id, text))

    def close(self, conn_id: str) -> str:
        return _dump(self.hub.close(conn_id))

    def snapshot(self) -> str:
        """The whole room, hidden cards included: stays on the host phone."""
        return json.dumps(self._room().to_dict())

    def restore(self, snapshot: str) -> str:
        """Bring back a saved room, paused until ``resume``; returns its room id."""
        room = GameRoom.from_dict(json.loads(snapshot), self.hub.manager.scenario)
        self.room = self.hub.manager.add(room)
        return room.room_id

    def resume(self) -> str:
        return _dump(self.hub.resume(self._room().room_id))

    def _room(self) -> GameRoom:
        if self.room is None:
            raise RuntimeError("no room yet: call create_room or restore first")
        return self.room


def _dump(outputs: list[Output]) -> str:
    """``[{"to": conn_id, "msg": {...}}, {"to": conn_id, "close": true}, ...]``"""
    items: list[dict[str, Any]] = [
        {"to": o.conn_id, "close": True}
        if isinstance(o, Close)
        else {"to": o.conn_id, "msg": o.msg}
        for o in outputs
    ]
    return json.dumps(items)
