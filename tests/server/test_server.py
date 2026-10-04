from fastapi.testclient import TestClient

from ravine_like.server.app import create_app


def test_two_clients_play():
    client = TestClient(create_app())
    room = client.post("/api/rooms").json()["room_id"]
    with (
        client.websocket_connect(f"/ws/{room}") as a,
        client.websocket_connect(f"/ws/{room}") as b,
    ):
        a.send_json({"type": "join_game", "name": "Ann"})
        ida = a.receive_json()["you"]
        a.receive_json()
        b.send_json({"type": "join_game", "name": "Bo"})
        idb = b.receive_json()["you"]
        b.receive_json()
        a.receive_json()  # broadcast of b joining
        a.send_json({"type": "ready"})
        a.receive_json()
        b.receive_json()
        b.send_json({"type": "ready"})
        # drain until game_state
        for ws in (a, b):
            msg = ws.receive_json()
            while msg["type"] != "game_state":
                msg = ws.receive_json()
        a.send_json({"type": "player_action", "action": {"type": "Rest"}})
        for ws in (a, b):
            msg = ws.receive_json()
            assert msg["type"] == "game_state"
            assert msg["state"]["players"][0]["id"] == ida
            assert msg["state"]["current_player_id"] == idb


def test_invalid_action_error():
    client = TestClient(create_app())
    room = client.post("/api/rooms").json()["room_id"]
    with client.websocket_connect(f"/ws/{room}") as a:
        a.send_json({"type": "player_action", "action": {"type": "Rest"}})
        assert a.receive_json()["type"] == "error"
