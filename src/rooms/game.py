"""
The rules for a game played with a TV, a host's phone and phones as buzzers.

A Room holds one game. It knows nothing about connections or storage: methods
change it, and view() says what each kind of screen is allowed to see.
"""
import math
import secrets
import time
from typing import Any, ClassVar, Collection, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from src.rooms.decks import load_decks

# No vowels, so codes can't spell anything, and no characters that look alike.
CODE_ALPHABET = "BCDFGHJKMNPQRSTVWXYZ23456789"
CODE_LENGTH = 4
MAX_TEAMS = 6
MAX_PLAYERS = 30
MAX_NAME = 20
ANSWER_SECONDS = 5
RED_CARDS = {"CATEGORY_VIOLATIONS", "MEDIUM_VIOLATIONS", "CANON_VIOLATIONS",
             "GAMEPLAY_VIOLATIONS", "REFEREE_TOOLS"}

# What "undo" puts back. Players aren't included, so nobody who joined is lost.
UNDO_FIELDS = ("phase", "locked", "buzzed", "list_team", "list_tried", "list_found")

Phase = Literal["lobby", "ready", "question", "open", "buzzed", "revealed",
                "list", "list_revealed", "tie_guess", "finished"]


class RoomError(ValueError):
    """Something a screen asked for that the rules don't allow."""


class Team(BaseModel):
    id: int
    name: str
    score: int = 0


class Player(BaseModel):
    id: str
    key: str
    name: str
    team_id: int


def clean_name(name: Any, what: str) -> str:
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if not name:
        raise RoomError(f"Enter a {what} name.")
    if len(name) > MAX_NAME:
        raise RoomError(f"A {what} name can be up to {MAX_NAME} characters.")
    return name


def clean_number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RoomError("Enter a number.")
    try:
        number = float(value)
    except OverflowError:
        number = math.inf
    if not math.isfinite(number) or abs(number) > 1e15:
        raise RoomError("Enter a smaller number.")
    return number


class Room(BaseModel):
    code: str
    host_key: str
    created_at: float
    deck_id: str
    teams: List[Team]
    players: List[Player] = Field(default_factory=list)
    phase: Phase = "lobby"
    card: int = 0
    step: int = 0
    locked: List[int] = Field(default_factory=list)
    buzzed: Optional[str] = None
    answer_by: Optional[float] = None
    lists_played: int = 0
    list_team: Optional[int] = None
    list_tried: List[int] = Field(default_factory=list)
    list_found: List[int] = Field(default_factory=list)
    red_card: Optional[str] = None
    tied: List[int] = Field(default_factory=list)
    guesses: Dict[int, float] = Field(default_factory=dict)
    tie_result: Optional[Dict[str, Any]] = None
    winner: Optional[int] = None
    undo_state: Optional[Dict[str, Any]] = None

    @classmethod
    def create(cls, deck_id: str, team_names: List[str]) -> "Room":
        if deck_id not in load_decks():
            raise RoomError("That deck doesn't exist.")
        if not 2 <= len(team_names) <= MAX_TEAMS:
            raise RoomError(f"A game needs 2 to {MAX_TEAMS} teams.")
        names = [clean_name(name, "team") for name in team_names]
        if len({name.casefold() for name in names}) < len(names):
            raise RoomError("Each team needs a different name.")
        return cls(
            code="".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH)),
            host_key=secrets.token_urlsafe(24),
            created_at=time.time(),
            deck_id=deck_id,
            teams=[Team(id=n, name=name) for n, name in enumerate(names)],
        )

    # --- Players -----------------------------------------------------------

    def join(self, name: Any, team_id: Any) -> Player:
        if self.phase == "finished":
            raise RoomError("This game has finished.")
        if len(self.players) >= MAX_PLAYERS:
            raise RoomError("This game is full.")
        player = Player(id=secrets.token_hex(8), key=secrets.token_urlsafe(24),
                        name=clean_name(name, "player"), team_id=self._team_id(team_id))
        self.players.append(player)
        return player

    def move_team(self, player_id: str, team_id: Any) -> None:
        if self.phase != "lobby":
            raise RoomError("Teams can't change once the game has started.")
        self.player(player_id).team_id = self._team_id(team_id)

    def player(self, player_id: Optional[str]) -> Player:
        for player in self.players:
            if player.id == player_id:
                return player
        raise RoomError("Player not found.")

    def _team_id(self, team_id: Any) -> int:
        if type(team_id) is not int or not 0 <= team_id < len(self.teams):
            raise RoomError("Pick a team.")
        return team_id

    def buzz(self, player_id: str) -> bool:
        """True if this buzz won. Early, late and locked-out buzzes do nothing."""
        player = self.player(player_id)
        if self.phase != "open" or player.team_id in self.locked:
            return False
        self.phase = "buzzed"
        self.buzzed = player.id
        self.answer_by = time.time() + ANSWER_SECONDS
        return True

    def guess(self, player_id: str, value: Any) -> None:
        team_id = self.player(player_id).team_id
        if self.phase != "tie_guess" or team_id not in self.tied:
            raise RoomError("Your team isn't in a tie-break.")
        self.guesses[team_id] = clean_number(value)

    # --- The deck ----------------------------------------------------------

    def deck(self) -> Dict[str, Any]:
        return load_decks()[self.deck_id]

    def question(self) -> Dict[str, Any]:
        return self.deck()["cards"][self.card]["questions"][self.step]

    def list_question(self) -> Dict[str, Any]:
        return self.deck()["cards"][self.card]["listQuestion"]

    def _previous_question(self) -> Optional[Dict[str, Any]]:
        """The question whose answer this one picks up. Lists are skipped."""
        cards = self.deck()["cards"]
        if self.step > 0:
            return cards[self.card]["questions"][self.step - 1]
        return cards[self.card - 1]["questions"][-1] if self.card > 0 else None

    def _teams_playing(self) -> List[int]:
        with_players = {player.team_id for player in self.players}
        return [team.id for team in self.teams if team.id in with_players]

    # --- What the host can do ----------------------------------------------

    def host_action(self, action: Any, value: Any = None) -> None:
        handler = self.HOST_ACTIONS.get(action) if isinstance(action, str) else None
        if handler is None:
            raise RoomError("Unknown action.")
        phases, method, takes_value = handler
        if phases and self.phase not in phases:
            raise RoomError("That can't be done right now.")
        if takes_value:
            getattr(self, method)(value)
        else:
            getattr(self, method)()

    def _remember(self) -> None:
        state = self.model_dump(include=set(UNDO_FIELDS))
        state["scores"] = [team.score for team in self.teams]
        self.undo_state = state

    def _start(self) -> None:
        if len(self._teams_playing()) < 2:
            raise RoomError("At least two teams need a player.")
        self.phase = "ready"

    def _show(self) -> None:
        self.phase = "question"

    def _open(self) -> None:
        self.phase = "open"

    def _correct(self) -> None:
        self._remember()
        self.teams[self.player(self.buzzed).team_id].score += self.question()["points"]
        self.phase = "revealed"

    def _wrong(self) -> None:
        self._remember()
        self.locked.append(self.player(self.buzzed).team_id)
        self.buzzed = None
        self.answer_by = None
        everyone_missed = set(self._teams_playing()) <= set(self.locked)
        self.phase = "revealed" if everyone_missed else "open"

    def _reveal(self) -> None:
        self._remember()
        self.buzzed = None
        self.answer_by = None
        self.phase = "revealed"

    def _next(self) -> None:
        after_list = self.phase == "list_revealed"
        self.undo_state = None
        self.locked = []
        self.buzzed = None
        self.answer_by = None
        cards = self.deck()["cards"]
        if not after_list and self.step + 1 < len(cards[self.card]["questions"]):
            self.step += 1
            self.phase = "ready"
        elif not after_list and self.list_question()["enabled"]:
            self._start_list()
        elif self.card + 1 < len(cards):
            self.card += 1
            self.step = 0
            self.phase = "ready"
        else:
            self._end()

    def _start_list(self) -> None:
        playing = self._teams_playing()
        self.list_team = playing[self.lists_played % len(playing)]
        self.lists_played += 1
        self.list_tried = []
        self.list_found = []
        self.phase = "list"

    def _toggle_item(self, index: Any) -> None:
        listed = self.list_question()
        if type(index) is not int or not 0 <= index < len(listed["correctItems"]):
            raise RoomError("That item isn't on the list.")
        if index in self.list_found:
            self.list_found.remove(index)
            return
        if len(self.list_found) + 1 >= listed["requiredToPass"]:
            self._remember()
            self.teams[self.list_team].score += listed["points"]
            self.phase = "list_revealed"
        self.list_found.append(index)

    def _list_failed(self) -> None:
        self._remember()
        self.list_tried.append(self.list_team)
        playing = self._teams_playing()
        start = playing.index(self.list_team)
        waiting = [t for t in playing[start + 1:] + playing[:start] if t not in self.list_tried]
        if waiting:
            self.list_team = waiting[0]
        else:
            self.phase = "list_revealed"

    def _undo(self) -> None:
        if not self.undo_state:
            raise RoomError("There's nothing to undo.")
        state = self.undo_state
        for field in UNDO_FIELDS:
            setattr(self, field, state[field])
        for team, score in zip(self.teams, state["scores"]):
            team.score = score
        self.answer_by = None
        self.undo_state = None

    def _show_red_card(self, card: Any) -> None:
        if card is not None and (not isinstance(card, str) or card not in RED_CARDS):
            raise RoomError("Unknown Red Card.")
        self.red_card = card

    def _end(self) -> None:
        self.undo_state = None
        self.red_card = None
        self.answer_by = None
        self.phase = "finished"
        playing = self._teams_playing()
        best = max((self.teams[t].score for t in playing), default=0)
        leaders = [t for t in playing if self.teams[t].score == best]
        self.winner = leaders[0] if len(leaders) == 1 else None
        self.tied = leaders if len(leaders) > 1 else []

    def _tie_start(self) -> None:
        if not self.tied:
            raise RoomError("There's no tie to break.")
        self.guesses = {}
        self.tie_result = None
        self.phase = "tie_guess"

    def _tie_answer(self, value: Any) -> None:
        answer = clean_number(value)
        if not self.guesses:
            raise RoomError("Nobody has guessed yet.")
        distance = {team: abs(guess - answer) for team, guess in self.guesses.items()}
        closest = [t for t in self.tied if t in distance and distance[t] == min(distance.values())]
        self.tie_result = {"answer": answer, "guesses": [
            {"teamId": team, "guess": guess} for team, guess in self.guesses.items()]}
        self.guesses = {}
        if len(closest) == 1:
            self.winner = closest[0]
            self.tied = []
            self.phase = "finished"
        else:
            self.tied = closest

    # action: (phases it's allowed in, or None for any; method; takes a value)
    HOST_ACTIONS: ClassVar[Dict[str, tuple]] = {
        "start": (("lobby",), "_start", False),
        "show": (("ready",), "_show", False),
        "open": (("question",), "_open", False),
        "correct": (("buzzed",), "_correct", False),
        "wrong": (("buzzed",), "_wrong", False),
        "reveal": (("question", "open", "buzzed"), "_reveal", False),
        "next": (("revealed", "list_revealed"), "_next", False),
        "toggle_item": (("list",), "_toggle_item", True),
        "list_failed": (("list",), "_list_failed", False),
        "undo": (None, "_undo", False),
        "red_card": (None, "_show_red_card", True),
        "end": (("ready", "question", "open", "buzzed", "revealed", "list", "list_revealed"),
                "_end", False),
        "tie_start": (("finished",), "_tie_start", False),
        "tie_answer": (("tie_guess",), "_tie_answer", True),
    }

    # --- What each screen sees ---------------------------------------------

    def view(self, role: str, player_id: Optional[str] = None,
             connected: Collection[str] = ()) -> Dict[str, Any]:
        """
        Everything one screen may show. Only the host's view has an answer
        before it is revealed.
        """
        host = role == "host"
        view: Dict[str, Any] = {
            "code": self.code,
            "role": role,
            "phase": self.phase,
            "deckName": self.deck()["deckName"],
            "teams": [{
                "id": team.id,
                "name": team.name,
                "score": team.score,
                "locked": team.id in self.locked,
                "players": [{"name": p.name, "connected": p.id in connected}
                            for p in self.players if p.team_id == team.id],
            } for team in self.teams],
            "question": None,
            "lastAnswer": None,
            "answer": None,
            "buzzed": None,
            "answerMsLeft": None,
            "list": None,
            "redCard": self.red_card,
            "tiedTeamIds": self.tied,
            "winnerTeamId": self.winner,
            "tie": None,
        }
        if self.phase in ("ready", "question", "open", "buzzed", "revealed"):
            self._add_question(view, host)
        if self.phase in ("list", "list_revealed"):
            self._add_list(view, host)
        if self.phase == "tie_guess" or self.tie_result:
            view["tie"] = {"guessedTeamIds": list(self.guesses), "result": self.tie_result}
        if host:
            view["canUndo"] = self.undo_state is not None
        if role == "player":
            player = self.player(player_id)
            view["you"] = {"name": player.name, "teamId": player.team_id,
                           "buzzed": self.buzzed == player.id}
        return view

    def _add_question(self, view: Dict[str, Any], host: bool) -> None:
        question = self.question()
        cards = self.deck()["cards"]
        shown = host or self.phase != "ready"
        previous = self._previous_question()
        link = question.get("link")
        view["question"] = {
            "number": sum(len(card["questions"]) for card in cards[:self.card]) + self.step + 1,
            "total": sum(len(card["questions"]) for card in cards),
            "category": question["category"],
            "points": question["points"],
            "text": question["questionText"] if shown else None,
            "link": link if shown and previous else None,
        }
        if previous:
            view["lastAnswer"] = {
                "text": previous["answer"],
                "link": (question.get("linkFrom") or link) if shown else None,
            }
        if host or self.phase == "revealed":
            view["answer"] = question["answer"]
        if host:
            view["variants"] = question["acceptedVariants"]
        if self.buzzed:
            player = self.player(self.buzzed)
            view["buzzed"] = {"name": player.name, "teamId": player.team_id}
        if self.phase == "buzzed" and self.answer_by is not None:
            # Time left, not a clock time: phone clocks don't agree.
            view["answerMsLeft"] = max(0, round((self.answer_by - time.time()) * 1000))

    def _add_list(self, view: Dict[str, Any], host: bool) -> None:
        listed = self.list_question()
        items = listed["correctItems"]
        view["list"] = {
            "category": listed["listCategory"],
            "prompt": listed["promptText"],
            "required": listed["requiredToPass"],
            "points": listed["points"],
            "teamId": self.list_team,
            "found": [items[n] for n in self.list_found],
            "items": items if host or self.phase == "list_revealed" else None,
        }
