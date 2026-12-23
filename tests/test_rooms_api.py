import asyncio
import json

import pytest
from starlette.websockets import WebSocket, WebSocketDisconnect

from src.rooms import store
from src.rooms.hub import Hub, hub
from src.routers import rooms

DECK = "robots-and-rebel-01"


@pytest.fixture(autouse=True)
def saved(monkeypatch):
    """A stand-in for the database, and a clean slate for each test."""
    rows = {}

    def save(room_json):
        rows[json.loads(room_json)["code"]] = room_json

    def load(code):
        return store.Room.model_validate_json(rows[code]) if code in rows else None

    monkeypatch.setattr(store, "save_room", save)
    monkeypatch.setattr(store, "load_room", load)
    monkeypatch.setattr(store, "delete_old_rooms", lambda: None)
    hub.rooms.clear()
    monkeypatch.setattr(rooms, "GOODBYE_WAIT", 0.05)
    rooms.wrong_codes.seen.clear()
    rooms.new_rooms.seen.clear()
    return rows


def create(client):
    made = client.post("/api/rooms", json={"deck_id": DECK, "teams": ["Reds", "Blues"]})
    assert made.status_code == 200
    return made.json()["code"], made.json()["hostKey"]


def join(client, code, name, team):
    joined = client.post(f"/api/rooms/{code}/players", json={"name": name, "team_id": team})
    assert joined.status_code == 200
    return joined.json()["playerKey"]


def hello(ws, role, key=None):
    ws.send_json({"type": "hello", "role": role, "key": key})
    return until(ws, lambda room: True)


def until(ws, wanted):
    """The next snapshot that matches."""
    while True:
        message = ws.receive_json()
        if message["type"] == "room" and wanted(message["room"]):
            return message["room"]


def in_phase(phase):
    return lambda room: room["phase"] == phase


def act(ws, action, value=None):
    ws.send_json({"type": "action", "action": action, "value": value})


def test_decks_are_listed(client):
    decks = client.get("/api/rooms/decks").json()
    assert {"id", "name", "description", "questions"} == set(decks[0])
    assert DECK in [deck["id"] for deck in decks]


def test_a_question_from_buzz_to_score(client):
    code, host_key = create(client)
    al, bo = join(client, code, "Al", 0), join(client, code, "Bo", 1)
    path = f"/ws/rooms/{code.lower()}"
    with client.websocket_connect(path) as host, client.websocket_connect(path) as tv, \
            client.websocket_connect(path) as a, client.websocket_connect(path) as b:
        hello(host, "host", host_key)
        hello(tv, "tv")
        assert hello(a, "player", al)["you"]["teamId"] == 0
        hello(b, "player", bo)
        for action in ("start", "show", "open"):
            act(host, action)
        until(b, in_phase("open"))
        b.send_json({"type": "buzz"})
        assert until(tv, in_phase("buzzed"))["buzzed"] == {"name": "Bo", "teamId": 1}
        until(a, in_phase("buzzed"))
        assert until(host, in_phase("buzzed"))["answer"]
        act(host, "correct")
        shown = until(tv, in_phase("revealed"))
        assert shown["answer"] and [t["score"] for t in shown["teams"]] == [0, 1]


def test_only_the_host_can_run_the_game(client):
    code, host_key = create(client)
    al = join(client, code, "Al", 0)
    path = f"/ws/rooms/{code}"
    with client.websocket_connect(path) as a, client.websocket_connect(path) as tv:
        hello(a, "player", al)
        hello(tv, "tv")
        for ws in (a, tv):
            act(ws, "start")
            while (message := ws.receive_json())["type"] == "room":
                assert message["room"]["phase"] == "lobby"
            assert message["type"] == "error"
        tv.send_json({"type": "buzz"})
        while tv.receive_json()["type"] != "error":
            pass
    for role, key in (("host", al), ("host", None), ("player", host_key), ("player", "é"), ("boss", al)):
        with client.websocket_connect(path) as ws:
            ws.send_json({"type": "hello", "role": role, "key": key})
            assert ws.receive_json() == {"type": "closed", "reason": "refused"}
            ws.close()
        with client.websocket_connect(path) as ws:
            ws.send_json({"type": "hello", "role": role, "key": key})
            ws.receive_json()
            with pytest.raises(WebSocketDisconnect) as closed:
                ws.receive_json()
            assert closed.value.code == rooms.CLOSE_REFUSED


def test_buzz_winner_can_reload_and_server_can_restart(client, saved):
    code, host_key = create(client)
    al = join(client, code, "Al", 0)
    join(client, code, "Bo", 1)
    path = f"/ws/rooms/{code}"
    with client.websocket_connect(path) as host:
        hello(host, "host", host_key)
        with client.websocket_connect(path) as a:
            hello(a, "player", al)
            for action in ("start", "show", "open"):
                act(host, action)
            until(a, in_phase("open"))
            a.send_json({"type": "buzz"})
            until(a, in_phase("buzzed"))
        gone = until(host, lambda r: r["phase"] == "buzzed" and not r["teams"][0]["players"][0]["connected"])
        assert gone["buzzed"]["name"] == "Al"
        with client.websocket_connect(path) as a:
            again = hello(a, "player", al)
            assert again["you"] == {"name": "Al", "teamId": 0, "buzzed": True}
    hub.rooms.clear()  # the server restarts
    with client.websocket_connect(path) as a:
        assert hello(a, "player", al)["you"]["buzzed"] is True


@pytest.mark.parametrize("text", ["x" * 1001, "not json", "[]", "[" * 900])
def test_bad_messages_close_the_connection(client, text):
    code, _ = create(client)
    with client.websocket_connect(f"/ws/rooms/{code}") as tv:
        hello(tv, "tv")
        tv.send_text(text)
        with pytest.raises(WebSocketDisconnect) as closed:
            tv.receive_json()
        assert closed.value.code == rooms.CLOSE_BAD_MESSAGE


def test_ping_gets_a_pong(client):
    code, _ = create(client)
    with client.websocket_connect(f"/ws/rooms/{code}") as tv:
        hello(tv, "tv")
        tv.send_json({"type": "ping"})
        assert tv.receive_json() == {"type": "pong"}


def test_unknown_rooms_and_repeated_wrong_codes(client):
    with client.websocket_connect("/ws/rooms/ZZZZ") as ws:
        # Render can drop the close code, so the reason is also sent as a message.
        assert ws.receive_json() == {"type": "closed", "reason": "not_found"}
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == rooms.CLOSE_NOT_FOUND
    answers = [client.get("/api/rooms/ZZZZ").status_code for _ in range(21)]
    assert answers[0] == 404 and answers[-1] == 429
    # Someone else isn't affected.
    assert client.get("/api/rooms/ZZZZ", headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 404


def test_expired_room_is_gone(client):
    code, _ = create(client)
    hub.rooms[code].room.created_at -= store.ROOM_LIFETIME + 1
    assert client.get(f"/api/rooms/{code}").status_code == 404


def test_bad_setup_is_explained(client):
    refused = client.post("/api/rooms", json={"deck_id": DECK, "teams": ["Only one"]})
    assert refused.status_code == 400 and "2 to 6" in refused.json()["detail"]
    code, _ = create(client)
    refused = client.post(f"/api/rooms/{code}/players", json={"name": " ", "team_id": 0})
    assert refused.status_code == 400


async def _load_together(saved_room):
    import asyncio
    fresh = Hub()
    return await asyncio.gather(*(fresh.get(saved_room) for _ in range(10)))


def test_everyone_reconnecting_after_a_restart_shares_one_room(client):
    import asyncio
    code, _ = create(client)
    join(client, code, "Al", 0)
    found = asyncio.run(_load_together(code))
    assert found[0] is not None and all(live is found[0] for live in found)


def socket_that_hangs_up(*messages):
    """A screen that sends its messages and goes, so closing it fails as it does on the live server."""
    incoming = [{"type": "websocket.connect"}]
    incoming += [{"type": "websocket.receive", "text": json.dumps(m)} for m in messages]
    incoming.append({"type": "websocket.disconnect", "code": 1006})
    closes = []

    async def receive():
        return incoming.pop(0)

    async def send(message):
        if message["type"] == "websocket.close":
            closes.append(message["code"])
            raise OSError("client disconnected")

    scope = {"type": "websocket", "path": "/", "headers": [], "client": ("127.0.0.1", 1)}
    return WebSocket(scope, receive, send), closes


def test_screen_that_hangs_up_is_tidied_away_quietly(client):
    code, _ = create(client)
    websocket, closes = socket_that_hangs_up({"type": "hello", "role": "tv"})
    asyncio.run(rooms.room_socket(websocket, code))
    assert closes == [rooms.CLOSE_BAD_MESSAGE]
    assert not hub.rooms[code].screens


def test_turned_away_screen_can_hang_up_first(client):
    websocket, closes = socket_that_hangs_up()
    asyncio.run(rooms.room_socket(websocket, "ZZZZ"))
    assert closes == [rooms.CLOSE_NOT_FOUND]
