import json
import re
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

from scripts import chain_to_deck
from src import chain_decks
from src.chain_decks import SheetError, read_sheet
from src.rooms.decks import DECKS_FILE

HEADERS = {
    "Master Database": ["ID", "Category / Domain", "Difficulty", "Question Type", "Question", "Answer",
                        "Source", "Status / Playtested", "Safety Checks Passed", "Verification Note", "Pair"],
    "Linked Chains": ["Chain", "Step", "ID", "The Link", "Category"],
    "Decks": ["Deck", "Description", "Chain", "Card", "Card Theme", "List Question ID"],
}


def question(id, category, text, answer, **changes):
    return {"ID": id, "Category / Domain": category, "Difficulty": "Fan (Level 2)", "Question Type": "Standard",
            "Question": text, "Answer": answer,
            "Source": f"https://en.wikipedia.org/wiki/{id}\nhttps://www.example.com/{id}",
            "Status / Playtested": "Ready", "Safety Checks Passed": True, **changes}


# Six linked questions (two cards), two list questions and a spare, all in order.
QUESTIONS = [
    question("Q-0001", "Wrestling", "Which champion was born in Italy?", "Bruno Sammartino"),
    question("Q-0002", "Video Games / Animation", "Which partner of Sam is a rabbit?", "Max (accept Maximilian)"),
    question("Q-0003", "Video Games", "Which game stars Max Caulfield?", "Life is Strange"),
    question("Q-0004", "Video Games", "Which hero of Half-Life has a crowbar?", "Gordon Freeman", Pair="Q-0009"),
    question("Q-0005", "Animation", "How is Robert Freeman related to Riley?", "Grandfather"),
    question("Q-0006", "Wrestling", "Who is the father of Goldust?", "Dusty Rhodes"),
    question("Q-0007", "Video Games", "Name three of the five letters.", "Any three of: Ay, Bee, Cee, Dee, Ee",
             **{"Question Type": "List Question"}),
    question("Q-0008", "Wrestling / Animation", "Name all three numbers.", "One, Two and Three",
             **{"Question Type": "List Question"}),
    question("Q-0009", "Video Games", "Who carries a crowbar?", "The hero"),
]
CHAIN = [
    {"Chain": "Z", "Step": 1, "ID": "Q-0001"},
    {"Chain": "Z", "Step": 2, "ID": "Q-0002", "The Link": "Sam"},
    {"Chain": "Z", "Step": 3, "ID": "Q-0003", "The Link": "Max"},
    {"Chain": "Z", "Step": 4, "ID": "Q-0004", "The Link": "Life"},
    {"Chain": "Z", "Step": 5, "ID": "Q-0005", "The Link": "Freeman"},
    {"Chain": "Z", "Step": 6, "ID": "Q-0006", "The Link": "father = Grandfather"},
]
DECKS = [
    {"Deck": "Test Deck", "Description": "Six questions.", "Chain": "Z", "Card": 1, "Card Theme": "Openers"},
    {"Chain": "Z", "Card": 2, "Card Theme": "Closers"},
]


def make_sheet(folder, questions=QUESTIONS, chains=CHAIN, decks=DECKS, headers=HEADERS):
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in zip(HEADERS, (questions, chains, decks)):
        if name in headers:
            tab = book.create_sheet(name)
            tab.append(headers[name])
            for row in rows:
                tab.append([row.get(header) for header in headers[name]])
    path = folder / "sheet.xlsx"
    book.save(path)
    return path


def test_reads_the_three_tabs(tmp_path):
    chains = [{**row, "Step": float(row["Step"])} for row in CHAIN] + [{"Chain": "Z", "Step": 7}]
    sheet = read_sheet(make_sheet(tmp_path, chains=chains))
    assert list(sheet.questions) == [q["ID"] for q in QUESTIONS]
    assert sheet.questions["Q-0001"]["Safety Checks Passed"] is True
    assert len(sheet.chains) == 6  # the row without an ID is left out
    assert sheet.chains[1] == {"Chain": "Z", "Step": 2, "ID": "Q-0002", "The Link": "Sam"}
    assert repr(sheet.chains[0]["Step"]) == "1"
    assert sheet.decks[1] == {"Deck": "", "Description": "", "Chain": "Z", "Card": 2, "Card Theme": "Closers",
                              "List Question ID": ""}


def test_number_answers_become_text(tmp_path):
    sheet = read_sheet(make_sheet(tmp_path, [question("Q-0001", "Animation", "Which year?", 1998.0)]))
    assert sheet.questions["Q-0001"]["Answer"] == "1998"


def test_missing_tab_is_explained(tmp_path):
    headers = {name: columns for name, columns in HEADERS.items() if name != "Decks"}
    with pytest.raises(SheetError, match='The sheet has no "Decks" tab'):
        read_sheet(make_sheet(tmp_path, headers=headers))


def test_missing_column_is_explained(tmp_path):
    headers = {**HEADERS, "Decks": ["Deck", "Description", "Chain", "Card", "List Question ID"]}
    with pytest.raises(SheetError, match='The "Decks" tab has no "Card Theme" column'):
        read_sheet(make_sheet(tmp_path, headers=headers))


def add_titles(path, tab, titles, column=1):
    """Puts title rows above a tab's headings, and can move the whole tab across."""
    book = openpyxl.load_workbook(path)
    if column > 1:
        book[tab].insert_cols(1, column - 1)
    book[tab].insert_rows(1, len(titles))
    for row, title in enumerate(titles, 1):
        book[tab].cell(row, column, title)
    book.save(path)
    return path


# How the owner's Decks tab is laid out: headings on row 5, starting in column B.
TITLES = [None, "Trivia Decks Catalog", "Curated trivia card decks and themed card sets", None]


@pytest.mark.parametrize("tab", HEADERS)
def test_finds_the_headings_below_title_rows(tmp_path, tab):
    plain = read_sheet(make_sheet(tmp_path))
    assert read_sheet(add_titles(make_sheet(tmp_path), tab, TITLES, column=2)) == plain


def test_a_title_that_matches_a_heading_is_not_the_heading_row(tmp_path):
    plain = read_sheet(make_sheet(tmp_path))
    assert read_sheet(add_titles(make_sheet(tmp_path), "Decks", ["Deck", None])) == plain


def test_missing_column_is_explained_below_title_rows(tmp_path):
    headers = {**HEADERS, "Decks": ["Deck", "Description", "Chain", "Card", "List Question ID"]}
    path = add_titles(make_sheet(tmp_path, headers=headers), "Decks", TITLES)
    with pytest.raises(SheetError, match='The "Decks" tab has no "Card Theme" column'):
        read_sheet(path)


def test_an_empty_tab_is_explained(tmp_path):
    path = make_sheet(tmp_path, headers={**HEADERS, "Decks": []}, decks=[])
    with pytest.raises(SheetError, match='The "Decks" tab has no "Deck" column'):
        read_sheet(path)


def test_a_file_that_is_not_a_sheet_is_explained(tmp_path):
    path = tmp_path / "sheet.xlsx"
    path.write_text("hello")
    for bad in (path, tmp_path / "missing.xlsx"):
        with pytest.raises(SheetError, match="could not be opened"):
            read_sheet(bad)


def changed(rows, at, **changes):
    return [{**row, **changes} if i == at else row for i, row in enumerate(rows)]


def build(tmp_path, chain="Z", **tabs):
    return chain_decks.build_deck(read_sheet(make_sheet(tmp_path, **tabs)), chain)


def test_builds_a_deck(tmp_path):
    result = build(tmp_path)
    assert result.problems == []
    deck = result.deck
    assert (deck["deckId"], deck["deckName"], deck["deckDescription"]) == ("chain-z", "Test Deck", "Six questions.")
    assert [card["cardId"] for card in deck["cards"]] == ["chain-z-001", "chain-z-002"]

    def sources(id):
        return [f"https://en.wikipedia.org/wiki/{id}", f"https://www.example.com/{id}"]

    assert deck["cards"][0] == {
        "cardId": "chain-z-001",
        "parentTheme": "Openers",
        "bridgeLinkExplanation": "Bruno Sammartino > Sam. Max > Max.",
        "questions": [
            {"step": 0, "category": "Pro Wrestling", "questionText": "Which champion was born in Italy?",
             "answer": "Bruno Sammartino", "acceptedVariants": [], "points": 1,
             "sources": sources("Q-0001"), "sheetId": "Q-0001"},
            {"step": 1, "category": "Animation", "questionText": "Which partner of Sam is a rabbit?",
             "answer": "Max", "acceptedVariants": ["Maximilian"], "points": 1, "link": "Sam",
             "sources": sources("Q-0002"), "sheetId": "Q-0002"},
            {"step": 2, "category": "Video Games", "questionText": "Which game stars Max Caulfield?",
             "answer": "Life is Strange", "acceptedVariants": [], "points": 1, "link": "Max",
             "sources": sources("Q-0003"), "sheetId": "Q-0003"},
        ],
        "listQuestion": {"enabled": False, "listCategory": "Animation", "promptText": "", "correctItems": [],
                         "requiredToPass": 0, "points": 0},
    }
    first, _, last = deck["cards"][1]["questions"]
    assert first["pairId"] == "Q-0009"
    assert (last["link"], last["linkFrom"]) == ("father", "Grandfather")


def test_builds_a_list_question(tmp_path):
    decks = changed(changed(DECKS, 0, **{"List Question ID": "Q-0007"}), 1, **{"List Question ID": "Q-0008"})
    result = build(tmp_path, decks=decks)
    assert result.problems == []
    assert result.deck["cards"][0]["listQuestion"] == {
        "enabled": True, "listCategory": "Video Games", "promptText": "Name three of the five letters.",
        "correctItems": ["Ay", "Bee", "Cee", "Dee", "Ee"], "requiredToPass": 3, "points": 3,
        "sources": ["https://en.wikipedia.org/wiki/Q-0007", "https://www.example.com/Q-0007"], "sheetId": "Q-0007"}
    second = result.deck["cards"][1]["listQuestion"]
    assert (second["listCategory"], second["correctItems"], second["requiredToPass"]) == (
        "Pro Wrestling", ["One", "Two", "Three"], 3)


def test_reports_every_problem_at_once(tmp_path):
    questions = changed(changed(QUESTIONS, 1, **{"Safety Checks Passed": False}), 4, Source="https://one.com")
    result = build(tmp_path, questions=questions)
    assert result.deck is None
    assert result.problems == ["Step 2 (Q-0002): not ticked", "Step 5 (Q-0005): needs two sources"]


LIST = {"List Question ID": "Q-0007"}
WIKI = "https://en.wikipedia.org/wiki/Max"


@pytest.mark.parametrize("tabs, problem", [
    ({"chains": changed(CHAIN, 1, ID="Q-9999")}, "Step 2 (Q-9999): not in the Master Database"),
    ({"questions": changed(QUESTIONS, 1, **{"Safety Checks Passed": False})}, "Step 2 (Q-0002): not ticked"),
    ({"questions": changed(QUESTIONS, 1, Answer=None)}, "Step 2 (Q-0002): has no answer"),
    ({"questions": changed(QUESTIONS, 1, Source=WIKI)}, "Step 2 (Q-0002): needs two sources"),
    ({"questions": changed(QUESTIONS, 1, Source=WIKI + "\nexample.com")}, "both sources must be full web links"),
    ({"questions": changed(QUESTIONS, 1, Source="https://a.com\n" + WIKI)}, "the second source is Wikipedia or a copy"),
    ({"questions": changed(QUESTIONS, 1, Source="https://a.com/1\nhttps://www.a.com/2")},
     "both sources are the same site"),
    ({"chains": changed(CHAIN, 1, **{"The Link": None})}, "Step 2 (Q-0002): No link to the last answer."),
    ({"chains": changed(CHAIN, 1, **{"The Link": "Bruno"})}, "The question doesn't contain its link, 'Bruno'."),
    ({"chains": changed(CHAIN, 1, **{"The Link": "rabbit"})}, "'Bruno Sammartino', doesn't contain 'rabbit'."),
    ({"questions": changed(QUESTIONS, 1, Answer="The rabbit one (accept Max)")},
     "Step 3 (Q-0003): the link 'Max' is only in the \"(accept ...)\" part of the last answer"),
    ({"questions": changed(QUESTIONS, 1, **{"Category / Domain": "Video Games"})},
     "Card 1 needs one Animation, one Video Games and one Pro Wrestling question, "
     "but has Pro Wrestling, Video Games, Video Games"),
    ({"chains": changed(CHAIN, 5, ID="Q-0001")}, "Q-0001 is in the deck more than once"),
    ({"questions": changed(QUESTIONS, 0, Pair="Q-0005")}, "Q-0001 and Q-0005 are a pair"),
    ({"questions": changed(QUESTIONS, 6, Pair="Q-0001"), "decks": changed(DECKS, 1, **LIST)},
     "Q-0001 and Q-0007 are a pair"),
    ({"chains": CHAIN[:5]}, "The chain has 5 questions, which doesn't divide into cards of three"),
    ({"chains": changed(CHAIN, 2, Step=2)}, "The chain's steps must be 1 to 6, each once, but are 1, 2, 2, 4, 5, 6"),
    ({"chains": changed(CHAIN, 5, Step=7)}, "The chain's steps must be 1 to 6, each once, but are 1, 2, 3, 4, 5, 7"),
    ({"chains": changed(CHAIN, 5, Step="last")}, "each once, but are 1, 2, 3, 4, 5, last"),
    ({"questions": changed(QUESTIONS, 1, Question="Is Sam's partner Max a rabbit?")},
     "Step 2 (Q-0002): the question contains its own answer, 'Max'"),
    ({"chains": changed(CHAIN, 5, ID="Q-0007")}, "Step 6 (Q-0007): is a list question"),
    ({"decks": changed(DECKS, 0, **{"List Question ID": "Q-0009"})}, "Card 1's list (Q-0009): is not a list question"),
    ({"decks": changed(DECKS, 0, **{"List Question ID": "Q-9999"})}, "Card 1's list (Q-9999): not in the Master"),
    ({"questions": changed(QUESTIONS, 6, Answer="Ay, Bee"), "decks": changed(DECKS, 0, **LIST)},
     "Card 1's list (Q-0007): asks for 3 answers but only has 2"),
    ({"decks": []}, 'The "Decks" tab has no rows for chain Z'),
    ({"decks": changed(DECKS, 1, Card=3)}, 'The "Decks" tab needs cards 1 to 2 for chain Z, each once, but has 1, 3'),
    ({"decks": changed(DECKS, 1, Deck="Other")}, "The deck has more than one name: Test Deck, Other"),
    ({"decks": changed(DECKS, 1, Description="Other")}, "The deck has more than one description"),
    ({"decks": changed(DECKS, 0, Deck=None)}, "The deck has no name"),
    ({"decks": changed(DECKS, 0, Description=None)}, "The deck has no description"),
    ({"decks": changed(DECKS, 1, **{"Card Theme": None})}, "Card 2 has no theme"),
    ({"decks": changed(DECKS, 0, **{"Card Theme": "To the Max"})}, "Card 1's theme gives away the answer 'Max'"),
])
def test_refuses(tmp_path, tabs, problem):
    result = build(tmp_path, **tabs)
    assert result.deck is None
    assert any(problem in found for found in result.problems), result.problems


def test_a_question_can_have_more_than_two_sources(tmp_path):
    sources = [WIKI, "https://en.wikipedia.org/wiki/Sam", "https://www.a.com/1", "https://b.com/2"]
    result = build(tmp_path, questions=changed(QUESTIONS, 1, Source="\n".join(sources)))
    assert result.problems == []
    assert result.deck["cards"][0]["questions"][1]["sources"] == sources


def test_extra_wikipedia_links_do_not_replace_a_second_site(tmp_path):
    result = build(tmp_path, questions=changed(QUESTIONS, 1, Source=f"{WIKI}\n{WIKI}_2\n{WIKI}_3"))
    assert result.problems == ["Step 2 (Q-0002): the second source is Wikipedia or a copy of it"]


FAN_WIKI = "https://life-is-strange.fandom.com/wiki/Max"


def test_a_fan_wiki_can_be_an_extra_link(tmp_path):
    sources = [WIKI, "https://www.a.com/1", FAN_WIKI]
    result = build(tmp_path, questions=changed(QUESTIONS, 1, Source="\n".join(sources)))
    assert result.problems == []
    assert result.deck["cards"][0]["questions"][1]["sources"] == sources


@pytest.mark.parametrize("wiki", [FAN_WIKI, "https://bulbapedia.bulbagarden.net/wiki/Ash",
                                  "https://terraria.wiki.gg/wiki/Sam",
                                  "https://www.mariowiki.com/Luigi", "https://strategywiki.org/wiki/Max",
                                  "https://tvtropes.org/pmwiki/pmwiki.php/Main/Max"])
@pytest.mark.parametrize("other", [WIKI, "https://www.a.com/1"])
def test_a_fan_wiki_does_not_count_as_a_source(tmp_path, wiki, other):
    for links in ([other, wiki], [wiki, other]):
        result = build(tmp_path, questions=changed(QUESTIONS, 1, Source="\n".join(links)))
        assert result.problems == ["Step 2 (Q-0002): needs two sources that aren't fan wikis"]


MAX = "Max (he is described as a rabbity thing)"
MEMBERS = "Name the team, and three of its other members."


@pytest.mark.parametrize("answer, theme, given", [
    (MAX, "Sam and Max", "Max"),
    ("Max (accept Maximilian)", "Maximilian's Friends", "Maximilian"),
    ("Max; Sam", "Uncle Sam", "Sam"),
])
def test_theme_cannot_give_away_part_of_an_answer(tmp_path, answer, theme, given):
    result = build(tmp_path, questions=changed(QUESTIONS, 1, Answer=answer),
                   decks=changed(DECKS, 0, **{"Card Theme": theme}))
    assert result.problems == [f"Card 1's theme gives away the answer '{given}'"]


def test_theme_cannot_give_away_a_list_item(tmp_path):
    result = build(tmp_path, questions=changed(QUESTIONS, 6, Answer="Any three of: Ay (2012), Bee, Cee, Dee, Ee"),
                   decks=changed(DECKS, 0, **{"Card Theme": "Say Ay", **LIST}))
    assert result.problems == ["Card 1's theme gives away the answer 'Ay'"]


def test_any_three_of_says_how_many_are_needed(tmp_path):
    result = build(tmp_path, questions=changed(QUESTIONS, 6, Question=MEMBERS), decks=changed(DECKS, 0, **LIST))
    assert result.problems == []
    assert result.deck["cards"][0]["listQuestion"]["requiredToPass"] == 3


@pytest.mark.parametrize("note", ["(Accept Maximilian)", "(also accept Maximilian)", "(accept: Maximilian)"])
def test_other_ways_of_writing_accept(tmp_path, note):
    result = build(tmp_path, questions=changed(QUESTIONS, 1, Answer=f"Max {note}"))
    shown = result.deck["cards"][0]["questions"][1]
    assert (shown["answer"], shown["acceptedVariants"]) == ("Max", ["Maximilian"])


def test_true_or_false_answers_are_text(tmp_path):
    questions = changed(QUESTIONS, 5, Answer=True)
    result = build(tmp_path, questions=questions, decks=changed(DECKS, 1, **{"Card Theme": False}))
    assert result.problems == []
    assert result.deck["cards"][1]["questions"][2]["answer"] == "True"
    assert result.deck["cards"][1]["parentTheme"] == "False"


UNREADABLE = "cell shows an error or a date"


@pytest.mark.parametrize("tabs, problem", [
    ({"questions": changed(QUESTIONS, 6, Answer="Any four of: Ay, Bee, Cee, Dee, Ee"),
      "decks": changed(DECKS, 0, **LIST)}, "Card 1's list (Q-0007): the question asks for 3 but the answer says any 4"),
    ({"questions": changed(QUESTIONS, 6, Answer="Ay, Bee, Cee. Also accept Dee."),
      "decks": changed(DECKS, 0, **LIST)}, 'Card 1\'s list (Q-0007): the "accept" note'),
    ({"questions": changed(QUESTIONS, 6, Answer=","), "decks": changed(DECKS, 0, **LIST)},
     "Card 1's list (Q-0007): has no answer"),
    ({"questions": changed(QUESTIONS, 1, Answer="Max. Accept Maximilian")}, 'Step 2 (Q-0002): the "accept" note'),
    ({"questions": changed(QUESTIONS, 5, Answer="(accept Dusty)")}, "Step 6 (Q-0006): has no answer"),
    ({"questions": changed(QUESTIONS, 5, Answer="#REF!")}, f"Step 6 (Q-0006): the answer {UNREADABLE}"),
    ({"questions": changed(QUESTIONS, 0, Question="#N/A")}, f"Step 1 (Q-0001): the question {UNREADABLE}"),
    ({"questions": changed(QUESTIONS, 5, Answer=datetime(1998, 3, 29))}, f"Step 6 (Q-0006): the answer {UNREADABLE}"),
    ({"decks": changed(DECKS, 1, **{"Card Theme": "#REF!"})}, f"Card 2: the theme {UNREADABLE}"),
    ({"decks": changed(DECKS, 0, Deck="#REF!")}, f"The deck: the name {UNREADABLE}"),
])
def test_refuses_what_players_could_not_read(tmp_path, tabs, problem):
    result = build(tmp_path, **tabs)
    assert any(found.startswith(problem) for found in result.problems), result.problems


def test_a_chain_that_is_not_there_is_the_only_problem(tmp_path):
    assert build(tmp_path, chain="Q").problems == ['Chain Q is not in the "Linked Chains" tab']


def test_a_theme_can_contain_part_of_a_longer_word(tmp_path):
    result = build(tmp_path, decks=changed(DECKS, 0, **{"Card Theme": "Maximum Power"}))
    assert result.problems == []


def test_short_chain_only_warns(tmp_path):
    result = build(tmp_path, chain="z")
    assert result.deck
    assert result.warnings == ["The deck has 6 questions. 10 to 20 is best"]


def test_wikipedia_copies_match_the_website_list():
    website = (Path(__file__).parent.parent / "src/utils/sources.ts").read_text(encoding="utf-8")
    listed = re.search(r"WIKIPEDIA_LIKE = \[(.*?)\]", website, re.DOTALL).group(1)
    assert re.findall(r"'([^']+)'", listed) == chain_decks.WIKIPEDIA_LIKE


def test_fan_wikis_match_the_website_list():
    website = (Path(__file__).parent.parent / "src/utils/sources.ts").read_text(encoding="utf-8")
    listed = re.search(r"FAN_WIKIS = \[(.*?)\]", website, re.DOTALL).group(1)
    assert re.findall(r"'([^']+)'", listed) == chain_decks.FAN_WIKIS


@pytest.fixture
def decks_file(tmp_path):
    path = tmp_path / "decks.json"
    path.write_bytes(DECKS_FILE.read_bytes())
    return path


def run(tmp_path, decks_file, *options, chain="Z", **tabs):
    return chain_to_deck.main([str(make_sheet(tmp_path, **tabs)), chain, "--decks-file", str(decks_file), *options])


def test_adds_the_deck_after_the_built_in_ones(tmp_path, decks_file, capsys):
    before = decks_file.read_text(encoding="utf-8")
    built_in = len(json.loads(before))
    assert run(tmp_path, decks_file) == 0
    after = decks_file.read_text(encoding="utf-8")
    assert after.startswith(before.rstrip().removesuffix("]").rstrip())
    decks = json.loads(after)
    assert len(decks) == built_in + 1
    assert decks[-1]["deckId"] == "chain-z"
    shown = capsys.readouterr().out
    for part in ("Test Deck", "Six questions.", "Openers", "Q-0002", "Which partner of Sam is a rabbit?",
                 "Max", "Maximilian", "Animation", "father = Grandfather", "10 to 20 is best"):
        assert part in shown


def test_running_it_again_replaces_only_that_deck(tmp_path, decks_file):
    run(tmp_path, decks_file)
    other = {**json.loads(decks_file.read_text(encoding="utf-8"))[-1], "deckId": "chain-y"}
    decks = json.loads(decks_file.read_text(encoding="utf-8")) + [other]
    decks_file.write_text(json.dumps(decks), encoding="utf-8")
    assert run(tmp_path, decks_file, decks=changed(DECKS, 0, **{"Card Theme": "New"})) == 0
    after = json.loads(decks_file.read_text(encoding="utf-8"))
    assert [deck["deckId"] for deck in after] == [deck["deckId"] for deck in decks]
    assert after[-2]["cards"][0]["parentTheme"] == "New"
    assert after[:-2] + after[-1:] == decks[:-2] + decks[-1:]


def test_problems_write_nothing(tmp_path, decks_file, capsys):
    before = decks_file.read_bytes()
    questions = changed(changed(QUESTIONS, 1, **{"Safety Checks Passed": False}), 4, Source="https://one.com")
    assert run(tmp_path, decks_file, questions=questions) == 1
    assert decks_file.read_bytes() == before
    shown = capsys.readouterr().out
    assert "Step 2 (Q-0002): not ticked" in shown
    assert "Step 5 (Q-0005): needs two sources" in shown


def test_check_writes_nothing(tmp_path, decks_file, capsys):
    before = decks_file.read_bytes()
    decks = changed(DECKS, 0, **{"List Question ID": "Q-0007"})
    assert run(tmp_path, decks_file, "--check", decks=decks) == 0
    assert decks_file.read_bytes() == before
    shown = capsys.readouterr().out
    assert "Test Deck" in shown
    assert "Name three of the five letters." in shown
    assert "Ay, Bee, Cee, Dee, Ee" in shown


def test_sheet_error_is_printed_plainly(tmp_path, decks_file, capsys):
    assert chain_to_deck.main([str(tmp_path / "missing.xlsx"), "Z", "--decks-file", str(decks_file)]) == 1
    assert "could not be opened" in capsys.readouterr().out
