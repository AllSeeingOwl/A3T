import copy
import json

import openpyxl
import pytest

from src.chain_decks import SheetError, read_sheet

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


def test_a_file_that_is_not_a_sheet_is_explained(tmp_path):
    path = tmp_path / "sheet.xlsx"
    path.write_text("hello")
    for bad in (path, tmp_path / "missing.xlsx"):
        with pytest.raises(SheetError, match="could not be opened"):
            read_sheet(bad)
