from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from divine.engine import MAX_PLAYERS, Phase
from divine.server.app import create_app
from divine.server.rooms import GameRoom, RoomError


def started_room() -> tuple[GameRoom, str, str]:
    """Two gods who have chosen their characters, at the first night."""
    room = GameRoom("ROOM", seed=1)
    a, b = room.join("Ann").id, room.join("Bo").id
    room.set_ready(a)
    assert room.set_ready(b)
    room.act(a, {"type": "ChooseCharacter", "slot": 0})
    room.act(b, {"type": "ChooseCharacter", "slot": 1})
    room.act(a, {"type": "Begin"})
    return room, a, b


def test_absent_god_gets_a_character_card():
    room = GameRoom("ROOM", seed=1)
    a, b = room.join("Ann").id, room.join("Bo").id
    room.set_ready(a)
    room.set_ready(b)
    room.disconnect(b)
    assert room.game is not None
    p = room.game.state.player(b)
    assert p is not None and p.character == 0
    with pytest.raises(RoomError, match="faster"):
        room.act(a, {"type": "ChooseCharacter", "slot": 0})
    room.act(a, {"type": "ChooseCharacter", "slot": 1})
    room.act(a, {"type": "Begin"})
    assert room.game.state.phase is Phase.NIGHT


def test_room_is_capped():
    room = GameRoom("ROOM")
    for i in range(MAX_PLAYERS):
        room.join(f"P{i}")
    with pytest.raises(RoomError):
        room.join("one too many")


def test_free_seats_can_be_reclaimed():
    room, a, b = started_room()
    with pytest.raises(RoomError):
        room.join("Late")  # no new seats after the start
    with pytest.raises(RoomError):
        room.join("Imposter", b)  # seat is occupied
    room.disconnect(b)
    assert room.join("Anyone", b).id == b
    assert room.players[b].connected


def test_absent_god_locks_in_zero():
    room, a, b = started_room()
    assert room.game is not None
    room.disconnect(b)
    assert room.game.state.phase is Phase.NIGHT  # nothing to lock in yet
    room.act(a, {"type": "EndNight"})
    p = room.game.state.player(b)
    assert p is not None and p.plan == 0
    room.act(a, {"type": "Sacrifice", "amount": 1})
    assert room.game.state.phase is Phase.EVENING


def test_god_absent_at_dawn_locks_in_zero():
    room, a, b = started_room()
    assert room.game is not None
    room.act(a, {"type": "EndNight"})
    room.act(a, {"type": "Sacrifice", "amount": 0})
    room.act(b, {"type": "Sacrifice", "amount": 0})
    room.disconnect(b)  # during the evening: nothing to do yet
    room.act(a, {"type": "EndEvening"})
    room.act(a, {"type": "EndNight"})
    assert room.game.state.phase is Phase.DAY
    assert room.game.state.awaiting_plan == (a,)


def test_leader_who_leaves_hands_over():
    room, a, b = started_room()
    assert room.game is not None and room.game.state.leader_id == a
    room.disconnect(a)
    assert room.game.state.leader_id == b
    assert room.game.history[-1][0] == a  # recorded as a normal action, so replay works


@pytest.fixture
def client() -> Iterator[TestClient]:
    # As a context manager, the TestClient runs every socket on one event loop, like the
    # real server; otherwise each socket gets its own thread and broadcasts can get lost.
    with TestClient(create_app()) as c:
        yield c


def recv_until(ws: WebSocketTestSession, kind: str) -> dict[str, Any]:
    msg = ws.receive_json()
    while msg["type"] != kind:
        msg = ws.receive_json()
    return msg


def join(ws: WebSocketTestSession, name: str, player_id: str | None = None) -> str:
    ws.send_json({"type": "join_game", "name": name, "player_id": player_id})
    return str(recv_until(ws, "player_joined")["you"])


def test_two_clients_play(client: TestClient):
    room = client.post("/api/rooms").json()["room_id"]
    with (
        client.websocket_connect(f"/ws/{room}") as a,
        client.websocket_connect(f"/ws/{room}") as b,
    ):
        ida = join(a, "Ann")
        join(b, "Bo")
        b.send_json({"type": "set_difficulty", "difficulty": 9})
        assert "leader" in recv_until(b, "error")["message"]
        a.send_json({"type": "set_difficulty", "difficulty": 8})
        assert recv_until(b, "player_joined")["difficulty"] == 8
        a.send_json({"type": "ready"})
        b.send_json({"type": "ready"})
        for ws in (a, b):
            msg = recv_until(ws, "game_state")
        assert msg["view"]["phase"] == "choose" and msg["view"]["difficulty"] == 8
        for ws, slot in ((a, 0), (b, 1)):
            choose = {"type": "ChooseCharacter", "slot": slot}
            ws.send_json({"type": "player_action", "action": choose})
            recv_until(a, "game_state")
            recv_until(b, "game_state")
        a.send_json({"type": "player_action", "action": {"type": "Begin"}})
        for ws in (a, b):
            msg = recv_until(ws, "game_state")
        assert msg["view"]["phase"] == "night"
        a.send_json({"type": "player_action", "action": {"type": "EndNight"}})
        for ws in (a, b):
            msg = recv_until(ws, "game_state")
        assert {"type": "Sacrifice", "amount": 0} in msg["legal_actions"]
        a.send_json({"type": "player_action", "action": {"type": "Sacrifice", "amount": 1}})
        for ws in (a, b):
            msg = recv_until(ws, "game_state")
        seen_a = msg["view"]["players"][0]
        assert seen_a["id"] == ida and seen_a["locked_in"] and seen_a["plan"] is None
        assert "seed" not in msg["view"] and "rng_state" not in msg["view"]


def test_rejoin_takes_a_free_seat(client: TestClient):
    room = client.post("/api/rooms").json()["room_id"]
    with client.websocket_connect(f"/ws/{room}") as a:
        join(a, "Ann")
        with client.websocket_connect(f"/ws/{room}") as b:
            idb = join(b, "Bo")
            a.send_json({"type": "ready"})
            b.send_json({"type": "ready"})
            recv_until(b, "game_state")
        with client.websocket_connect(f"/ws/{room}") as c:
            info = c.receive_json()  # sent as soon as the connection opens
            assert info["type"] == "room_info" and info["v"] == 4
            assert info["started"] and not info["paused"]
            assert {"id": idb, "connected": False}.items() <= next(
                p for p in info["players"] if p["id"] == idb
            ).items()
            assert join(c, "Cy", idb) == idb
            assert recv_until(c, "game_state")["view"]["you"] == idb


def test_invalid_action_error(client: TestClient):
    room = client.post("/api/rooms").json()["room_id"]
    with client.websocket_connect(f"/ws/{room}") as a:
        assert a.receive_json()["type"] == "room_info"
        a.send_json({"type": "player_action", "action": {"type": "EndEvening"}})
        assert "join first" in a.receive_json()["message"]
        a.send_text("not json")
        assert "malformed" in a.receive_json()["message"]
    with client.websocket_connect("/ws/NOPE") as b:
        assert b.receive_json()["message"] == "no such room"


def test_theme_images_are_served(client: TestClient):
    response = client.get("/assets/events/storm.webp")
    assert response.status_code == 200 and response.content[:4] == b"RIFF"
    info = client.get("/scenario.json").json()
    assert info["id"] == "exile" and info["mode"] == "server"


def test_leader_sets_difficulty_before_the_start():
    room = GameRoom("ROOM", seed=1)
    a, b = room.join("Ann").id, room.join("Bo").id
    with pytest.raises(RoomError, match="only the leader"):
        room.set_difficulty(b, 3)
    for bad in (11, "hard", True):
        with pytest.raises(RoomError):
            room.set_difficulty(a, bad)
    room.set_difficulty(a, 7.25)
    assert room.difficulty_level == 7.2
    room.set_ready(a)
    room.set_ready(b)
    assert room.game is not None and room.game.state.difficulty == 7.2
    with pytest.raises(RoomError, match="started"):
        room.set_difficulty(a, 1)


def test_lobby_learns_where_others_should_join(monkeypatch: pytest.MonkeyPatch):
    from divine.cli.main import _public_url

    with TestClient(create_app(public_url="http://192.168.1.20:8000")) as c:
        assert c.get("/scenario.json").json()["url"] == "http://192.168.1.20:8000"
    with TestClient(create_app()) as c:
        assert c.get("/scenario.json").json()["url"] is None
    monkeypatch.setenv("DIVINE_PUBLIC_URL", "http://10.0.0.5:9000/")
    assert _public_url("0.0.0.0", 8000) == "http://10.0.0.5:9000"
    monkeypatch.delenv("DIVINE_PUBLIC_URL")
    assert _public_url("127.0.0.1", 8000) == "http://127.0.0.1:8000"


def test_installed_package_ships_the_web_client():
    from divine.server import app as server_app

    assert (server_app.WEB_DIR / "index.html").is_file()
    modules = ("main.js", "transport.js", "codec.js", "pairing.js", "host.js")
    for name in modules:
        assert (server_app.WEB_DIR / "static" / name).is_file()
    with TestClient(create_app()) as c:
        assert c.get("/").status_code == 200
        for name in modules:  # main.js imports the others
            assert c.get(f"/static/{name}").status_code == 200
