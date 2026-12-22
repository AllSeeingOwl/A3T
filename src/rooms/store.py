"""Saves rooms to the database, so a server restart doesn't end a game."""
import time
from typing import Optional

from src.rooms.game import Room

ROOM_LIFETIME = 24 * 60 * 60  # seconds


def is_expired(room: Room) -> bool:
    return time.time() - room.created_at > ROOM_LIFETIME


def save_room(room_json: str) -> None:
    from api.db import SessionLocal
    from api.models import RoomDB

    room = Room.model_validate_json(room_json)
    with SessionLocal() as db:
        db.merge(RoomDB(code=room.code, created_at=room.created_at,
                        state=room.model_dump(mode="json")))
        db.commit()


def load_room(code: str) -> Optional[Room]:
    from api.db import SessionLocal
    from api.models import RoomDB

    with SessionLocal() as db:
        row = db.get(RoomDB, code)
        room = Room.model_validate(row.state) if row else None
    return room if room and not is_expired(room) else None


def delete_old_rooms() -> None:
    from api.db import SessionLocal
    from api.models import RoomDB

    with SessionLocal() as db:
        db.query(RoomDB).filter(RoomDB.created_at < time.time() - ROOM_LIFETIME).delete()
        db.commit()
