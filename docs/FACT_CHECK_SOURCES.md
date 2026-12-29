# Fact-check sources

Where to check an answer, and what to use if that source is down or has no answer. Every question
still needs two independent sources: see [Check Every Answer Twice](Question-Writer-Guidelines.md).
Checked on 23 December 2026 (BCDB on 27 December). Free tiers change, so check a site's terms before relying on it.

## Which to use

| Topic | First | Backup | Last resort |
| --- | --- | --- | --- |
| TV cartoons | TMDB | TVmaze or BCDB | IMDb files |
| Animated films | TMDB | OMDb or BCDB | IMDb files |
| Anime | AniList | Kitsu | Anime News Network |
| Video games | IGDB | LaunchBox file | MobyGames website |
| Wrestling matches | Cagematch website | ProFightDB copy | WWE.com or news sites |
| Comics | Comic Vine | Metron | Grand Comics Database |
| Plot, dialogue, storylines | Official site | News and specialist sites | None: a fan wiki can only be an extra link |

## What `fact_check` uses

It asks every source that is set up and compares them. If they disagree it says so and doesn't choose.

| Source | Covers | Setup |
| --- | --- | --- |
| [TVmaze](https://www.tvmaze.com/api) | TV only | None. CC BY-SA 4.0: credit it and link back |
| [TMDB](https://www.themoviedb.org/settings/api) | Films and TV | Free token in `TMDB_ACCESS_TOKEN`. Non-commercial only |
| [IMDb files](https://data.imdb.com/non-commercial-datasets) | Animated films and TV | Run `python3 -m src.imdb_files`. Personal, non-commercial use; never commit or publish the copy |

The IMDb copy works offline. It lists only the main cast of each title, so a missing name proves nothing.
Run the command again to refresh it.

**Why it compares:** on the day this was written, TVmaze credited Luigi in *The Adventures of Super Mario
Bros. 3* to Danny Wells. TMDB and IMDb credit Tony Rosato. Danny Wells was Luigi in the series before it.

## What `shared_cast` does

It uses the same three sources to look for overlaps:

```bash
python3 -m src.shared_cast titles "Aladdin (1992)" "Robots (2005)" --media-first movie --media-second movie
python3 -m src.shared_cast people "Tom Kenny" "Tara Strong"
```

- **Two titles:** everyone credited in both. Use it on "who was in both?" questions to look for a second right answer.
- **Two people:** the films and series they share, best known first. Use it to find links between questions.

If a title is ambiguous it lists the choices: run it again with the right one's link in place of the title.
It covers cast, not crew, and every source has gaps, so an empty list proves nothing. Treat a result as a lead
and check it against two sources as usual.

## Others, not connected

| Source | Good for | Key | Note |
| --- | --- | --- | --- |
| [BCDB](https://www.bcdb.com/) | Cartoon voice casts, characters, dates, episodes | No | Website only. Takes some data from TMDB, so not independent of it. Releases from 2020 are still being added |
| [OMDb](https://www.omdbapi.com/) | Films and TV | Free | 1,000 requests a day |
| [AniList](https://docs.anilist.co/) | Anime and manga | No | Limited to 30 requests a minute for now |
| [Kitsu](https://kitsu.docs.apiary.io/) | Anime and manga | No | |
| [IGDB](https://api-docs.igdb.com/) | Video games | Free, through Twitch | Non-commercial only |
| [LaunchBox](https://gamesdb.launchbox-app.com/Metadata.zip) | Video games, offline | No | One file, rebuilt daily |
| [Speedrun.com](https://github.com/speedruncom/api) | Speedrun records | No | Records change: put a date in the question |
| [ProFightDB copy](https://www.kaggle.com/datasets/alexdiresta/all-wwe-and-wwf-matches-from-4301979-to-92523) | WWE, WCW, ECW, NXT results | No | January 2026 snapshot |
| [Ringside](https://www.kaggle.com/datasets/theodorerubin/ringside-wrestling-archive) | Results from 1980 | No | Built from Cagematch and ProFightDB, so not independent of either |
| [TheSportsDB](https://www.thesportsdb.com/documentation) | Wrestling show dates | Shared key `123` | Volunteer-run |
| [Comic Vine](https://comicvine.gamespot.com/api/documentation) | Comics | Free | Non-commercial only |
| [Wayback Machine](https://archive.org/help/wayback_api.php) | Saving a copy of a source page | No | |

## Don't use as proof

- **Wikidata:** the two-source rule treats it as Wikipedia, so it can't be the second source.
- **Open Trivia DB:** its questions are written by users.
- **"WWE Match Analytics Dataset (100K Records)" on Kaggle:** the matches are invented.
- **Jikan:** its public service closed on 1 October 2026.
- **Giant Bomb's API:** listed as unavailable. **MobyGames' API** is paid; its website is free to read.
