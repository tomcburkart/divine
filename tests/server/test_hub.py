"""The transport-free hub, room snapshots and the browser host (both hosting modes use them)."""

import json
import subprocess
import sys
from typing import Any

from divine.engine import Phase
from divine.scenarios import DEFAULT
from divine.server.browser_host import BrowserHost
from divine.server.hub import Close, Hub, Output, Send
from divine.server.rooms import GameRoom, RoomManager


def sent(outputs: list[Output], conn: str, kind: str | None = None) -> list[dict[str, Any]]:
    return [
        o.msg
        for o in outputs
        if isinstance(o, Send) and o.conn_id == conn and (kind is None or o.msg["type"] == kind)
    ]


def lobby(hub: Hub) -> tuple[str, str, str]:
    """Two players joined, not ready yet: (room id, Ann's id, Bo's id)."""
    room = hub.manager.create(seed=1).room_id
    hub.open("a", room)
    hub.open("b", room)
    ida = sent(hub.receive("a", {"type": "join_game", "name": "Ann"}), "a")[0]["you"]
    idb = sent(hub.receive("b", {"type": "join_game", "name": "Bo"}), "b")[0]["you"]
    return room, ida, idb


def act(hub: Hub, conn: str, action: dict[str, Any]) -> list[Output]:
    return hub.receive(conn, {"type": "player_action", "action": action})


def test_room_info_comes_first_and_unknown_rooms_close():
    hub = Hub(RoomManager())
    room = hub.manager.create().room_id
    [info] = sent(hub.open("a", room.lower()), "a")
    assert info == {
        "v": 4, "type": "room_info", "room_id": room, "started": False, "players": [],
        "difficulty": DEFAULT.settings.difficulty, "paused": False,
    }
    assert hub.open("x", "NOPE")[-1] == Close("x")
    assert "join first" in sent(hub.receive("a", {"type": "ready"}), "a")[0]["message"]
    assert "malformed" in sent(hub.receive_text("a", "{"), "a")[0]["message"]
    assert hub.receive("never-opened", {"type": "ready"}) == []


def test_lobby_to_game_reaches_every_seat():
    hub = Hub(RoomManager())
    _, ida, idb = lobby(hub)
    out = hub.receive("b", {"type": "set_difficulty", "difficulty": 3})
    assert "leader" in sent(out, "b", "error")[0]["message"]
    out = hub.receive("a", {"type": "set_difficulty", "difficulty": 8})
    assert [m["difficulty"] for m in sent(out, "b", "player_joined")] == [8]
    hub.receive("a", {"type": "ready"})
    out = hub.receive("b", {"type": "ready"})
    for conn, pid in (("a", ida), ("b", idb)):
        assert [m["type"] for m in sent(out, conn)] == ["game_started", "game_state"]
        state = sent(out, conn, "game_state")[0]
        assert state["view"]["you"] == pid and state["paused"] is False
    out = act(hub, "a", {"type": "ChooseCharacter", "slot": 0})
    assert len(sent(out, "a", "game_state")) == len(sent(out, "b", "game_state")) == 1


def test_leaving_frees_the_seat_for_a_new_connection():
    hub = Hub(RoomManager())
    room, _, idb = lobby(hub)
    hub.receive("a", {"type": "ready"})
    hub.receive("b", {"type": "ready"})
    out = hub.receive("b", {"type": "leave_game"})
    assert out[-1] == Close("b")
    assert sent(out, "a", "player_left")[0]["player_id"] == idb
    assert hub.close("b") == []  # the transport closing afterwards changes nothing
    [info] = sent(hub.open("c", room), "c")
    assert {"id": idb, "connected": False}.items() <= info["players"][1].items()
    hub.open("d", room)  # a second phone looking for a seat
    out = hub.receive("c", {"type": "join_game", "name": "Cy", "player_id": idb})
    [update] = sent(out, "d", "room_info")  # sees the seat go
    assert update["players"][1]["connected"]
    assert sent(out, "c", "player_joined")[0]["you"] == idb
    assert sent(out, "c", "game_state")[0]["view"]["you"] == idb
    out = hub.receive("a", {"type": "join_game", "name": "twice"})
    assert out == [Send("a", {"v": 4, "type": "error", "message": "unknown message type: "
                              "'join_game'"})]


def play_a_day(room: GameRoom, a: str, b: str, amount: int) -> None:
    """Both gods gather, then night falls again (drawing cards and an event)."""
    room.act(a, {"type": "EndNight"})
    room.act(a, {"type": "Sacrifice", "amount": amount})
    room.act(b, {"type": "Sacrifice", "amount": amount})
    room.act(a, {"type": "EndEvening"})


def test_a_snapshot_resumes_exactly():
    room = GameRoom("ROOM", seed=7)
    a, b = room.join("Ann").id, room.join("Bo").id
    room.set_ready(a)
    room.set_ready(b)
    room.act(a, {"type": "ChooseCharacter", "slot": 0})
    room.act(b, {"type": "ChooseCharacter", "slot": 1})
    room.act(a, {"type": "Begin"})
    play_a_day(room, a, b, 1)
    copy = GameRoom.from_dict(json.loads(json.dumps(room.to_dict())), DEFAULT)
    assert copy.paused and not any(p.connected for p in copy.players.values())
    assert copy.game is not None and room.game is not None
    assert copy.game.history == room.game.history
    copy.join("", a)
    copy.join("", b)
    copy.resume()
    for r in (room, copy):
        play_a_day(r, a, b, 0)
    assert copy.state_view(a) == room.state_view(a)
    assert copy.state_view(b) == room.state_view(b)


def test_a_restored_room_waits_for_its_players():
    room = GameRoom("ROOM", seed=7)
    a, b = room.join("Ann").id, room.join("Bo").id
    room.set_ready(a)
    room.set_ready(b)
    room.act(a, {"type": "ChooseCharacter", "slot": 0})
    room.act(b, {"type": "ChooseCharacter", "slot": 1})
    room.act(a, {"type": "Begin"})
    room.act(a, {"type": "EndNight"})  # now both owe a plan
    copy = GameRoom.from_dict(room.to_dict(), DEFAULT)
    copy.join("", a)
    assert copy.game is not None
    assert copy.game.state.awaiting_plan == (a, b)  # Bo wasn't locked in while paused
    copy.resume()  # the host decides Bo isn't coming back
    assert copy.game.state.awaiting_plan == (a,)


def test_resuming_a_lobby_drops_those_who_did_not_return():
    room = GameRoom("ROOM")
    a = room.join("Ann").id
    room.join("Bo")
    copy = GameRoom.from_dict(room.to_dict(), DEFAULT)
    copy.join("", a)
    copy.resume()
    assert list(copy.players) == [a]


def test_browser_host_speaks_json():
    host = BrowserHost("placeholder")
    room = host.create_room()
    assert json.loads(host.open("me"))[0]["msg"]["room_id"] == room
    out = json.loads(host.receive("me", json.dumps({"type": "join_game", "name": "Ann"})))
    me = out[0]["msg"]["you"]
    snap = host.snapshot()
    assert "rng_state" not in snap  # no game yet, but it is the full room
    host.receive("me", json.dumps({"type": "ready"}))
    snap = host.snapshot()
    assert "rng_state" in snap

    again = BrowserHost("placeholder")
    assert again.restore(snap) == room
    json.loads(again.open("me"))
    out = json.loads(again.receive("me", json.dumps({"type": "join_game", "player_id": me})))
    state = next(o["msg"] for o in out if o["msg"]["type"] == "game_state")
    assert state["paused"] and state["view"]["phase"] == Phase.CHOOSE.value
    out = json.loads(again.resume())
    assert any(o["msg"]["type"] == "game_state" and not o["msg"]["paused"] for o in out)
    out = json.loads(again.receive("me", json.dumps({"type": "leave_game"})))
    assert out[-1] == {"to": "me", "close": True}


def test_the_browser_side_needs_no_server_packages():
    code = (
        "import sys, divine.server.browser_host; "
        "bad = [m for m in ('fastapi', 'starlette', 'uvicorn') if m in sys.modules]; "
        "assert not bad, bad"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
