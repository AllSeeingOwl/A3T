"""shared_cast, with small made-up replies in each site's layout. No test goes online."""
import gzip

import pytest

from src import fact_check as fc
from src import imdb_files
from src.shared_cast import shared_cast


def film(i, title, year, **extra):
    return {"id": i, "title": title, "release_date": f"{year}-01-01", **extra}


def credit(i, title, year, role, votes, **extra):
    return film(i, title, year, media_type="movie", character=role, vote_count=votes, **extra)


ALADDIN, OTHER_ALADDIN, ROBOTS = film(812, "Aladdin", 1992), film(343693, "Aladdin", 1992), film(9928, "Robots", 2005)
TMDB = {
    "/search/movie": {"aladdin": [ALADDIN, OTHER_ALADDIN], "robots": [ROBOTS], "empty": [film(5, "Empty", 2000)]},
    "/movie/812": ALADDIN,
    "/movie/9928": ROBOTS,
    "/movie/5/credits": {"cast": []},
    "/movie/812/credits": {"cast": [{"id": 1, "name": "Robin Williams", "character": "Genie (voice)"},
                                    {"id": 1, "name": "Robin Williams", "character": "Peddler (voice)"},
                                    {"id": 2, "name": "John Smith", "character": "Guard"}]},
    "/movie/9928/credits": {"cast": [{"id": 1, "name": "Robin Williams", "character": "Fender (voice)"},
                                     {"id": 3, "name": "John Smith", "character": "Lamp"}]},
    "/search/person": {"ann one": [{"id": 11, "name": "Ann One"}, {"id": 12, "name": "Ann One"}],
                       "bob two": [{"id": 21, "name": "Bob Two"}, {"id": 22, "name": "Bob Twofold"}]},
    "/person/11/combined_credits": {"cast": []},
    "/person/12/combined_credits": {"cast": [
        credit(100, "Obscure", 2001, "A", 3), credit(101, "Famous", 2002, "B", 9000),
        credit(102, "Chat Show", 2003, "Self - Host", 99999), credit(103, "Rude", 2004, "C", 50, adult=True)]},
    "/person/21/combined_credits": {"cast": [
        credit(i, t, y, "Selfish Giant", 1) for i, t, y in
        [(100, "Obscure", 2001), (101, "Famous", 2002), (102, "Chat Show", 2003), (103, "Rude", 2004)]]
        + [credit(101, "Famous", 2002, f"Role {n}", 1) for n in range(5)]},
}


@pytest.fixture(autouse=True)
def sites(monkeypatch, tmp_path):
    """TMDB has a token, TVmaze is down, and there is no IMDb copy."""
    def tmdb(self, path, **params):
        return {"results": TMDB[path].get(params["query"].lower(), [])} if path.startswith("/search/") else TMDB[path]

    def down(self, path, **params):
        raise fc.LookupFailed("couldn't be reached (Timeout)")

    monkeypatch.setattr(fc.TMDB, "get", tmdb)
    monkeypatch.setattr(fc.TVmaze, "get", down)
    monkeypatch.setenv("A3T_IMDB_DB", str(tmp_path / "imdb.sqlite"))


@pytest.fixture
def imdb(tmp_path):
    def write(name, *lines):
        with gzip.open(tmp_path / f"{name}.tsv.gz", "wt", encoding="utf-8") as f:
            f.write("\n".join("\t".join(line) for line in (("header",),) + lines) + "\n")

    write("title.basics", *[(i, "movie", n, n, "0", y, "\\N", "\\N", "Animation")
                            for i, n, y in [("tt1", "Aladdin", "1992"), ("tt2", "Robots", "2005")]])
    write("title.episode")
    write("title.principals", *[(t, "1", p, "actor", "\\N", "\\N") for t, p in
                                [("tt1", "nm1"), ("tt2", "nm1"), ("tt1", "nm2"), ("tt2", "nm2")]])
    write("name.basics", ("nm1", "Robin Williams"), ("nm2", "Zoë Example"))
    imdb_files.build(tmp_path, imdb_files.database_path())


def films(first="https://www.themoviedb.org/movie/812-aladdin", second="Robots (2005)"):
    return shared_cast("titles", first, second, "movie", "movie")


def test_finds_who_was_in_both_and_does_not_mix_up_people_with_the_same_name():
    result = films()
    assert result["data"]["shared"] == [{"name": "Robin Williams", "first": ["Genie (voice)", "Peddler (voice)"],
                                         "second": ["Fender (voice)"], "sources": ["TMDB"]}]
    assert result["data"]["sources"][0]["links"] == [
        "https://www.themoviedb.org/movie/812", "https://www.themoviedb.org/movie/9928"]


def test_an_ambiguous_title_is_offered_not_guessed():
    result = films(first="Aladdin (1992)")
    assert not result["success"] and {o["title_id"] for o in result["data"]["options"]} == {812, 343693}
    assert any("link" in s for s in result["suggestions"])


def test_sources_are_combined_and_a_second_answer_is_pointed_out(imdb):
    result = shared_cast("titles", "https://www.imdb.com/title/tt1/", "Robots", "movie", "movie")
    assert [p["name"] for p in result["data"]["shared"]] == ["Robin Williams", "Zoë Example"]
    assert any("More than one person" in s for s in result["suggestions"])
    TMDB_ONLY = films(first="Robots", second="https://www.themoviedb.org/movie/812")
    assert TMDB_ONLY["data"]["shared"][0]["sources"] == ["TMDB"]


def test_two_people_best_known_first_without_appearances_as_themselves():
    result = shared_cast("people", "Ann One", "Bob Two")
    assert [t["name"] for t in result["data"]["shared"]] == ["Famous", "Obscure"]
    assert result["data"]["shared"][0]["second"][-1] == "and 3 more"
    assert "votes" not in result["data"]["shared"][0]
    assert result["data"]["sources"][1]["links"] == [
        "https://www.themoviedb.org/person/12", "https://www.themoviedb.org/person/21"]
    assert any("2 people called Ann One" in s for s in result["suggestions"])


def test_people_in_the_offline_copy_ignore_accents_and_name_every_source(imdb):
    result = shared_cast("people", "Robin Williams", "zoe example")
    assert {t["name"] for t in result["data"]["shared"]} == {"Aladdin", "Robots"}
    assert result["data"]["shared"][0]["sources"] == ["IMDb"]


def test_an_empty_cast_list_is_not_reported_as_nobody_in_common():
    result = films(second="Empty")
    assert not result["success"] and "Can't tell" in result["message"]


def test_unknown_person_is_not_reported_as_nothing_in_common():
    assert "Can't tell" in shared_cast("people", "Ann One", "Nobody Atall")["message"]


def test_tvmaze_layout(monkeypatch):
    def show(i, name):
        return {"id": i, "name": name, "premiered": "1999-01-01", "url": f"https://www.tvmaze.com/shows/{i}/x"}

    def person(i, name, role):
        return {"person": {"id": i, "name": name}, "character": {"name": role}}

    replies = {
        "/shows/1": show(1, "One"), "/shows/2": show(2, "Two"),
        "/shows/1/cast": [person(7, "Pat", "A")], "/shows/2/cast": [person(7, "Pat", "B")],
        "/search/people": {n: [{"person": {"id": i, "name": n, "url": f"u{i}"}}] for i, n in [(7, "Pat"), (8, "Sam")]},
        **{f"/people/{i}/castcredits": [{"_embedded": {"show": show(1, "One"), "character": {"name": "A"}}}]
           for i in (7, 8)},
    }
    monkeypatch.setattr(fc.TVmaze, "get", lambda self, path, **p: replies[path][p["q"]] if "q" in p else replies[path])
    monkeypatch.delattr(fc.TMDB, "get")
    link = "https://www.tvmaze.com/shows/{}/x"
    assert shared_cast("titles", link.format(1), link.format(2))["data"]["shared"][0]["name"] == "Pat"
    assert shared_cast("people", "Pat", "Sam")["data"]["shared"][0]["name"] == "One"


@pytest.mark.parametrize("question", [
    ("crew", "A", "B"), ("titles", "A", ""), ("titles", "A", "a"), ("titles", "A", "B", "game"),
    ("titles", "https://www.themoviedb.org/movie/812", "https://www.imdb.com/title/tt1/"),
])
def test_bad_input_fails_clearly(question):
    result = shared_cast(*question)
    assert not result["success"] and not result["data"]["sources"]
