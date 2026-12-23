"""Phones-and-TV games: setting up, joining, and the live connection each screen keeps."""
import asyncio
import json
import logging
import secrets
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from src.rooms import store
from src.rooms.decks import load_decks
from src.rooms.game import CODE_ALPHABET, CODE_LENGTH, RoomError
from src.rooms.hub import LiveRoom, Screen, hub

logger = logging.getLogger("a3t_rooms")

router = APIRouter(prefix="/api/rooms", tags=["rooms"])
ws_router = APIRouter(tags=["websockets"])

MAX_MESSAGE = 1000  # characters
HELLO_WAIT = 10  # seconds
SILENCE_LIMIT = 90  # seconds; screens ping every 20
GOODBYE_WAIT = 5  # seconds for a screen to read why it was turned away
NOT_FOUND = "That game wasn't found. It may have ended."

# Close codes the website understands.
CLOSE_NOT_FOUND = 4404
CLOSE_REFUSED = 4403
CLOSE_BAD_MESSAGE = 4400


async def turn_away(websocket: WebSocket, reason: str, code: int) -> None:
    """
    Say why, then close. The hosting network can lose the close code, so the
    reason goes as a message first and the screen gets a moment to hang up.
    """
    try:
        await websocket.send_json({"type": "closed", "reason": reason})
        await asyncio.wait_for(websocket.receive_text(), GOODBYE_WAIT)
    except (WebSocketDisconnect, asyncio.TimeoutError, RuntimeError, KeyError):
        pass
    try:
        await websocket.close(code)
    except (RuntimeError, WebSocketDisconnect):
        pass  # already closed


class Limiter:
    """Allows each address a number of tries per window. Kept in memory."""

    def __init__(self, tries: int, window: int):
        self.tries = tries
        self.window = window
        self.seen: Dict[str, List[float]] = {}

    def _recent(self, address: str) -> List[float]:
        oldest = time.monotonic() - self.window
        return [t for t in self.seen.get(address, []) if t > oldest]

    def blocked(self, address: str) -> bool:
        return len(self._recent(address)) >= self.tries

    def count(self, address: str) -> None:
        if len(self.seen) > 5000:
            self.seen = {a: self._recent(a) for a in self.seen if self._recent(a)}
        self.seen[address] = self._recent(address) + [time.monotonic()]


wrong_codes = Limiter(tries=20, window=60)
new_rooms = Limiter(tries=20, window=3600)


def address_of(connection: Any) -> str:
    # Render puts the visitor's address first; without it everyone would share one limit.
    forwarded = connection.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (connection.client.host if connection.client else "unknown")


async def find_room(code: str, address: str) -> Optional[LiveRoom]:
    if wrong_codes.blocked(address):
        raise HTTPException(status_code=429, detail="Too many wrong codes. Wait a minute and try again.")
    code = code.upper()
    looks_right = len(code) == CODE_LENGTH and set(code) <= set(CODE_ALPHABET)
    live = await hub.get(code) if looks_right else None
    if live is None:
        wrong_codes.count(address)
    return live


async def room_or_404(code: str, request: Request) -> LiveRoom:
    live = await find_room(code, address_of(request))
    if live is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return live


class CreateRoomRequest(BaseModel):
    deck_id: str
    teams: List[str]


class JoinRoomRequest(BaseModel):
    name: str
    team_id: int


def delete_old_rooms() -> None:
    try:
        store.delete_old_rooms()
    except Exception as e:
        logger.warning("Old rooms not deleted: %s", type(e).__name__)


@router.get("/decks")
async def list_decks():
    return [{"id": deck["deckId"], "name": deck["deckName"], "description": deck["deckDescription"],
             "questions": sum(len(card["questions"]) for card in deck["cards"])}
            for deck in load_decks().values()]


@router.post("")
async def create_room(payload: CreateRoomRequest, request: Request, background: BackgroundTasks):
    address = address_of(request)
    if new_rooms.blocked(address):
        raise HTTPException(status_code=429, detail="Too many new games. Try again later.")
    try:
        live = await hub.create(payload.deck_id, payload.teams)
    except RoomError as e:
        raise HTTPException(status_code=400, detail=str(e))
    new_rooms.count(address)
    background.add_task(delete_old_rooms)
    return {"code": live.room.code, "hostKey": live.room.host_key}


@router.get("/{code}")
async def get_room(code: str, request: Request):
    """What someone needs to pick a team."""
    room = (await room_or_404(code, request)).room
    return {"code": room.code, "phase": room.phase,
            "teams": [{"id": team.id, "name": team.name} for team in room.teams]}


@router.post("/{code}/players")
async def join_room(code: str, payload: JoinRoomRequest, request: Request):
    live = await room_or_404(code, request)
    try:
        player = live.room.join(payload.name, payload.team_id)
    except RoomError as e:
        raise HTTPException(status_code=400, detail=str(e))
    live.refresh()
    live.save()
    return {"playerKey": player.key}


def screen_from_hello(live: LiveRoom, websocket: WebSocket, hello: Any) -> Optional[Screen]:
    if not isinstance(hello, dict) or hello.get("type") != "hello":
        return None
    role = hello.get("role")
    if role == "tv":
        return Screen(websocket, "tv")
    key = hello.get("key")
    if not isinstance(key, str) or not key.isascii():
        return None
    if role == "host" and secrets.compare_digest(key, live.room.host_key):
        return Screen(websocket, "host")
    if role == "player":
        for player in live.room.players:
            if secrets.compare_digest(key, player.key):
                return Screen(websocket, "player", player.id)
    return None


def handle(live: LiveRoom, screen: Screen, message: Dict[str, Any]) -> None:
    kind = message.get("type")
    room = live.room
    if kind == "ping":
        screen.send({"type": "pong"})
        return
    if kind == "action" and screen.role == "host":
        room.host_action(message.get("action"), message.get("value"))
    elif kind == "buzz" and screen.player_id:
        if not room.buzz(screen.player_id):
            return
    elif kind == "guess" and screen.player_id:
        room.guess(screen.player_id, message.get("value"))
    elif kind == "team" and screen.player_id:
        room.move_team(screen.player_id, message.get("teamId"))
    else:
        raise RoomError("That isn't allowed from this screen.")
    live.refresh()
    live.save()


async def read(websocket: WebSocket, timeout: float) -> Any:
    text = await asyncio.wait_for(websocket.receive_text(), timeout)
    if len(text) > MAX_MESSAGE:
        raise ValueError("Message too long")
    return json.loads(text)


@ws_router.websocket("/ws/rooms/{code}")
async def room_socket(websocket: WebSocket, code: str):
    await websocket.accept()
    try:
        live = await find_room(code, address_of(websocket))
    except HTTPException:
        live = None
    if live is None:
        await turn_away(websocket, "not_found", CLOSE_NOT_FOUND)
        return

    screen = None
    writer = None
    close_code = CLOSE_BAD_MESSAGE
    try:
        screen = screen_from_hello(live, websocket, await read(websocket, HELLO_WAIT))
        if screen is None:
            await turn_away(websocket, "refused", CLOSE_REFUSED)
            return
        live.add(screen)
        writer = asyncio.create_task(screen.write(live))
        while True:
            message = await read(websocket, SILENCE_LIMIT)
            if not isinstance(message, dict):
                raise ValueError("Not a message")
            try:
                handle(live, screen, message)
            except RoomError as e:
                screen.send({"type": "error", "message": str(e)})
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError, KeyError, RecursionError, RoomError):
        pass
    finally:
        if writer:
            writer.cancel()
        if screen:
            live.remove(screen)
        try:
            await websocket.close(close_code)
        except (RuntimeError, WebSocketDisconnect):
            pass  # already closed
