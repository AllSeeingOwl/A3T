#!/usr/bin/env python3
"""
Adds a chain from the question sheet to the game as a deck, or lists what is wrong with it.

    python scripts/chain_to_deck.py SHEET.xlsx A            # adds chain A
    python scripts/chain_to_deck.py SHEET.xlsx A --check    # only checks it

Download the sheet with File > Download > Microsoft Excel (.xlsx), and don't commit it.
"""
import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

# Add root directory to path to import src modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.chain_decks import SheetError, build_deck, describe, put_deck, read_sheet  # noqa: E402
from src.rooms.decks import DECKS_FILE  # noqa: E402


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Turn a chain in the question sheet into a deck.")
    parser.add_argument("sheet", help="the question sheet, downloaded as .xlsx")
    parser.add_argument("chain", help="the chain's letter in the Linked Chains tab")
    parser.add_argument("--check", action="store_true", help="check and show the deck without adding it")
    parser.add_argument("--decks-file", type=Path, default=DECKS_FILE, help="the game's deck file")
    args = parser.parse_args(argv)

    try:
        result = build_deck(read_sheet(args.sheet), args.chain)
    except SheetError as e:
        print(e)
        return 1
    if result.deck is None:
        print(f"Nothing was added. Problems to fix in the sheet: {len(result.problems)}")
        for problem in result.problems:
            print(f"- {problem}")
        return 1

    print(describe(result.deck))
    print()
    for warning in result.warnings:
        print(f"Warning: {warning}")
    if args.check:
        print("No problems. Nothing was added, because this was only a check.")
        return 0
    decks = put_deck(json.loads(args.decks_file.read_text(encoding="utf-8")), result.deck)
    args.decks_file.write_text(json.dumps(decks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Added to {args.decks_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
