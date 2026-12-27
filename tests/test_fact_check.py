"""fact_check, with replies copied from the real sites on 23 December 2026. No test goes online.

TVmaze: its API. TMDB: its public pages ("Roads to Vegas" wasn't seen there, so is assumed).
IMDb: small files in IMDb's published layout, with ids and some rows made up.
"""
import gzip
from unittest.mock import Mock

import pytest
import requests

from src import fact_check as fc
from src import imdb_files

ROADS = {2: "Road to Rhode Island", 3: "Road to Europe", 5: "Road to Rupert", 7: "Road to Germany",
         8: "Road to the Multiverse", 9: "Road to the North Pole", 11: "Roads to Vegas", 14: "Road to India"}
SMB3 = "The Adventures of Super Mario Bros. 3"
ALADDINS = [{"id": i, "title": "Aladdin", "release_date": "1992-01-01"} for i in (812, 343693, 357528)]


def maze_show(i, name, premiered):
    return {"show": {"id": i, "name": name, "premiered": premiered, "url": f"https://www.tvmaze.com/shows/{i}/x"}}


MAZE = {
    "/search/shows": {
        "family guy": [maze_show(84, "Family Guy", "1999-01-31"),
                       maze_show(80348, "Family Guy Hulu Exclusives", "2024-10-14")],
        SMB3.lower(): [maze_show(4482, SMB3, "1990-09-08")],
        "aladdin": [maze_show(5307, "Aladdin", "1994-02-06")],
    },
    "/shows/84/episodes": [{"season": s, "number": 1, "name": n} for s, n in ROADS.items()],
    # TVmaze really does say Danny Wells here. TMDB and IMDb say Tony Rosato.
    "/shows/4482/cast": [{"person": {"name": p}, "character": {"name": c}, "self": False, "voice": True}
                         for p, c in [("Danny Wells", "Luigi"), ("Walker Boone", "Mario")]],
}
TMDB = {
    "/search/movie": {"aladdin": ALADDINS,
                      "toy story": [{"id": 862, "title": "Toy Story", "release_date": "1995-11-22"}]},
    "/search/tv": {SMB3.lower(): [{"id": 14396, "name": SMB3, "first_air_date": "1990-09-08"}],
                   "family guy": [{"id": 1434, "name": "Family Guy", "first_air_date": "1999-01-31"}]},
    "/movie/812": ALADDINS[0],
    "/movie/357528": ALADDINS[2],
    "/movie/812/credits": {"cast": [
        {"name": "Scott Weinger", "character": "Aladdin (voice)"},
        {"name": "Robin Williams", "character": "Genie / Peddler (voice)"},
        {"name": "Brad Caleb Kane", "character": "Aladdin (singing voice)"}]},
    "/movie/357528/credits": {"cast": [{"name": "Kenny Andrews", "character": "Ring Genie (voice)"}]},
    "/tv/14396/aggregate_credits": {"cast": [
        {"name": n, "roles": [{"character": c}]}
        for n, c in [("Walker Boone", "Mario (voice)"), ("Tony Rosato", "Luigi (voice)")]]},
    "/tv/1434": {"id": 1434, "seasons": [{"season_number": n} for n in ROADS]},
    **{f"/tv/1434/season/{s}": {"episodes": [{"episode_number": 1, "name": n}]} for s, n in ROADS.items()},
}


@pytest.fixture(autouse=True)
def sites(monkeypatch, tmp_path):
    """TVmaze works, TMDB has a token, and there is no IMDb copy."""
    def maze(self, path, **params):
        return MAZE[path].get(params["q"].lower(), []) if path == "/search/shows" else MAZE[path]

    def tmdb(self, path, **params):
        if not path.startswith("/search/"):
            return TMDB[path]
        year = params.get("primary_release_year") or params.get("first_air_date_year")
        hits = [i for i in TMDB[path].get(params["query"].lower(), [])
                if not year or str(year) in (i.get("release_date") or i.get("first_air_date"))]
        return {"results": hits, "total_pages": 1}

    monkeypatch.setattr(fc.TVmaze, "get", maze)
    monkeypatch.setattr(fc.TMDB, "get", tmdb)
    monkeypatch.setenv("A3T_IMDB_DB", str(tmp_path / "imdb.sqlite"))


@pytest.fixture
def no_tmdb(monkeypatch):
    monkeypatch.setattr(fc.TMDB, "get", Mock(side_effect=fc.LookupFailed("has no token set")))


@pytest.fixture
def imdb(tmp_path):
    """Build a real copy from tiny files."""
    def write(name, *lines):
        with gzip.open(tmp_path / f"{name}.tsv.gz", "wt", encoding="utf-8") as f:
            f.write("\n".join("\t".join(line) for line in (("header",),) + lines) + "\n")

    def basics(i, kind, name, year, genres):
        return (i, kind, name, name, "0", year, "\\N", "\\N", genres)

    write("title.basics",
          basics("tt1", "movie", "Aladdin", "1992", "Adventure,Animation"),
          basics("tt2", "tvSeries", SMB3, "1990", "Animation"),
          basics("tt3", "tvEpisode", 'An "Odd" One', "1990", "Animation"),
          basics("tt4", "movie", "Aladdin", "2019", "Adventure"),
          basics("tt5", "videoGame", SMB3, "1990", "Animation"))
    write("title.episode", ("tt3", "tt2", "1", "7"), ("tt9", "tt8", "1", "1"))
    write("title.principals",
          ("tt1", "1", "nm1", "actor", "\\N", '["Genie","Peddler"]'),
          ("tt1", "2", "nm9", "director", "\\N", "\\N"),
          ("tt2", "1", "nm2", "actor", "\\N", '["Luigi"]'))
    write("name.basics", ("nm1", "Robin Williams"), ("nm2", "Tony Rosato"), ("nm9", "Someone Else"))
    return imdb_files.build(tmp_path, imdb_files.database_path())


def check(**question):
    result = fc.fact_check(**question)
    return result["data"]["verdict"], result


def test_every_demo_question():
    verdicts = [check(**question)[0] for _, question in fc.DEMO]
    assert verdicts == [fc.SUPPORTS, fc.CANT_TELL, fc.SUPPORTS, fc.SUPPORTS, fc.CANT_TELL, fc.CONFLICTS]


def test_sources_that_disagree_are_reported_and_not_settled():
    verdict, result = check(**fc.MARIO, character="Luigi", answer="Tony Rosato")
    assert verdict == fc.CANT_TELL and "disagree" in result["message"]
    assert {s["source"]: s["verdict"] for s in result["data"]["sources"]} == {
        "TVmaze": fc.CONFLICTS, "TMDB": fc.SUPPORTS, "IMDb": "not asked"}


def test_tv_works_with_no_key_and_says_one_source_is_not_enough(no_tmdb):
    verdict, result = check(**fc.DEMO[0][1])
    assert verdict == fc.SUPPORTS and any("Only one source" in s for s in result["suggestions"])


def test_film_falls_back_to_the_offline_copy(no_tmdb, imdb):
    assert check(**fc.GENIE)[0] == fc.SUPPORTS


def test_offline_copy_holds_only_what_is_needed(imdb):
    assert imdb == {"titles": 2, "episodes": 1, "people": 2}
    verdict, result = check(kind="episodes", title=SMB3, source="IMDb", answer='An "Odd" One')
    assert verdict == fc.SUPPORTS and result["data"]["sources"][0]["evidence"] == ['S1E7 An "Odd" One']


def test_failed_build_keeps_the_old_copy(imdb, tmp_path):
    (tmp_path / "name.basics.tsv.gz").write_bytes(b"not a gzip file")
    with pytest.raises(OSError):
        imdb_files.build(tmp_path, imdb_files.database_path())
    assert check(**fc.GENIE, source="IMDb")[0] == fc.SUPPORTS
    assert not list(tmp_path.glob("*.part"))


def test_old_or_damaged_copy_is_mentioned(imdb, monkeypatch):
    monkeypatch.setattr(fc, "IMDB_STALE_DAYS", -1)
    assert any("days old" in s for s in check(**fc.GENIE, source="IMDb")[1]["suggestions"])
    imdb_files.database_path().write_bytes(b"rubbish" * 500)
    assert "damaged" in check(**fc.GENIE, source="IMDb")[1]["data"]["sources"][0]["message"]


def test_a_film_is_never_checked_against_a_series_of_the_same_name(no_tmdb):
    """TVmaze has an Aladdin series whose Genie is someone else."""
    question = {k: v for k, v in fc.GENIE.items() if k != "media"}
    result = check(**question)[1]
    assert "TVmaze" not in [s["source"] for s in result["data"]["sources"]]
    assert any("film or a TV series" in s for s in result["suggestions"])


def test_titles_sharing_a_name_and_year_are_offered_not_guessed():
    result = check(**fc.GENIE, year=1992)[1]
    assert {o["title_id"] for o in result["data"]["options"]} == {812, 343693, 357528}


def test_choosing_is_needed_even_if_another_source_has_one_match(imdb):
    assert check(**fc.GENIE, year=1992)[0] == fc.CANT_TELL


def test_second_right_answer_is_pointed_out():
    verdict, result = check(kind="cast", title="", media="movie", source="TMDB", title_id=812,
                            character="Aladdin", answer="Scott Weinger")
    assert verdict == fc.SUPPORTS and "Brad Caleb Kane" in result["suggestions"][0]


def test_similar_character_name_is_not_a_match():
    verdict, result = check(kind="cast", title="", media="movie", source="TMDB", title_id=357528,
                            character="Genie", answer="Robin Williams")
    assert verdict == fc.CANT_TELL and "Ring Genie" in result["data"]["sources"][0]["evidence"][0]


def test_right_actor_with_another_part_is_not_called_wrong():
    assert check(**fc.MARIO, source="TMDB", character="Mario", answer="Tony Rosato")[0] == fc.CANT_TELL


def test_forgotten_episode_is_pointed_out():
    verdict, result = check(kind="episodes", title="Family Guy", containing="Road", answer=list(ROADS.values())[:-1])
    assert verdict == fc.CANT_TELL and "Road to India" in result["suggestions"][0]


@pytest.mark.parametrize("year,verdict", [("1995", fc.SUPPORTS), ("1996", fc.CANT_TELL), ("1999", fc.CONFLICTS)])
def test_year(year, verdict):
    assert check(kind="year", title="Toy Story", media="movie", answer=year)[0] == verdict


@pytest.mark.parametrize("question", [
    dict(kind="wrestling", title="A", answer="B"), dict(kind="cast", title="A", answer="B"),
    dict(kind="year", title="A", answer=[]), dict(kind="year", title="", answer="1999", title_id=1),
    dict(kind="year", title="A", answer="1999", media="movie", source="TVmaze"),
    dict(kind="episodes", title="A", answer="B", media="movie"), dict(kind="year", title="A", answer="1999", source="X"),
])
def test_bad_input_fails_clearly(question):
    verdict, result = check(**question)
    assert verdict == fc.CANT_TELL and not result["success"] and not result["data"]["sources"]


@pytest.mark.parametrize("reply", [Mock(status_code=401), Mock(status_code=429), Mock(status_code=500),
                                   Mock(status_code=200, json=Mock(return_value={"unexpected": 1}))])
def test_errors_never_look_like_a_wrong_answer_or_show_the_token(monkeypatch, reply):
    monkeypatch.undo()
    monkeypatch.setenv("A3T_IMDB_DB", "/nonexistent/imdb.sqlite")
    monkeypatch.setenv("TMDB_ACCESS_TOKEN", "secret-token")
    monkeypatch.setattr(requests, "get", Mock(return_value=reply))
    result = fc.fact_check("cast", SMB3, "Tony Rosato", "Luigi", media="tv")
    assert result["data"]["verdict"] == fc.CANT_TELL
    assert "secret-token" not in str(result)
