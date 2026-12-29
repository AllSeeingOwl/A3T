"""Find who was in both of two titles, or which titles two people share.

Uses the same sources as fact_check. The lists cover cast, not crew, and have gaps, so finding
nobody proves nothing. A result is a lead: the two-source rule in CLAUDE.md still applies.

    python3 -m src.shared_cast titles "Aladdin (1992)" "Robots (2005)" --media-first movie --media-second movie
    python3 -m src.shared_cast people "Tom Kenny" "Tara Strong"
"""
import argparse
import json
import re
from typing import Any, Dict, List, Tuple

from src.fact_check import SOURCES, LookupFailed
from src.titles import plain

KINDS = ("titles", "people")
MAX_NAMESAKES = 5
MAX_SHOWN = 25
MAX_ROLES = 3
AS_THEMSELVES = re.compile(r"\s*(self|himself|herself|themselves|themself)\b", re.I)
LINKS = (
    ("TVmaze", re.compile(r"tvmaze\.com/(shows)/(\d+)")),
    ("TMDB", re.compile(r"themoviedb\.org/(movie|tv)/(\d+)")),
    ("IMDb", re.compile(r"imdb\.com/(title)/(tt\d+)")),
)


class NeedsChoice(Exception):
    """Several titles match, so a person has to pick one."""

    def __init__(self, message: str, options: List[dict]):
        super().__init__(message)
        self.options = options


def from_link(text: str) -> Tuple[str, str, str]:
    """A title's link -> (source, media, id), or three empty strings if it isn't one."""
    for source, pattern in LINKS:
        match = pattern.search(text)
        if match:
            return source, match[1] if source == "TMDB" else "tv", match[2]
    return "", "", ""


def find_title(source, text: str, media: str) -> Tuple[dict, List[str]]:
    _, linked_media, title_id = from_link(text)
    if title_id:
        return source.by_id(linked_media, title_id), []
    dated = re.fullmatch(r"(.+?)\s*\(((?:18|19|20)\d\d)\)", text.strip())
    title, year = (dated[1], int(dated[2])) if dated else (text.strip(), None)
    exact, near, unread = source.find(title, year, media)
    if not exact:
        raise NeedsChoice(f"has no exact match for {text!r}", near[:5])
    if len(exact) > 1:
        raise NeedsChoice(f"has {len(exact)} titles called {text!r}", exact[:10])
    return exact[0], [f"{source.name} had more results for {text!r} than were read. Check its link."] if unread else []


def roles_by_person(source, found: dict) -> Dict[Any, Tuple[str, List[str]]]:
    people: Dict[Any, Tuple[str, List[str]]] = {}
    for person_id, name, role in source.credits(found):
        roles = people.setdefault(person_id or plain(name), (name, []))[1]
        if role and role not in roles:
            roles.append(role)
    return people


def brief(roles: List[str]) -> List[str]:
    more = len(roles) - MAX_ROLES
    return roles[:MAX_ROLES] + ([f"and {more} more"] if more > 0 else [])


def shared_people(source, first: str, second: str, media: Tuple[str, str]):
    one, notes = find_title(source, first, media[0])
    two, more = find_title(source, second, media[1])
    a, b = roles_by_person(source, one), roles_by_person(source, two)
    if not a or not b:
        raise LookupFailed(f"lists no cast for {(two if a else one)['title']!r}")
    shared = [{"name": name, "first": brief(roles), "second": brief(b[key][1])} for key, (name, roles) in a.items() if key in b]
    return shared, [one["link"], two["link"]], notes + more


def titles_by_id(source, person_id: Any) -> Dict[Any, Tuple[dict, List[str], int]]:
    """Leaves out talk shows, documentaries and so on, where someone appears as themselves."""
    titles: Dict[Any, Tuple[dict, List[str], int]] = {}
    for found, role, votes in source.titles_of(person_id):
        if AS_THEMSELVES.match(role):
            continue
        roles = titles.setdefault((found["media"], found["title_id"]), (found, [], votes))[1]
        if role and role not in roles:
            roles.append(role)
    return titles


def shared_titles(source, first: str, second: str, _media):
    sides, links, notes = [], [], []
    for name in (first, second):
        people = source.people(name)
        if not people:
            raise LookupFailed(f"has nobody called exactly {name!r}")
        if len(people) > 1:
            notes.append(f"{source.name} has {len(people)} people called {name}. Check the link is the right one.")
        sides.append([(link, titles_by_id(source, person_id)) for person_id, _, link in people[:MAX_NAMESAKES]])
    shared = []
    for one_link, a in sides[0]:
        for two_link, b in sides[1]:
            both = [k for k in a if k in b] if one_link != two_link else []
            if both:
                links += [link for link in (one_link, two_link) if link not in links]
            shared += [{"votes": a[k][2], "name": a[k][0]["title"], "year": a[k][0]["year"], "media": a[k][0]["media"],
                        "link": a[k][0]["link"], "first": brief(a[k][1]), "second": brief(b[k][1])} for k in both]
    shared.sort(key=lambda s: -s.pop("votes"))
    return shared, links or [side[0][0] for side in sides], notes


def merge(per_source: List[Tuple[str, List[dict]]]) -> List[dict]:
    """One entry per person or title, naming every source that lists it. TMDB's order is by fame, so it leads."""
    merged: Dict[tuple, dict] = {}
    for source, entries in sorted(per_source, key=lambda p: p[0] != "TMDB"):
        for entry in entries:
            key = (plain(entry["name"]), entry.get("year"), entry.get("media"))
            if key in merged:
                if source not in merged[key]["sources"]:
                    merged[key]["sources"].append(source)
            else:
                merged[key] = {**entry, "sources": [source]}
    return list(merged.values())


def shared_cast(kind: str, first: str, second: str, media_first: str = "", media_second: str = "") -> Dict[str, Any]:
    first, second = (first or "").strip(), (second or "").strip()
    linked = {from_link(t)[0] for t in (first, second)} - {""} if kind == "titles" else set()
    problem = None
    if kind not in KINDS:
        problem = f"kind must be one of: {', '.join(KINDS)}."
    elif not plain(first) or not plain(second):
        problem = "Give two titles or two people."
    elif plain(first) == plain(second) and media_first == media_second:
        problem = "Those are the same. Give two different ones."
    elif not {media_first, media_second} <= {"", "movie", "tv"}:
        problem = "media must be 'movie' or 'tv'."
    elif len(linked) > 1:
        problem = "Use links from the same site for both titles."

    if linked:
        chosen = [s for s in SOURCES if s.name in linked]
    elif kind == "people":
        chosen = list(SOURCES)
    else:
        # As in fact_check, TVmaze is only asked when both are known to be TV.
        chosen = [s for s in SOURCES if len(s.media) > 1 or media_first == media_second == "tv"]
    look, what = (shared_people, "cast member") if kind == "titles" else (shared_titles, "title")

    reports: List[dict] = []
    answers: List[Tuple[str, List[dict]]] = []
    options: List[dict] = []
    suggestions: List[str] = []
    asked = set()
    for source in [] if problem else chosen:
        report = {"source": source.name, "links": []}
        try:
            shared, report["links"], notes = look(source, first, second, (media_first, media_second))
            warning = source.warning() if hasattr(source, "warning") else None
            answers.append((source.name, shared))
            suggestions += notes + ([warning] if warning else [])
            report["message"] = f"{source.name} lists {len(shared)} shared {what}{'' if len(shared) == 1 else 's'}."
            asked.add(source.name)
        except NeedsChoice as e:
            options += e.options
            report["message"] = f"{source.name} {e}."
            asked.add(source.name)
        except LookupFailed as e:
            report["message"] = f"{source.name} {e}."
        except (KeyError, TypeError, AttributeError, IndexError):
            report["message"] = f"{source.name} sent a reply in a form this tool doesn't know."
        reports.append(report)

    found = merge(answers)
    if problem:
        message = problem
    elif found:
        message = f"Found {len(found)} shared {what}{'' if len(found) == 1 else 's'}."
        if len(found) > MAX_SHOWN:
            suggestions.append(f"Only the first {MAX_SHOWN} are shown.")
        suggestions.append("Check any you use against two sources.")
        if kind == "titles" and len(found) > 1:
            suggestions.append("More than one person fits, so a question asking who was in both needs more detail.")
    elif answers:
        message = f"No shared {what} found. The lists have gaps, so that doesn't prove there is none."
    else:
        message = "Can't tell: no source could compare them."
    if options:
        suggestions.append("Pick the right title and run it again with its link in place of the title.")
    return {
        "success": bool(answers),
        "message": message,
        "data": {
            "shared": found[:MAX_SHOWN],
            "total": len(found),
            "sources": reports,
            "options": options,
            "attribution": [s.credit for s in SOURCES if s.name in asked],
        },
        "violations": [],
        "suggestions": suggestions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Find who was in both titles, or which titles two people share.")
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("first", help='a title, such as "Aladdin (1992)", its link, or a person')
    parser.add_argument("second")
    parser.add_argument("--media-first", default="", choices=["", "movie", "tv"])
    parser.add_argument("--media-second", default="", choices=["", "movie", "tv"])
    print(json.dumps(shared_cast(**vars(parser.parse_args())), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
