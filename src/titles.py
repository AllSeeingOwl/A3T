"""Compare titles, names and characters written in slightly different ways."""
import re
import unicodedata
from typing import Any, List

_PUNCTUATION = {ord(c): " " for c in "!\"#$%()*+,-./:;<=>?@[\\]^_`{|}~“”‘–—…"}


def plain(text: Any) -> str:
    """Lower case, no accents or punctuation, so "Robin Williams." equals "Robin Williams"."""
    text = unicodedata.normalize("NFKD", str(text or "")).casefold().replace("&", " and ")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"['’]", "", text).translate(_PUNCTUATION).split())


def character_names(credit: str) -> List[str]:
    """'Genie / Peddler (voice)' -> ['genie', 'peddler']."""
    without_notes = re.sub(r"\([^)]*\)", "", credit or "")
    return [n for n in (plain(part) for part in re.split(r"[/,]", without_notes)) if n]
