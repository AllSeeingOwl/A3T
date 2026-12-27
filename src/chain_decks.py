"""Turns a chain in the owner's question sheet into a deck for the game."""
import re
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, time
from itertools import product
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlsplit

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from src.csv_parser import parse_list_answer
from src.validators import _answers_asked_for, check_answer_link, normalize_domain, parse_link

QUESTION_COLUMNS = ["ID", "Category / Domain", "Question Type", "Question", "Answer", "Source",
                    "Safety Checks Passed", "Pair"]
CHAIN_COLUMNS = ["Chain", "Step", "ID", "The Link"]
DECK_COLUMNS = ["Deck", "Description", "Chain", "Card", "Card Theme", "List Question ID"]

CATEGORIES = ["Animation", "Video Games", "Pro Wrestling"]
NO_LIST = {"enabled": False, "listCategory": "Animation", "promptText": "", "correctItems": [],
           "requiredToPass": 0, "points": 0}

# What Sheets shows instead of an answer, and what stands in for a cell it has turned into a date.
DATE = "#DATE!"
ERRORS = {DATE, "#REF!", "#N/A", "#NAME?", "#VALUE!", "#DIV/0!", "#NUM!", "#NULL!", "#ERROR!"}

# The same list as src/utils/sources.ts: fine as a first source, never as the second.
WIKIPEDIA_LIKE = [
    "wikipedia", "wikiwand", "wikidata", "wikimedia", "wikiquote", "wiki2.", "wikideck",
    "kiddle", "grokipedia", "dbpedia", "infogalactic", "alchetron", "en-academic",
]

# Also in src/utils/sources.ts: fine as extra links, but never one of the two sources. "wiki" catches
# fan wikis with their own address, such as mariowiki.com. Wikipedia and its copies are not fan wikis.
FAN_WIKIS = ["wiki", "fandom.com", "fextralife", "bulbagarden", "miraheze", "tvtropes"]


class SheetError(Exception):
    """Something is wrong with the sheet itself. The message is shown to the owner as it is."""


@dataclass
class Sheet:
    questions: Dict[str, Dict[str, Any]]
    chains: List[Dict[str, Any]]
    decks: List[Dict[str, Any]]


def _clean(value: Any, header: str) -> Any:
    if isinstance(value, bool) and header == "Safety Checks Passed":
        return value
    if isinstance(value, (date, time)):
        return DATE
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if value is None:
        return ""
    text = str(value).strip()
    return int(text) if header in ("Step", "Card") and text.isdecimal() else text


def _rows(book: Any, tab: str, columns: List[str], needed: str) -> List[Dict[str, Any]]:
    """The tab's rows, by column heading. Rows with nothing in the needed column are left out.

    The headings can be on any row, below titles or notes: they are the first row with the most of the columns.
    """
    if tab not in book.sheetnames:
        raise SheetError(f'The sheet has no "{tab}" tab')
    rows = list(book[tab].iter_rows(values_only=True))
    cleaned = [[_clean(cell, "") for cell in row] for row in rows]
    top = max(range(len(rows)), key=lambda at: len(set(columns) & set(cleaned[at])), default=0)
    headers = cleaned[top] if rows else []
    for column in columns:
        if column not in headers:
            raise SheetError(f'The "{tab}" tab has no "{column}" column')
    places = {column: headers.index(column) for column in columns}
    found = [{column: _clean(row[at] if at < len(row) else None, column) for column, at in places.items()}
             for row in rows[top + 1:]]
    return [row for row in found if row[needed] != ""]


def read_sheet(path: Union[str, Path]) -> Sheet:
    try:
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except (OSError, KeyError, zipfile.BadZipFile, InvalidFileException) as e:
        raise SheetError(f"{path} could not be opened. It needs to be the sheet downloaded as .xlsx") from e
    try:
        questions = _rows(book, "Master Database", QUESTION_COLUMNS, "ID")
        return Sheet({row["ID"]: row for row in questions},
                     _rows(book, "Linked Chains", CHAIN_COLUMNS, "ID"),
                     _rows(book, "Decks", DECK_COLUMNS, "Chain"))
    finally:
        book.close()


@dataclass
class Result:
    deck: Optional[Dict[str, Any]] = None
    problems: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def _split_answer(text: str) -> Tuple[str, List[str]]:
    """The answer the board shows, and what goes on its "Also accept" line."""
    accept = re.compile(r"\s*\((?:also )?accept:? ([^()]*)\)", re.IGNORECASE)
    return accept.sub("", text).strip(), [variant.strip() for variant in accept.findall(text)]


def _loose_accept(text: str) -> bool:
    """Whether an "accept" note is written some other way, which would show it as the answer."""
    return re.search(r"\baccept\b", _split_answer(text)[0], re.IGNORECASE) is not None


def _unreadable(name: str, text: str) -> List[str]:
    return [f"the {name} cell shows an error or a date. Write it as plain text"] if text in ERRORS else []


def _site_in(site: str, names: List[str]) -> bool:
    return any(name in site for name in names)


def _source_problem(sources: List[str]) -> Optional[str]:
    if len(sources) < 2:
        return "needs two sources"
    sites = []
    for source in sources:
        try:
            url = urlsplit(source)
        except ValueError:
            return "both sources must be full web links"
        if url.scheme not in ("http", "https") or not url.hostname:
            return "both sources must be full web links"
        sites.append(re.sub(r"^www\.", "", url.hostname))
    sites = [site for site in sites if _site_in(site, WIKIPEDIA_LIKE) or not _site_in(site, FAN_WIKIS)]
    if len(sites) < 2:
        return "needs two sources that aren't fan wikis"
    # A question about two facts can have extra links, but one must still be a different site.
    second = [site for site in sites[1:] if not _site_in(site, WIKIPEDIA_LIKE)]
    if not second:
        return "the second source is Wikipedia or a copy of it"
    return "both sources are the same site" if set(second) == {sites[0]} else None


def _sources(row: Dict[str, Any]) -> List[str]:
    return row["Source"].split()


def _question_problems(row: Dict[str, Any]) -> List[str]:
    """What is wrong with a question whichever part of the deck it is in."""
    problems = []
    if row["Safety Checks Passed"] is not True:
        problems.append("not ticked")
    is_list = row["Question Type"] == "List Question"
    shown = parse_list_answer(row["Answer"]) if is_list else _split_answer(row["Answer"])[0]
    problems += [f"has no {name}" for name, text in (("question", row["Question"]), ("answer", shown)) if not text]
    problems += _unreadable("question", row["Question"]) + _unreadable("answer", row["Answer"])
    if _loose_accept(row["Answer"]):
        problems.append('the "accept" note in the answer must be in brackets, like (accept Max)')
    source_problem = _source_problem(_sources(row))
    return problems + ([source_problem] if source_problem else [])


def _link_problem(row: Dict[str, Any], link: str, last: Dict[str, Any]) -> Optional[str]:
    question = {"Question": row["Question"], "The Link": link}
    shown = _split_answer(last["Answer"])[0]
    fine, message, _ = check_answer_link(question, shown)
    if fine:
        return None
    if check_answer_link(question, last["Answer"])[0]:
        return (f"the link '{parse_link(link)[1]}' is only in the \"(accept ...)\" part of the last answer, "
                "which players aren't shown")
    return (message or "").replace("CHECK 8 Failure: ", "")


def _place_categories(rows: List[Dict[str, Any]]) -> Optional[Tuple[str, ...]]:
    """One category each, all different. A question in two categories takes the one that's needed."""
    choices = product(*(normalize_domain(row["Category / Domain"]).split(" / ") for row in rows))
    return next((choice for choice in choices if sorted(choice) == sorted(CATEGORIES)), None)


def _extras(row: Dict[str, Any]) -> Dict[str, Any]:
    return {"sources": _sources(row), "sheetId": row["ID"], **({"pairId": row["Pair"]} if row["Pair"] else {})}


def _linked_question(step: int, row: Dict[str, Any], category: str, link: str) -> Dict[str, Any]:
    answer, variants = _split_answer(row["Answer"])
    question = {"step": step, "category": category, "questionText": row["Question"], "answer": answer,
                "acceptedVariants": variants, "points": 1}
    if link:
        word, source = parse_link(link)
        question["link"] = word
        if source != word:
            question["linkFrom"] = source
    return {**question, **_extras(row)}


def _needed(row: Dict[str, Any]) -> Tuple[Optional[int], Optional[int]]:
    """How many answers a list needs: what the question says, and what its "Any three of:" says."""
    any_of = re.match(r"any (\w+) of:", row["Answer"], re.IGNORECASE)
    return _answers_asked_for(row["Question"]), _answers_asked_for(f"name {any_of.group(1)}") if any_of else None


def _list_question(row: Dict[str, Any]) -> Dict[str, Any]:
    items = parse_list_answer(row["Answer"])
    asked, any_of = _needed(row)
    return {"enabled": True, "listCategory": normalize_domain(row["Category / Domain"]).split(" / ")[0],
            "promptText": row["Question"], "correctItems": items,
            "requiredToPass": asked or any_of or len(items), "points": 3, **_extras(row)}


def _spoilers(answer: str) -> List[str]:
    """Everything that would give the answer away: each part of it without its notes, and the variants."""
    shown, variants = _split_answer(answer)
    return [part.split("(")[0].strip() for part in shown.split(";")] + variants


def _gives_away(theme: str, answer: str) -> bool:
    answer = re.sub(r"^(?:a|an|the)\s+", "", answer, flags=re.IGNORECASE)
    return bool(answer) and re.search(rf"(?<!\w){re.escape(answer)}(?!\w)", theme, re.IGNORECASE) is not None


def _only(rows: List[Dict[str, Any]], column: str, name: str, problems: List[str]) -> str:
    """The deck's name or description, which only has to be on one of its rows."""
    found = list(dict.fromkeys(row[column] for row in rows if row[column]))
    if not found:
        problems.append(f"The deck has no {name}")
    elif len(found) > 1:
        problems.append(f"The deck has more than one {name}: {', '.join(found)}")
    problems += [f"The deck: {problem}" for text in found for problem in _unreadable(name, text)]
    return found[0] if found else ""


def _cards(deck_id: str, deck_rows: List[Dict[str, Any]], lists: List[Any], links: List[Dict[str, Any]],
           rows: List[Any], placed: List[Any]) -> List[Dict[str, Any]]:
    """The finished cards. Everything has been checked by now."""
    cards = []
    for card, (deck_row, listed) in enumerate(zip(deck_rows, lists)):
        questions, joins = [], []
        for step in range(3):
            at = card * 3 + step
            link = links[at]["The Link"] if at else ""
            questions.append(_linked_question(step, rows[at], placed[card][step], link))
            if at:
                joins.append(f"{_split_answer(rows[at - 1]['Answer'])[0]} > {parse_link(link)[0]}.")
        cards.append({
            "cardId": f"{deck_id}-{card + 1:03}",
            "parentTheme": deck_row["Card Theme"],
            "bridgeLinkExplanation": " ".join(joins),
            "questions": questions,
            "listQuestion": _list_question(listed) if listed else {**NO_LIST, "correctItems": []},
        })
    return cards


def build_deck(sheet: Sheet, chain: str) -> Result:
    """The chain as a deck, or everything that stops it being one."""
    chain = chain.strip().upper()
    links = [row for row in sheet.chains if str(row["Chain"]).upper() == chain]
    if not links:
        return Result(problems=[f'Chain {chain} is not in the "Linked Chains" tab'])
    problems: List[str] = []

    links.sort(key=lambda row: (not isinstance(row["Step"], int), row["Step"]))
    steps = [row["Step"] for row in links]
    in_order = steps == list(range(1, len(links) + 1))
    if not in_order:
        problems.append(f"The chain's steps must be 1 to {len(links)}, each once, "
                        f"but are {', '.join(str(step) for step in steps)}")
    if len(links) % 3:
        problems.append(f"The chain has {len(links)} questions, which doesn't divide into cards of three")

    rows = [sheet.questions.get(row["ID"]) for row in links]
    for at, (link, row) in enumerate(zip(links, rows)):
        found = _question_problems(row) if row else ["not in the Master Database"]
        if row:
            if row["Question Type"] == "List Question":
                found.append("is a list question, which can only end a card")
            answer = _split_answer(row["Answer"])[0]
            if answer and answer.lower() in row["Question"].lower():
                found.append(f"the question contains its own answer, '{answer}'")
            last = rows[at - 1] if at else None
            link_problem = _link_problem(row, link["The Link"], last) if in_order and last else None
            if link_problem:
                found.append(link_problem)
        problems += [f"Step {link['Step']} ({link['ID']}): {problem}" for problem in found]

    cards = len(links) // 3
    deck_rows = [row for row in sheet.decks if str(row["Chain"]).upper() == chain]
    name = description = ""
    if not deck_rows:
        problems.append(f'The "Decks" tab has no rows for chain {chain}')
    else:
        name = _only(deck_rows, "Deck", "name", problems)
        description = _only(deck_rows, "Description", "description", problems)
        deck_rows.sort(key=lambda row: (not isinstance(row["Card"], int), row["Card"]))
        numbers = [row["Card"] for row in deck_rows]
        if numbers != list(range(1, cards + 1)):
            problems.append(f'The "Decks" tab needs cards 1 to {cards} for chain {chain}, each once, '
                            f"but has {', '.join(str(number) for number in numbers)}")

    lists: List[Optional[Dict[str, Any]]] = []
    for deck_row in deck_rows:
        card, list_id = deck_row["Card"], deck_row["List Question ID"]
        listed = sheet.questions.get(list_id) if list_id else None
        lists.append(listed)
        if listed:
            found = _question_problems(listed)
            if listed["Question Type"] != "List Question":
                found.append("is not a list question")
            else:
                items = parse_list_answer(listed["Answer"])
                asked, any_of = _needed(listed)
                if asked and any_of and asked != any_of:
                    found.append(f"the question asks for {asked} but the answer says any {any_of}")
                needed = asked or any_of or 0
                if items and needed > len(items):
                    found.append(f"asks for {needed} answers but only has {len(items)}")
        else:
            found = ["not in the Master Database"] if list_id else []
        problems += [f"Card {card}'s list ({list_id}): {problem}" for problem in found]

        theme = deck_row["Card Theme"]
        if not theme:
            problems.append(f"Card {card} has no theme")
        problems += [f"Card {card}: {problem}" for problem in _unreadable("theme", theme)]
        if isinstance(card, int):
            answers = [row["Answer"] for row in rows[(card - 1) * 3:card * 3] if row]
            answers += parse_list_answer(listed["Answer"]) if listed else []
            spoilers = dict.fromkeys(part for answer in answers for part in _spoilers(answer))
            problems += [f"Card {card}'s theme gives away the answer '{spoiler}'"
                         for spoiler in spoilers if _gives_away(theme, spoiler)]

    placed: List[Optional[Tuple[str, ...]]] = []
    for card in range(cards):
        on_card = [row for row in rows[card * 3:card * 3 + 3] if row]
        placed.append(_place_categories(on_card))
        if in_order and len(on_card) == 3 and not placed[card]:
            has = ", ".join(sorted(normalize_domain(row["Category / Domain"]) for row in on_card))
            problems.append(f"Card {card + 1} needs one Animation, one Video Games and one Pro Wrestling question, "
                            f"but has {has}")

    used = [row for row in rows + lists if row]
    ids = [row["ID"] for row in used]
    problems += [f"{id} is in the deck more than once" for id, times in Counter(ids).items() if times > 1]
    pairs = {tuple(sorted((row["ID"], row["Pair"]))) for row in used if row["Pair"] in ids}
    problems += [f"{one} and {other} are a pair, so they can't be in the same deck" for one, other in sorted(pairs)]

    if problems:
        return Result(problems=problems)

    deck = {"deckId": f"chain-{chain.lower()}", "deckName": name, "deckDescription": description,
            "cards": _cards(f"chain-{chain.lower()}", deck_rows, lists, links, rows, placed)}
    warnings = [] if 10 <= len(links) <= 20 else [f"The deck has {len(links)} questions. 10 to 20 is best"]
    return Result(deck, warnings=warnings)


def put_deck(decks: List[Dict[str, Any]], deck: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The decks with this one in: in place of its older version, or at the end."""
    if any(old["deckId"] == deck["deckId"] for old in decks):
        return [deck if old["deckId"] == deck["deckId"] else old for old in decks]
    return decks + [deck]


def describe(deck: Dict[str, Any]) -> str:
    """The deck in plain English, for the owner to look over."""
    lines = [deck["deckName"], deck["deckDescription"]]
    for number, card in enumerate(deck["cards"], 1):
        lines += ["", f"Card {number}: {card['parentTheme']}"]
        for question in card["questions"]:
            lines += [f"  {question['sheetId']} [{question['category']}] {question['questionText']}",
                      f"      Answer: {question['answer']}"]
            if question["acceptedVariants"]:
                lines.append(f"      Also accept: {', '.join(question['acceptedVariants'])}")
            if "link" in question:
                source = question.get("linkFrom")
                lines.append(f"      Link: {question['link']}" + (f" = {source}" if source else ""))
        listed = card["listQuestion"]
        if listed["enabled"]:
            lines += [f"  {listed['sheetId']} [{listed['listCategory']}, list] {listed['promptText']}",
                      f"      Any {listed['requiredToPass']} of: {', '.join(listed['correctItems'])}"]
    return "\n".join(lines)
