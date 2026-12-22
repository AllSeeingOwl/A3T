# Phones and TV Implementation Plan

> **For agentic workers:** use superpowers:executing-plans to work through this task by task.

**Goal:** Play A3T with a TV, a host's phone and everyone else's phones as buzzers.

**Architecture:** The FastAPI server holds each room and applies every rule in a pure `Room` class.
Screens connect by WebSocket and receive a full snapshot, built for their role, after each change.
The website picks a screen from its address.

**Tech Stack:** FastAPI, Pydantic, SQLAlchemy/Alembic, pytest; React, Tailwind, Vitest, `qrcode.react`.

**Spec:** `docs/superpowers/specs/2026-12-22-phone-buzzers-design.md`

## Global Constraints

- An unrevealed answer goes only into the host's snapshot. Accepted variants never leave it.
- First buzz the server receives wins. Answer timer: 5 seconds, a guide only.
- 2 to 6 teams, 30 players a room, names up to 20 characters.
- Codes: 4 characters from `BCDFGHJKMNPQRSTVWXYZ23456789`. Rooms expire after 24 hours.
- Keys travel in message bodies, never in an address.
- `/api/games` and the one-screen game keep their behaviour.

## Review Focus

- Host double-taps "Next" or "Wrong": the second tap does nothing (Task 1).
- A team has no players: it neither holds up a reveal nor gets a list question (Task 1).
- A tie-break guess of NaN, infinity or a huge number: refused, no crash (Task 1).
- The buzz winner's phone reloads: they return still "first" (Task 2).
- A phone reopens an expired room: told the game has ended, not left loading (Tasks 2 and 4).

### Task 1: Rules
Files: create `src/rooms/__init__.py`, `src/rooms/decks.py`, `src/rooms/game.py`; test `tests/test_room_game.py`.
Produces `load_decks() -> dict[str, dict]`, `Room.create(deck_id, team_names)`,
`room.join(name, team_id) -> Player`, `room.host_action(action, value=None)`,
`room.buzz(player_id) -> bool`, `room.move_team(player_id, team_id)`, `room.guess(player_id, value)`,
`room.view(role, player_id=None, connected=()) -> dict`, and `RoomError`.
Phases: `lobby, ready, question, open, buzzed, revealed, list, list_revealed, tie_guess, finished`.
- [x] Failing tests: early buzz ignored; first buzz wins; wrong locks the team and reopens; all
  missed reveals; list rotation and missing-items steal; undo; tie-break and equal distance; every
  phase's TV and player view lacks the answer until revealed; the Review Focus lines above.
- [x] Implement, run `pytest tests/test_room_game.py`, commit.

### Task 2: Connections
Files: create `src/rooms/hub.py`, `src/routers/rooms.py`; modify `api/app.py`, `requirements.txt`;
test `tests/test_rooms_api.py`.
Produces `GET /api/rooms/decks`, `POST /api/rooms`, `GET /api/rooms/{code}`,
`POST /api/rooms/{code}/players`, `WS /ws/rooms/{code}` (first message `hello` with role and key).
Each connection has its own writer that always sends the newest snapshot, so one slow phone can't
delay or reorder the rest.
- [x] Failing tests: full flow over sockets; wrong key refused; player can't send host actions;
  reconnect keeps the buzz; oversized message closes; repeated wrong codes give 429; unknown room.
- [x] Implement, run, commit.

### Task 3: Surviving a restart
Files: create `src/rooms/store.py`, `alembic/versions/004_rooms_table.py`; modify `api/models.py`,
`src/rooms/hub.py`; test `tests/test_room_store.py`.
Produces `save_room(room)`, `load_room(code) -> Room | None`, `delete_old_rooms()`.
- [x] Failing tests: saved room comes back the same; expired room doesn't; database down is survived.
- [x] Implement, run the migration against Postgres if available, commit.

### Task 4: Screens
Files: create `src/phones/{types,api,useRoom,PhonesApp,StartScreen,HostScreen,TvScreen,PlayerScreen}`
and `src/phones/phones.test.tsx`; modify `src/App.tsx`, `src/components/LobbyHub.tsx`,
`index.html` (allow the server's address), `src/vite-env.d.ts`, `package.json`.
Addresses: `?play`, `?host=CODE`, `?tv=CODE`, `?join=CODE`.
- [x] Failing tests: buzzer label and disabled state per phase; host sees the answer; TV shows it only
  once revealed; address picks the screen; expired room message.
- [x] Implement, run vitest, lint, typecheck and build, commit.

### Task 5: Prove it and document it
- [x] Browser run: TV, host and three phones play a full deck, one phone reloads mid-question, server
  restarts mid-game. Look at screenshots of each screen.
- [x] Update `README.md`, `docs/API.md` and `docs/Rules-Reference.md`. Run every suite. Commit, push.
