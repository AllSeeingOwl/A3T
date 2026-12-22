"""The built-in decks, read from the same file the website uses."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

DECKS_FILE = Path(__file__).resolve().parent.parent / "data" / "defaultDecks.json"


@lru_cache(maxsize=1)
def load_decks() -> Dict[str, Dict[str, Any]]:
    decks = json.loads(DECKS_FILE.read_text(encoding="utf-8"))
    return {deck["deckId"]: deck for deck in decks}
