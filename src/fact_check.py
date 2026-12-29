"""Check a film or TV answer against TVmaze, TMDB and an offline copy of IMDb.

Every source that is available is asked, and they are compared:
    "supports"     at least one source agrees and none disagrees
    "conflicts"    at least one source disagrees and none agrees
    "can't tell"   the sources disagree with each other, or none has the answer
A person still has to open the link. These sites are edited by their users, and none of them can
judge whether a question's wording is fair. The two-source rule in CLAUDE.md still applies.

TVmaze (TV only) needs no key. TMDB needs a free token in TMDB_ACCESS_TOKEN. IMDb needs
`python3 -m src.imdb_files` run once. See docs/FACT_CHECK_SOURCES.md.

    python3 -m src.fact_check --demo
    python3 -m src.fact_check cast "Aladdin" "Robin Williams" --character Genie --year 1992 --media movie
"""
import argparse
import datetime
import json
import os
import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union

import requests

from src.imdb_files import database_path
from src.titles import character_names, plain

SUPPORTS, CONFLICTS, CANT_TELL = "supports", "conflicts", "can't tell"
KINDS = ("cast", "episodes", "year")
MAX_SEARCH_PAGES = 3
IMDB_STALE_DAYS = 90


class LookupFailed(Exception):
    """A source couldn't be asked, as opposed to having no answer."""


def get_json(site: str, url: str, params: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Any:
    try:
        response = requests.get(url, params=params, headers=headers, timeout=10)
    except requests.RequestException as e:
        raise LookupFailed(f"couldn't be reached ({type(e).__name__})") from e
    if response.status_code == 401:
        raise LookupFailed("rejected the token. Use the long API Read Access Token, not the short API key")
    if response.status_code == 429:
        raise LookupFailed("had too many requests. Wait a minute and try again")
    if response.status_code != 200:
        raise LookupFailed(f"answered with status {response.status_code}")
    try:
        return response.json()
    except ValueError as e:
        raise LookupFailed("sent a reply that wasn't readable") from e


def option(source: str, media: str, title_id: Any, title: str, date: Any, link: str) -> Dict[str, Any]:
    year = str(date or "")[:4]
    return {"source": source, "title_id": title_id, "title": title, "media": media,
            "year": int(year) if year.isdigit() else None, "link": link}


class TVmaze:
    name = "TVmaze"
    media = ("tv",)
    credit = "Data from TVmaze (https://www.tvmaze.com), CC BY-SA 4.0."
    pages = {"cast": "/cast", "episodes": "/episodes"}

    def get(self, path: str, **params) -> Any:
        return get_json(self.name, "https://api.tvmaze.com" + path, params)

    def _option(self, show):
        return option(self.name, "tv", show["id"], show.get("name"), show.get("premiered"), show.get("url"))

    def find(self, title, year, media):
        exact, near = [], []
        for hit in self.get("/search/shows", q=title):
            found = self._option(hit["show"])
            if not year or found["year"] == year:
                (exact if plain(found["title"]) == plain(title) else near).append(found)
        return exact, near, False

    def by_id(self, media, title_id):
        return self._option(self.get(f"/shows/{title_id}"))

    def credits(self, found):
        return [(c["person"].get("id"), c["person"]["name"], (c.get("character") or {}).get("name") or "")
                for c in self.get(f"/shows/{found['title_id']}/cast")]

    def people(self, name):
        found = [h["person"] for h in self.get("/search/people", q=name)]
        return [(p["id"], p["name"], p.get("url")) for p in found if plain(p["name"]) == plain(name)]

    def titles_of(self, person_id):
        listed = self.get(f"/people/{person_id}/castcredits", **{"embed[]": ["show", "character"]})
        return [(self._option(c["_embedded"]["show"]), c["_embedded"]["character"].get("name") or "", 0)
                for c in listed]

    def episodes(self, found):
        return [(e.get("season"), e.get("number"), e.get("name"))
                for e in self.get(f"/shows/{found['title_id']}/episodes", specials=1)]


class TMDB:
    name = "TMDB"
    media = ("movie", "tv")
    credit = "This product uses the TMDB API but is not endorsed or certified by TMDB."
    pages = {"cast": "/cast", "episodes": "/seasons"}

    def get(self, path: str, **params) -> Any:
        token = os.getenv("TMDB_ACCESS_TOKEN", "").strip()
        if not token:
            raise LookupFailed("has no token set (TMDB_ACCESS_TOKEN)")
        return get_json(self.name, "https://api.themoviedb.org/3" + path, params, {"Authorization": f"Bearer {token}"})

    def _option(self, item, media):
        return option(self.name, media, item["id"], item.get("title") or item.get("name"),
                      item.get("release_date") or item.get("first_air_date"),
                      f"https://www.themoviedb.org/{media}/{item['id']}")

    def find(self, title, year, media):
        exact, near, unread = [], [], False
        for kind in [media] if media else self.media:
            params = {"query": title}
            if year:
                params["primary_release_year" if kind == "movie" else "first_air_date_year"] = year
            for page in range(1, MAX_SEARCH_PAGES + 1):
                reply = self.get(f"/search/{kind}", **params, page=page)
                for item in reply.get("results", []):
                    names = {plain(item.get(k)) for k in ("title", "name", "original_title", "original_name")}
                    (exact if plain(title) in names else near).append(self._option(item, kind))
                if page >= reply.get("total_pages", 1):
                    break
            else:
                unread = True
        return exact, near, unread

    def by_id(self, media, title_id):
        return self._option(self.get(f"/{media}/{title_id}"), media)

    def credits(self, found):
        if found["media"] == "movie":
            cast = self.get(f"/movie/{found['title_id']}/credits").get("cast", [])
            return [(c.get("id"), c.get("name", ""), c.get("character") or "") for c in cast]
        cast = self.get(f"/tv/{found['title_id']}/aggregate_credits").get("cast", [])
        return [(c.get("id"), c.get("name", ""), r.get("character") or "") for c in cast for r in c.get("roles", [])]

    def people(self, name):
        found = self.get("/search/person", query=name)["results"]
        return [(p["id"], p["name"], f"https://www.themoviedb.org/person/{p['id']}")
                for p in found if plain(p["name"]) == plain(name)]

    def titles_of(self, person_id):
        cast = self.get(f"/person/{person_id}/combined_credits")["cast"]
        return [(self._option(c, c["media_type"]), c.get("character") or "", c.get("vote_count") or 0)
                for c in cast if not c.get("adult")]

    def episodes(self, found):
        episodes = []
        for season in self.get(f"/tv/{found['title_id']}").get("seasons", []):
            number = season["season_number"]
            for e in self.get(f"/tv/{found['title_id']}/season/{number}").get("episodes", []):
                episodes.append((number, e.get("episode_number"), e.get("name")))
        return episodes


class IMDb:
    name = "IMDb"
    media = ("movie", "tv")
    credit = "Information courtesy of IMDb (https://www.imdb.com). Used with permission."
    pages = {"cast": "fullcredits", "episodes": "episodes"}

    def ask(self, sql: str, *values) -> List[tuple]:
        path = database_path()
        if not path.exists():
            raise LookupFailed("has no offline copy yet (run python3 -m src.imdb_files)")
        try:
            db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
            db.create_function("plain", 1, plain)
            try:
                return db.execute(sql, values).fetchall()
            finally:
                db.close()
        except sqlite3.Error as e:
            raise LookupFailed("has a damaged offline copy (run python3 -m src.imdb_files again)") from e

    def _options(self, rows):
        return [option(self.name, m, i, n, y, f"https://www.imdb.com/title/{i}/") for i, m, n, y in rows]

    def find(self, title, year, media):
        rows = self.ask("SELECT DISTINCT t.id, media, name, year FROM lookup JOIN titles t USING (id) "
                        "WHERE plain = ? AND ? IN ('', media) AND (? IS NULL OR year = ?)",
                        plain(title), media, year, year)
        return self._options(rows), [], False

    def by_id(self, media, title_id):
        rows = self.ask("SELECT id, media, name, year FROM titles WHERE id = ?", title_id)
        if not rows:
            raise LookupFailed(f"has no animated title {title_id}")
        return self._options(rows)[0]

    def credits(self, found):
        return self.ask("SELECT p.id, p.name, character FROM cast_list JOIN people p ON p.id = person WHERE title = ?",
                        found["title_id"])

    def people(self, name):
        rows = self.ask("SELECT id, name FROM people WHERE plain(name) = ?", plain(name))
        return [(i, n, f"https://www.imdb.com/name/{i}/") for i, n in rows]

    def titles_of(self, person_id):
        rows = self.ask("SELECT t.id, media, name, year, character FROM cast_list JOIN titles t ON t.id = title "
                        "WHERE person = ?", person_id)
        return [(self._options([r[:4]])[0], r[4], 0) for r in rows]

    def episodes(self, found):
        return self.ask("SELECT season, number, name FROM episodes WHERE show = ?", found["title_id"])

    def warning(self) -> Optional[str]:
        built = self.ask("SELECT day FROM built")[0][0]
        age = (datetime.date.today() - datetime.date.fromisoformat(built)).days
        return f"The IMDb copy is {age} days old. Rebuild it for newer titles." if age > IMDB_STALE_DAYS else None


SOURCES = (TVmaze(), TMDB(), IMDb())


@dataclass
class Finding:
    """What one source says."""
    source: str
    verdict: str
    message: str
    link: Optional[str] = None
    evidence: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    options: List[dict] = field(default_factory=list)
    asked: bool = True        # False if the source couldn't be reached
    pick: bool = False        # several titles match, so a person has to choose


def check_cast(name: str, pairs: List[Tuple[str, str]], answers: List[str], character: str) -> Finding:
    wanted, expected = plain(character), {plain(a) for a in answers}
    matches = [(who, role) for who, role in pairs if wanted in character_names(role)]
    evidence = [f"{who}: {role}" for who, role in matches]
    if not matches:
        close = [f"{who}: {role}" for who, role in pairs if f" {wanted} " in f" {plain(role)} "]
        return Finding(name, CANT_TELL, f"has no credit for a character called exactly {character!r}", evidence=close)
    credited = {plain(who): who for who, _ in matches}
    missing = [a for a in answers if plain(a) not in credited]
    if missing:
        elsewhere = [f"{who}: {role}" for who, role in pairs if plain(who) in {plain(a) for a in missing}]
        if elsewhere:
            return Finding(name, CANT_TELL, f"credits {', '.join(missing)} with a different part",
                           evidence=evidence + elsewhere)
        return Finding(name, CONFLICTS, f"credits {character} to {', '.join(credited.values())}", evidence=evidence)
    others = [who for key, who in credited.items() if key not in expected]
    notes = [f"{name} also credits {character} to {', '.join(others)}. Could a team argue for them?"] if others else []
    return Finding(name, SUPPORTS, f"credits {character} to {', '.join(answers)}", evidence=evidence, notes=notes)


def check_episodes(name: str, listed: List[tuple], answers: List[str], containing: str) -> Finding:
    if not listed:
        return Finding(name, CANT_TELL, "has no episode list for this series")
    episodes = [(plain(title), f"S{season}E{number} {title}") for season, number, title in listed]
    wanted = {plain(a) for a in answers}
    evidence = [label for key, label in episodes if key in wanted]
    missing = [a for a in answers if plain(a) not in {key for key, _ in episodes}]
    if missing:
        return Finding(name, CONFLICTS, f"lists no episode called {', '.join(missing)}", evidence=evidence)
    if not containing:
        return Finding(name, SUPPORTS, "lists every episode in the answer", evidence=evidence, notes=[
            "This doesn't show the list is complete. Set 'containing' to look for episodes you missed."])
    extra = [label for key, label in episodes if plain(containing) in key and key not in wanted]
    if extra:
        return Finding(name, CANT_TELL, "lists every episode in the answer, and others with similar titles",
                       evidence=evidence, notes=[f"Do these belong in the answer? {'; '.join(extra)}"])
    return Finding(name, SUPPORTS, f"lists every episode in the answer, and no others containing {containing!r}",
                   evidence=evidence)


def check_year(name: str, found: dict, answers: List[str]) -> Finding:
    listed, given = found["year"], re.search(r"\b(?:18|19|20)\d\d\b", " ".join(answers))
    if not listed or not given:
        return Finding(name, CANT_TELL, "gives no year to compare")
    difference = abs(listed - int(given.group()))
    if difference == 1:
        return Finding(name, CANT_TELL, f"says {listed}. One year apart is often a different country's release")
    return Finding(name, CONFLICTS if difference else SUPPORTS, f"says {listed}")


def ask_source(source, kind, title, answers, character, year, media, title_id, containing) -> Finding:
    name, notes = source.name, []
    try:
        if title_id:
            found = source.by_id(media, title_id)
        else:
            # Don't filter a year check by the year being checked.
            exact, near, unread = source.find(title, None if kind == "year" else year, media)
            if not exact:
                return Finding(name, CANT_TELL, f"has no exact match for {title!r}", options=near[:5])
            if len(exact) > 1:
                return Finding(name, CANT_TELL, f"has {len(exact)} titles called {title!r}",
                               options=exact[:10], pick=True)
            found = exact[0]
            if unread:
                notes.append(f"{name} had more search results than were read. Check the link is the right title.")
        if kind == "cast":
            finding = check_cast(name, [c[1:] for c in source.credits(found)], answers, character)
        elif kind == "episodes":
            finding = check_episodes(name, source.episodes(found), answers, containing)
        else:
            finding = check_year(name, found, answers)
        warning = source.warning() if hasattr(source, "warning") else None
    except LookupFailed as e:
        return Finding(name, CANT_TELL, str(e), asked=False)
    except (KeyError, TypeError, AttributeError, IndexError):
        return Finding(name, CANT_TELL, "sent a reply in a form this tool doesn't know", asked=False)
    finding.link = found["link"] + source.pages.get(kind, "")
    finding.notes += notes + ([warning] if warning else [])
    return finding


def combine(findings: List[Finding]) -> Tuple[str, str]:
    said = {v: [f for f in findings if f.verdict == v] for v in (SUPPORTS, CONFLICTS)}
    if any(f.pick for f in findings):
        return CANT_TELL, "More than one title matches. Pick the right one."
    if said[SUPPORTS] and said[CONFLICTS]:
        return CANT_TELL, "The sources disagree with each other. Look for a better one, such as the official site."
    for verdict, found in said.items():
        if found:
            return verdict, " ".join(f"{f.source} {f.message}." for f in found)
    if not any(f.asked for f in findings):
        return CANT_TELL, "No source could be asked."
    return CANT_TELL, "No source has a clear answer."


def fact_check(
    kind: str,
    title: str,
    answer: Union[str, List[str]],
    character: str = "",
    year: Optional[int] = None,
    media: str = "",
    source: str = "",
    title_id: Union[int, str, None] = None,
    containing: str = "",
) -> Dict[str, Any]:
    answers = [a.strip().rstrip(".") for a in ([answer] if isinstance(answer, str) else answer) if a and a.strip()]
    media = "tv" if kind == "episodes" and not media else media
    names = {s.name.lower(): s for s in SOURCES}
    problem = None
    if kind not in KINDS:
        problem = f"kind must be one of: {', '.join(KINDS)}."
    elif not answers:
        problem = "There is no answer to check."
    elif kind == "cast" and not plain(character):
        problem = "A cast check needs the character's name."
    elif media not in ("", "movie", "tv"):
        problem = "media must be 'movie' or 'tv'."
    elif kind == "episodes" and media != "tv":
        problem = "Episodes can only be checked for a TV series."
    elif source and source.lower() not in names:
        problem = f"source must be one of: {', '.join(s.name for s in SOURCES)}."
    elif title_id and not (media and source):
        problem = "title_id needs media and source as well."
    elif not title_id and not plain(title):
        problem = "There is no title to look up."
    elif source and media and media not in names[source.lower()].media:
        problem = f"{source} doesn't cover films."

    findings: List[Finding] = []
    if problem:
        verdict, message = CANT_TELL, problem
    else:
        # TVmaze only knows TV, so leave it out unless this is TV: "Aladdin" is a film and a series.
        chosen = [names[source.lower()]] if source else [s for s in SOURCES if media in s.media or (not media and len(s.media) > 1)]
        findings = [ask_source(s, kind, title, answers, character, year, media, title_id, containing) for s in chosen]
        verdict, message = combine(findings)

    suggestions = [note for f in findings for note in f.notes]
    if any(f.pick for f in findings):
        suggestions.append("Run it again with one option's media, source and title_id.")
    if verdict != CANT_TELL and sum(f.verdict == verdict for f in findings) == 1:
        suggestions.append("Only one source had an answer. One source on its own can be wrong.")
    if not problem and not media:
        suggestions.append("Say whether it's a film or a TV series (media) so that every source can be used.")
    return {
        "success": any(f.asked for f in findings),
        "message": f"{verdict[0].upper()}{verdict[1:]}: {message}",
        "data": {
            "verdict": verdict,
            "sources": [
                {"source": f.source, "verdict": f.verdict if f.asked else "not asked",
                 "message": f"{f.source} {f.message}.", "link": f.link, "evidence": f.evidence}
                for f in findings
            ],
            "options": [o for f in findings for o in f.options],
            "attribution": [s.credit for s in SOURCES if any(f.source == s.name and f.asked for f in findings)],
        },
        "violations": [message] if verdict == CONFLICTS else [],
        "suggestions": suggestions,
    }


# Real questions from the A3T-Q&A-Database sheet, plus one that should not pass.
MARIO = dict(kind="cast", title="The Adventures of Super Mario Bros. 3", media="tv")
GENIE = dict(kind="cast", title="Aladdin", media="movie", character="Genie", answer="Robin Williams.")
DEMO = [
    ("Q-0011 Road to...", dict(kind="episodes", title="Family Guy", containing="Road", answer=[
        "Road to Rhode Island", "Road to Europe", "Road to Rupert", "Road to Germany", "Road to the Multiverse",
        "Road to the North Pole", "Roads to Vegas", "Road to India"])),
    ("Q-0013 Genie, no film chosen", dict(GENIE, year=1992)),
    ("Q-0013 Genie, Disney film", dict(GENIE, source="TMDB", title_id=812)),
    ("Q-0019 Mario", dict(MARIO, character="Mario", answer="Walker Boone")),
    ("Q-0019 Luigi", dict(MARIO, character="Luigi", answer="Tony Rosato")),
    ("Wrong on purpose", dict(kind="episodes", title="Family Guy", answer=["Road to Narnia"])),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Check a film or TV answer against TVmaze, TMDB and IMDb.")
    parser.add_argument("kind", nargs="?", choices=KINDS)
    parser.add_argument("title", nargs="?", default="")
    parser.add_argument("answer", nargs="*", help="for episodes, one quoted title each")
    parser.add_argument("--character", default="")
    parser.add_argument("--year", type=int)
    parser.add_argument("--media", default="", choices=["", "movie", "tv"])
    parser.add_argument("--source", default="", choices=[""] + [s.name for s in SOURCES])
    parser.add_argument("--title-id")
    parser.add_argument("--containing", default="")
    parser.add_argument("--demo", action="store_true", help="check real questions from the sheet")
    args = vars(parser.parse_args())
    if args.pop("demo"):
        for name, question in DEMO:
            result = fact_check(**question)
            print(f"{name}\n  {result['message']}")
            for line in [s["message"] for s in result["data"]["sources"]] + result["suggestions"]:
                print(f"  - {line}")
        return
    if not args["kind"]:
        parser.error("give a kind (cast, episodes or year) or --demo")
    print(json.dumps(fact_check(**args), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
