"""Turns a chain in the owner's question sheet into a deck for the game."""
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Union

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

QUESTION_COLUMNS = ["ID", "Category / Domain", "Question Type", "Question", "Answer", "Source",
                    "Safety Checks Passed", "Pair"]
CHAIN_COLUMNS = ["Chain", "Step", "ID", "The Link"]
DECK_COLUMNS = ["Deck", "Description", "Chain", "Card", "Card Theme", "List Question ID"]


class SheetError(Exception):
    """Something is wrong with the sheet itself. The message is shown to the owner as it is."""


@dataclass
class Sheet:
    questions: Dict[str, Dict[str, Any]]
    chains: List[Dict[str, Any]]
    decks: List[Dict[str, Any]]


def _clean(value: Any, header: str) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if value is None:
        return ""
    text = str(value).strip()
    return int(text) if header in ("Step", "Card") and text.isdecimal() else text


def _rows(book: Any, tab: str, columns: List[str], needed: str) -> List[Dict[str, Any]]:
    """The tab's rows, by column heading. Rows with nothing in the needed column are left out."""
    if tab not in book.sheetnames:
        raise SheetError(f'The sheet has no "{tab}" tab')
    rows = book[tab].iter_rows(values_only=True)
    headers = [_clean(cell, "") for cell in next(rows, ())]
    for column in columns:
        if column not in headers:
            raise SheetError(f'The "{tab}" tab has no "{column}" column')
    places = {column: headers.index(column) for column in columns}
    found = [{column: _clean(row[at] if at < len(row) else None, column) for column, at in places.items()}
             for row in rows]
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
