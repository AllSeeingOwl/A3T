import asyncio
import logging

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import api.db
from api.models import RoomDB
from src.rooms import store
from src.rooms.game import Room
from src.rooms.hub import Hub

DECK = "unbroken-chain-01"


@pytest.fixture
def database(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/rooms.db")
    RoomDB.__table__.create(engine)
    monkeypatch.setattr(api.db, "SessionLocal", sessionmaker(bind=engine))


def test_saved_room_comes_back_the_same(database):
    room = Room.create(DECK, ["Reds", "Blues"])
    store.save_room(room.model_dump_json())
    room.join("Zoë 🦉", 1)
    store.save_room(room.model_dump_json())
    assert store.load_room(room.code).model_dump() == room.model_dump()
    assert store.load_room("ZZZZ") is None


def test_old_rooms_are_not_loaded_and_get_deleted(database):
    old, new = Room.create(DECK, ["Reds", "Blues"]), Room.create(DECK, ["Reds", "Blues"])
    old.created_at -= store.ROOM_LIFETIME + 1
    for room in (old, new):
        store.save_room(room.model_dump_json())
    assert store.load_room(old.code) is None
    store.delete_old_rooms()
    with api.db.SessionLocal() as db:
        assert [row.code for row in db.query(RoomDB)] == [new.code]


def test_game_plays_on_without_a_database(monkeypatch, caplog):
    def down(*args):
        raise OSError("database is down")

    monkeypatch.setattr(store, "save_room", down)
    monkeypatch.setattr(store, "load_room", down)

    async def play():
        hub = Hub()
        live = await hub.create(DECK, ["Reds", "Blues"])
        await live._saver
        assert await hub.get(live.room.code) is live
        assert await hub.get("ZZZZ") is None

    with caplog.at_level(logging.WARNING):
        asyncio.run(play())
    assert "playing on from memory" in caplog.text
