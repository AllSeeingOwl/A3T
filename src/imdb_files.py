"""An offline copy of the animation part of IMDb, for when the live sources are down.

    python3 -m src.imdb_files        download IMDb's files and build the copy

IMDb allows personal and non-commercial use only, so the copy stays on your computer: it is in
.gitignore and must not be committed or published. No key or account is needed.
https://data.imdb.com/non-commercial-datasets

Information courtesy of IMDb (https://www.imdb.com). Used with permission.
"""
import datetime
import gzip
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Dict, Iterator, List

import requests

from src.titles import plain

FILES = ("title.basics", "title.episode", "title.principals", "name.basics")
URL = "https://datasets.imdbws.com/{}.tsv.gz"
KINDS = {
    "movie": "movie", "tvMovie": "movie", "short": "movie", "video": "movie", "tvShort": "movie",
    "tvSpecial": "movie", "tvSeries": "tv", "tvMiniSeries": "tv",
}
SCHEMA = """
CREATE TABLE built (day TEXT);
CREATE TABLE titles (id TEXT PRIMARY KEY, media TEXT, name TEXT, original TEXT, year INTEGER);
CREATE TABLE lookup (plain TEXT, id TEXT);
CREATE TABLE cast_list (title TEXT, person TEXT, character TEXT);
CREATE TABLE people (id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE episodes (show TEXT, season TEXT, number TEXT, name TEXT);
"""


def database_path() -> Path:
    default = Path(__file__).resolve().parents[1] / "data" / "imdb" / "imdb.sqlite"
    return Path(os.getenv("A3T_IMDB_DB") or default)


def rows(path: Path) -> Iterator[List[str]]:
    with gzip.open(path, "rt", encoding="utf-8", newline="\n") as f:
        next(f)
        for line in f:
            yield line.rstrip("\n").split("\t")


def build(folder: Path, target: Path) -> Dict[str, int]:
    """Make the database from the four downloaded files, replacing any old copy only at the end."""
    target.parent.mkdir(parents=True, exist_ok=True)
    draft = target.with_suffix(".part")
    draft.unlink(missing_ok=True)
    db = sqlite3.connect(draft)
    try:
        db.executescript(SCHEMA)
        kept = set()
        for r in rows(folder / "title.basics.tsv.gz"):
            if r[1] in KINDS and "Animation" in r[8].split(","):
                kept.add(r[0])
                year = int(r[5]) if r[5].isdigit() else None
                db.execute("INSERT INTO titles VALUES (?,?,?,?,?)", (r[0], KINDS[r[1]], r[2], r[3], year))
                db.executemany("INSERT INTO lookup VALUES (?,?)", [(n, r[0]) for n in {plain(r[2]), plain(r[3])}])
        parents = {r[0]: r[1:4] for r in rows(folder / "title.episode.tsv.gz") if r[1] in kept}
        for r in rows(folder / "title.basics.tsv.gz"):
            if r[0] in parents:
                db.execute("INSERT INTO episodes VALUES (?,?,?,?)", (*parents[r[0]], r[2]))
        people = set()
        for r in rows(folder / "title.principals.tsv.gz"):
            if r[0] in kept and r[3] in ("actor", "actress", "self"):
                people.add(r[2])
                for character in json.loads(r[5]) if r[5] != "\\N" else [""]:
                    db.execute("INSERT INTO cast_list VALUES (?,?,?)", (r[0], r[2], character))
        for r in rows(folder / "name.basics.tsv.gz"):
            if r[0] in people:
                db.execute("INSERT INTO people VALUES (?,?)", (r[0], r[1]))
        db.executescript(
            "CREATE INDEX a ON lookup (plain); CREATE INDEX b ON cast_list (title); CREATE INDEX c ON episodes (show);"
            "CREATE INDEX d ON cast_list (person);"
        )
        db.execute("INSERT INTO built VALUES (?)", (datetime.date.today().isoformat(),))
        db.commit()
    except BaseException:
        db.close()
        draft.unlink(missing_ok=True)
        raise
    db.close()
    draft.replace(target)
    return {"titles": len(kept), "episodes": len(parents), "people": len(people)}


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        for name in FILES:
            print(f"Downloading {name}...", flush=True)
            with requests.get(URL.format(name), stream=True, timeout=60) as reply:
                reply.raise_for_status()
                with open(Path(folder) / f"{name}.tsv.gz", "wb") as f:
                    shutil.copyfileobj(reply.raw, f, 1 << 20)
        print("Building the copy. This can take several minutes.", flush=True)
        counts = build(Path(folder), database_path())
    print(f"Done: {', '.join(f'{n:,} {what}' for what, n in counts.items())} in {database_path()}")


if __name__ == "__main__":
    sys.exit(main())
