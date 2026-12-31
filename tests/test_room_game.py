import json

import pytest

from src.rooms.decks import load_decks
from src.rooms.game import CODE_ALPHABET, Room, RoomError

DECK = "unbroken-chain-01"  # four cards; the second has a Boss Battle list


def make_room(teams=3, deck=DECK, start=True):
    """A room with one player on each team: player n is on team n."""
    room = Room.create(deck, [f"Team {n}" for n in range(teams)])
    players = [room.join(f"Player {n}", n) for n in range(teams)]
    if start:
        room.host_action("start")
    return room, players


def open_buzzers(room):
    room.host_action("show")
    room.host_action("open")


def skip_question(room):
    room.host_action("show")
    room.host_action("reveal")
    room.host_action("next")


def scores(room):
    return [t.score for t in room.teams]


def go_to_list(room):
    for _ in range(6):
        skip_question(room)
    assert room.phase == "list"


def test_create_checks_its_input():
    room = Room.create(DECK, ["Reds", "Blues"])
    assert len(room.code) == 4 and set(room.code) <= set(CODE_ALPHABET)
    for teams in (["Solo"], ["x"] * 7, ["", "Blues"], ["Same", "same"], ["x" * 21, "Blues"]):
        with pytest.raises(RoomError):
            Room.create(DECK, teams)
    with pytest.raises(RoomError):
        Room.create("no-such-deck", ["Reds", "Blues"])


def test_join_checks_its_input():
    room = Room.create(DECK, ["Reds", "Blues"])
    assert room.join("  Zoë 🦉  ", 1).name == "Zoë 🦉"
    for name, team in (("", 0), ("   ", 0), ("x" * 21, 0), ("Al", 2), ("Al", -1)):
        with pytest.raises(RoomError):
            room.join(name, team)
    for n in range(29):
        room.join(f"P{n}", 0)
    with pytest.raises(RoomError):
        room.join("One too many", 0)


def test_start_needs_players_on_two_teams():
    room = Room.create(DECK, ["Reds", "Blues"])
    room.join("Al", 0)
    with pytest.raises(RoomError):
        room.host_action("start")
    room.join("Bo", 1)
    room.host_action("start")
    assert room.phase == "ready"


def test_team_can_only_change_in_the_lobby():
    room, (a, b) = make_room(2, start=False)
    room.move_team(a.id, 1)
    room.move_team(a.id, 0)
    room.host_action("start")
    with pytest.raises(RoomError):
        room.move_team(a.id, 1)


def test_early_buzz_is_ignored_and_first_buzz_wins():
    room, (a, b, c) = make_room()
    assert not room.buzz(a.id)
    room.host_action("show")
    assert not room.buzz(a.id)
    room.host_action("open")
    assert room.buzz(b.id)
    assert not room.buzz(a.id)
    assert not room.buzz(b.id)
    assert room.buzzed == b.id
    room.host_action("correct")
    assert scores(room) == [0, 1, 0]
    assert room.phase == "revealed"


def test_wrong_locks_the_whole_team_and_reopens():
    room, (a, b, c) = make_room()
    teammate = room.join("Teammate", 0)
    open_buzzers(room)
    room.buzz(a.id)
    room.host_action("wrong")
    assert room.phase == "open"
    assert not room.buzz(teammate.id)
    assert room.buzz(b.id)
    room.host_action("correct")
    room.host_action("next")
    open_buzzers(room)
    assert room.buzz(teammate.id)  # locks last for one question only


def test_answer_is_revealed_once_every_team_with_players_has_missed():
    room = Room.create(DECK, ["Reds", "Blues", "Nobody"])
    a, b = room.join("Al", 0), room.join("Bo", 1)
    room.host_action("start")
    open_buzzers(room)
    for player in (a, b):
        room.buzz(player.id)
        room.host_action("wrong")
    assert room.phase == "revealed"
    assert scores(room) == [0, 0, 0]


def test_double_taps_do_nothing_the_second_time():
    room, (a, b, c) = make_room()
    open_buzzers(room)
    room.buzz(a.id)
    room.host_action("wrong")
    with pytest.raises(RoomError):
        room.host_action("wrong")
    room.host_action("reveal")
    room.host_action("next")
    with pytest.raises(RoomError):
        room.host_action("next")
    assert (room.card, room.step) == (0, 1)


def test_undo_puts_back_the_last_ruling():
    room, (a, b, c) = make_room()
    open_buzzers(room)
    room.buzz(a.id)
    room.host_action("correct")
    late = room.join("Late", 2)
    room.host_action("undo")
    assert room.phase == "buzzed" and room.buzzed == a.id
    assert scores(room) == [0, 0, 0]
    assert late.id in [p.id for p in room.players]
    with pytest.raises(RoomError):
        room.host_action("undo")
    room.host_action("wrong")
    room.host_action("undo")
    room.host_action("correct")
    room.host_action("next")
    with pytest.raises(RoomError):
        room.host_action("undo")


def test_boss_battle_rotates_and_steals_need_only_the_missing_items():
    room, _ = make_room()
    go_to_list(room)
    assert room.list_team == 0
    room.host_action("toggle_item", 0)
    room.host_action("toggle_item", 1)
    room.host_action("toggle_item", 1)
    room.host_action("toggle_item", 1)
    room.host_action("list_failed")
    assert room.list_team == 1 and room.list_found == [0, 1]
    room.host_action("toggle_item", 2)
    room.host_action("toggle_item", 3)
    assert room.phase == "list_revealed"
    assert scores(room) == [0, 3, 0]
    room.host_action("undo")
    assert room.phase == "list" and room.list_found == [0, 1, 2]
    for bad in (-1, 4, "0", None, True):
        with pytest.raises(RoomError):
            room.host_action("toggle_item", bad)
    room.host_action("list_failed")
    room.host_action("list_failed")
    assert room.phase == "list_revealed" and scores(room) == [0, 0, 0]
    room.host_action("next")
    assert (room.phase, room.card, room.step) == ("ready", 2, 0)


def test_boss_battle_skips_a_team_without_players():
    room = Room.create(DECK, ["Nobody", "Blues", "Greens"])
    room.join("Bo", 1)
    room.join("Cy", 2)
    room.host_action("start")
    go_to_list(room)
    assert room.list_team == 1
    room.host_action("list_failed")
    room.host_action("list_failed")
    assert room.phase == "list_revealed"


def play_to_a_finish(room, winners):
    """Play the robots deck to its end: winners[n] wins question n, and nobody wins the rest."""
    for player in winners:
        open_buzzers(room)
        if player:
            room.buzz(player.id)
            room.host_action("correct")
        else:
            room.host_action("reveal")
        room.host_action("next")
    total = sum(len(card["questions"]) for card in load_decks()["robots-and-rebel-01"]["cards"])
    for _ in range(total - len(winners)):
        skip_question(room)


def test_finish_with_a_clear_winner():
    room, (a, b) = make_room(2, "robots-and-rebel-01")
    play_to_a_finish(room, [a, a, b])
    assert room.phase == "finished"
    view = room.view("tv")
    assert view["winnerTeamId"] == 0 and view["tiedTeamIds"] == []
    with pytest.raises(RoomError):
        room.host_action("tie_start")


def test_tie_break_closest_guess_wins():
    room, (a, b, c) = make_room(3, "robots-and-rebel-01")
    play_to_a_finish(room, [a, b, None])
    assert room.view("tv")["winnerTeamId"] is None
    assert room.view("tv")["tiedTeamIds"] == [0, 1]
    room.host_action("tie_start")
    with pytest.raises(RoomError):
        room.host_action("tie_answer", 100)  # nobody has guessed
    with pytest.raises(RoomError):
        room.guess(c.id, 5)  # not one of the tied teams
    for bad in (float("nan"), float("inf"), 10 ** 400, "12", None, True):
        with pytest.raises(RoomError):
            room.guess(a.id, bad)
        with pytest.raises(RoomError):
            room.host_action("tie_answer", bad)
    room.guess(a.id, 90)
    room.guess(b.id, 115)
    assert "90" not in json.dumps(room.view("tv")["tie"])
    # Equal distance: another go.
    room.guess(b.id, 110)
    room.host_action("tie_answer", 100)
    assert room.phase == "tie_guess" and room.guesses == {}
    room.guess(a.id, 90)
    room.guess(b.id, 111)
    room.host_action("tie_answer", 100)
    assert room.phase == "finished"
    assert room.view("tv")["winnerTeamId"] == 0


def test_a_scoreless_game_is_a_tie_only_between_teams_with_players():
    room = Room.create("robots-and-rebel-01", ["Reds", "Blues", "Nobody"])
    room.join("Al", 0)
    room.join("Bo", 1)
    room.host_action("start")
    room.host_action("end")
    assert room.view("tv")["tiedTeamIds"] == [0, 1]


def test_red_card_shows_and_clears():
    room, _ = make_room()
    room.host_action("red_card", "KAYFABE")
    assert room.view("tv")["redCard"] == "KAYFABE"
    room.host_action("red_card", None)
    assert room.view("tv")["redCard"] is None
    with pytest.raises(RoomError):
        room.host_action("red_card", "<b>not a card</b>")


def test_unknown_action_is_refused():
    room, _ = make_room()
    with pytest.raises(RoomError):
        room.host_action("give_me_points")
    with pytest.raises(RoomError):
        room.host_action(["start"])


@pytest.mark.parametrize("deck_id", list(load_decks()))
def test_no_screen_but_the_hosts_gets_an_answer_early(deck_id):
    room, players = make_room(2, deck_id)
    others = [("tv", None), ("player", players[0].id)]
    while room.phase != "finished":
        if room.phase == "list":
            assert room.view("host")["list"]["items"]
            for role, pid in others:
                view = room.view(role, pid)
                assert view["list"]["items"] is None and view["list"]["found"] == []
            room.host_action("list_failed")
        elif room.phase == "ready":
            question = room.question()
            for stage in ("ready", "question", "open", "buzzed"):
                if stage == "question":
                    room.host_action("show")
                elif stage == "open":
                    room.host_action("open")
                elif stage == "buzzed":
                    room.buzz(players[0].id)
                assert room.phase == stage
                assert room.view("host")["answer"] == question["answer"]
                for role, pid in others:
                    view = room.view(role, pid)
                    assert view["answer"] is None and "variants" not in view
                    if stage == "ready":
                        assert view["question"]["text"] is None
                        assert view["question"]["link"] is None
                    assert question["answer"].lower() not in json.dumps(view, ensure_ascii=False).lower()
            room.host_action("reveal")
            for role, pid in others:
                assert room.view(role, pid)["answer"] == question["answer"]
                assert "variants" not in room.view(role, pid)
            room.host_action("next")
        else:
            room.host_action("next")


def test_views_never_contain_keys():
    room, players = make_room()
    for role, pid in (("host", None), ("tv", None), ("player", players[0].id)):
        text = json.dumps(room.view(role, pid))
        assert room.host_key not in text
        assert not any(p.key in text for p in players)


def test_last_answer_and_its_link_carry_across_cards():
    room, _ = make_room()
    assert room.view("tv")["lastAnswer"] is None
    skip_question(room)
    room.host_action("show")
    first = load_decks()[DECK]["cards"][0]["questions"][0]
    second = load_decks()[DECK]["cards"][0]["questions"][1]
    assert room.view("tv")["lastAnswer"] == {
        "text": first["answer"], "link": second.get("linkFrom") or second["link"]}
    room.host_action("reveal")
    room.host_action("next")
    skip_question(room)
    third = load_decks()[DECK]["cards"][0]["questions"][2]
    assert room.view("tv")["lastAnswer"]["text"] == third["answer"]


def test_room_survives_being_saved():
    room, (a, b, c) = make_room()
    open_buzzers(room)
    room.buzz(a.id)
    room.host_action("wrong")
    again = Room.model_validate_json(room.model_dump_json())
    assert again.model_dump() == room.model_dump()
    again.host_action("undo")
    assert again.buzzed == a.id
