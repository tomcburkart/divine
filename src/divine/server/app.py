"""FastAPI adapter: transports messages to/from the engine. Contains no game rules."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import protocol
from .rooms import GameRoom, RoomError, RoomManager

WEB_DIR = Path(__file__).resolve().parents[1] / "web"  # index.html and the built client


class Connections:
    def __init__(self) -> None:
        self.sockets: dict[str, WebSocket] = {}

    async def send(self, player_id: str, msg: dict[str, Any]) -> None:
        ws = self.sockets.get(player_id)
        if ws is not None:
            try:
                await ws.send_json(msg)
            except Exception:
                self.sockets.pop(player_id, None)

    async def broadcast(self, room: GameRoom, msg: dict[str, Any]) -> None:
        for pid in list(room.players):
            await self.send(pid, msg)

    async def broadcast_state(self, room: GameRoom) -> None:
        for pid in list(room.players):
            await self.send(pid, protocol.message(protocol.GAME_STATE, **room.state_view(pid)))


def lobby_message(room: GameRoom) -> dict[str, Any]:
    """The lobby changed: seats, readiness or difficulty."""
    return protocol.message(
        protocol.PLAYER_JOINED, players=room.lobby_view(), difficulty=room.difficulty_level
    )


def create_app(manager: RoomManager | None = None, public_url: str | None = None) -> FastAPI:
    """``public_url`` is the address other devices should open, shown in the lobby."""
    app = FastAPI(title="divine")
    manager = manager or RoomManager()
    conns: dict[str, Connections] = {}

    @app.get("/api/scenario")
    def scenario_info() -> dict[str, str | None]:
        s = manager.scenario
        backdrop = (s.camp.backdrop or s.camp.image) if s.camp else ""
        return {
            "id": s.id,
            "name": s.name,
            "tagline": s.tagline,
            "backdrop": backdrop,
            "url": public_url,
        }

    @app.post("/api/rooms")
    def create_room() -> dict[str, str]:
        return {"room_id": manager.create().room_id}

    @app.get("/api/rooms/{room_id}")
    def room_info(room_id: str) -> dict[str, Any]:
        room = manager.get(room_id)
        if room is None:
            return {"exists": False}
        return {
            "exists": True,
            "started": room.started,
            "players": room.lobby_view(),
            "difficulty": room.difficulty_level,
        }

    @app.websocket("/ws/{room_id}")
    async def ws_endpoint(ws: WebSocket, room_id: str) -> None:
        room = manager.get(room_id)
        await ws.accept()
        if room is None:
            await ws.send_json(protocol.error("no such room"))
            await ws.close()
            return
        c = conns.setdefault(room.room_id, Connections())
        player_id: str | None = None
        try:
            while True:
                try:
                    msg = await ws.receive_json()
                except ValueError:
                    await ws.send_json(protocol.error("malformed message"))
                    continue
                kind = msg.get("type") if isinstance(msg, dict) else None
                if player_id is None:
                    if kind != protocol.JOIN_GAME:
                        await ws.send_json(protocol.error("join first"))
                        continue
                    try:
                        player = room.join(str(msg.get("name", "")), msg.get("player_id"))
                    except RoomError as exc:
                        await ws.send_json(protocol.error(str(exc)))
                        continue
                    player_id = player.id
                    c.sockets[player_id] = ws
                    await c.send(
                        player_id,
                        protocol.message(
                            protocol.PLAYER_JOINED,
                            you=player_id,
                            room_id=room.room_id,
                            players=room.lobby_view(),
                            difficulty=room.difficulty_level,
                        ),
                    )
                    await c.broadcast(room, lobby_message(room))
                    if room.started:
                        await c.broadcast_state(room)
                elif kind == protocol.READY:
                    try:
                        started = room.set_ready(player_id)
                    except RoomError as exc:
                        await ws.send_json(protocol.error(str(exc)))
                        continue
                    if started:
                        await c.broadcast(room, protocol.message(protocol.GAME_STARTED))
                        await c.broadcast_state(room)
                    else:
                        await c.broadcast(room, lobby_message(room))
                elif kind == protocol.SET_DIFFICULTY:
                    try:
                        room.set_difficulty(player_id, msg.get("difficulty"))
                    except RoomError as exc:
                        await ws.send_json(protocol.error(str(exc)))
                        continue
                    await c.broadcast(room, lobby_message(room))
                elif kind == protocol.PLAYER_ACTION:
                    try:
                        room.act(player_id, msg.get("action") or {})
                    except RoomError as exc:
                        await ws.send_json(protocol.error(str(exc)))
                        continue
                    await c.broadcast_state(room)
                elif kind == protocol.LEAVE_GAME:
                    break
                else:
                    await ws.send_json(protocol.error(f"unknown message type: {kind!r}"))
        except WebSocketDisconnect:
            pass
        finally:
            if player_id is not None:
                c.sockets.pop(player_id, None)
                room.disconnect(player_id)
                await c.broadcast(
                    room,
                    protocol.message(
                        protocol.PLAYER_LEFT,
                        player_id=player_id,
                        players=room.lobby_view(),
                        difficulty=room.difficulty_level,
                    ),
                )
                if room.started:  # the seat is now free, and absent gods may have auto-acted
                    await c.broadcast_state(room)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    if manager.scenario.asset_dir:  # the active theme's images
        app.mount("/assets", StaticFiles(directory=manager.scenario.asset_dir), name="assets")
    if (WEB_DIR / "static").is_dir():
        app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    return app


app = create_app()
