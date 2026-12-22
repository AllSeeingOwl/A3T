"""
Keeps every room in play and the screens connected to it.

Each connection has its own writer, which always sends the newest snapshot.
One slow phone therefore can't hold up the others or receive old news late.
"""
import asyncio
import logging
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket, WebSocketDisconnect

from src.rooms import store
from src.rooms.game import Room, RoomError

logger = logging.getLogger("a3t_rooms")

MAX_SCREENS = 60  # per room
DATABASE_WAIT = 10  # seconds


class Screen:
    """One connected TV or phone."""

    def __init__(self, websocket: WebSocket, role: str, player_id: Optional[str] = None):
        self.websocket = websocket
        self.role = role
        self.player_id = player_id
        self._changed = asyncio.Event()
        self._messages: List[Dict[str, Any]] = []

    def refresh(self) -> None:
        self._changed.set()

    def send(self, message: Dict[str, Any]) -> None:
        if len(self._messages) < 20:
            self._messages.append(message)
        self._changed.set()

    async def write(self, live: "LiveRoom") -> None:
        try:
            await self._write(live)
        except (RuntimeError, WebSocketDisconnect):
            pass  # the screen has gone; its reader tidies up

    async def _write(self, live: "LiveRoom") -> None:
        last_view = None
        while True:
            await self._changed.wait()
            self._changed.clear()
            messages, self._messages = self._messages, []
            for message in messages:
                await self.websocket.send_json(message)
            view = live.room.view(self.role, self.player_id, live.connected_players())
            if view != last_view:
                await self.websocket.send_json({"type": "room", "room": view})
                last_view = view


class LiveRoom:
    def __init__(self, room: Room):
        self.room = room
        self.screens: Set[Screen] = set()
        self._unsaved = False
        self._saver: Optional[asyncio.Task] = None

    def connected_players(self) -> Set[str]:
        return {screen.player_id for screen in self.screens if screen.player_id}

    def add(self, screen: Screen) -> None:
        if len(self.screens) >= MAX_SCREENS:
            raise RoomError("Too many screens are connected to this game.")
        self.screens.add(screen)
        self.refresh()

    def remove(self, screen: Screen) -> None:
        self.screens.discard(screen)
        self.refresh()

    def refresh(self) -> None:
        for screen in self.screens:
            screen.refresh()

    def save(self) -> None:
        """Save in the background. One save runs at a time, so the newest is always last."""
        self._unsaved = True
        if self._saver is None or self._saver.done():
            self._saver = asyncio.create_task(self._save())

    async def _save(self) -> None:
        while self._unsaved:
            self._unsaved = False
            try:
                await asyncio.to_thread(store.save_room, self.room.model_dump_json())
            except Exception as e:
                logger.warning("Room not saved, playing on from memory: %s", type(e).__name__)


class Hub:
    def __init__(self) -> None:
        self.rooms: Dict[str, LiveRoom] = {}
        self._loading: Dict[str, "asyncio.Task[Optional[Room]]"] = {}

    async def create(self, deck_id: str, team_names: List[str]) -> LiveRoom:
        self._forget_old_rooms()
        room = Room.create(deck_id, team_names)
        while await self.get(room.code):
            room = Room.create(deck_id, team_names)
        live = self.rooms[room.code] = LiveRoom(room)
        live.save()
        return live

    async def get(self, code: str) -> Optional[LiveRoom]:
        """Find a room, bringing it back from the database after a restart."""
        code = code.upper()
        live = self.rooms.get(code)
        if live:
            if not store.is_expired(live.room):
                return live
            if not live.screens:
                del self.rooms[code]
            return None
        # Phones all reconnect at once after a restart: they must share one load,
        # or each would get its own copy of the room.
        task = self._loading.get(code)
        if task is None:
            task = self._loading[code] = asyncio.create_task(self._load(code))
            task.add_done_callback(lambda _: self._loading.pop(code, None))
        room = await asyncio.shield(task)
        if room is None:
            return None
        return self.rooms.setdefault(code, LiveRoom(room))

    async def _load(self, code: str) -> Optional[Room]:
        try:
            return await asyncio.wait_for(asyncio.to_thread(store.load_room, code), DATABASE_WAIT)
        except Exception as e:
            logger.warning("Couldn't look for a saved room: %s", type(e).__name__)
            return None

    def _forget_old_rooms(self) -> None:
        for code, live in list(self.rooms.items()):
            if store.is_expired(live.room) and not live.screens:
                del self.rooms[code]


hub = Hub()
