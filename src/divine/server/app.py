"""FastAPI adapter: carries WebSocket messages to and from the ``Hub``. Contains no game rules."""

from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .hub import Close, Hub, Output, scenario_info
from .rooms import RoomManager

WEB_DIR = Path(__file__).resolve().parents[1] / "web"  # index.html and the built client


def create_app(manager: RoomManager | None = None, public_url: str | None = None) -> FastAPI:
    """``public_url`` is the address other devices should open, shown in the lobby."""
    app = FastAPI(title="divine")
    manager = manager or RoomManager()
    hub = Hub(manager)
    sockets: dict[str, WebSocket] = {}

    async def deliver(outputs: list[Output]) -> bool:
        """Carry out the hub's replies; False once this connection is to be closed."""
        keep_open = True
        for out in outputs:
            ws = sockets.get(out.conn_id)
            if ws is None:
                continue
            if isinstance(out, Close):
                sockets.pop(out.conn_id, None)
                await ws.close()
                keep_open = False
                continue
            try:
                await ws.send_json(out.msg)
            except Exception:
                sockets.pop(out.conn_id, None)
        return keep_open

    @app.get("/scenario.json")
    def scenario() -> dict[str, str | None]:
        return scenario_info(manager.scenario, "server", public_url)

    @app.post("/api/rooms")
    def create_room() -> dict[str, str]:
        return {"room_id": manager.create().room_id}

    @app.websocket("/ws/{room_id}")
    async def ws_endpoint(ws: WebSocket, room_id: str) -> None:
        await ws.accept()
        conn_id = secrets.token_hex(8)
        sockets[conn_id] = ws
        try:
            if not await deliver(hub.open(conn_id, room_id)):
                return
            while True:
                text = await ws.receive_text()
                if not await deliver(hub.receive_text(conn_id, text)):
                    return
        except WebSocketDisconnect:
            pass
        finally:
            sockets.pop(conn_id, None)
            await deliver(hub.close(conn_id))

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    if manager.scenario.asset_dir:  # the active theme's images
        app.mount("/assets", StaticFiles(directory=manager.scenario.asset_dir), name="assets")
    if (WEB_DIR / "static").is_dir():
        app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    return app


app = create_app()
