# Claude Cloud Environment Backup

A copy of the settings of the **A3T** cloud environment, which Claude Code sessions use to check
questions. If the environment is lost, use this page to make it again.

This is only a copy: changing it doesn't change the environment. **Last matched: 29 December 2026.**

## Settings

| Setting | Value |
| --- | --- |
| Name | A3T |
| Who can use it | Personal (owner only) |
| Network access | Limited, with the sites below |
| Package managers | Allowed |
| MCP servers (connected tools) | Allowed |
| Setup script | None |
| Environment variables | None |
| Network secret | TMDB Read Access Token, for `api.themoviedb.org`, in the `Authorization` header |

**This repository is public: never put a token, key or password on this page.**

## Making it again

1. In Claude Code on the web, open the cloud environment menu in the session's title bar and add an environment.
   [Anthropic's guide](https://code.claude.com/docs/en/cloud-environments) has the current steps.
2. Copy the settings above, and paste the list below into **Allowed domains**.
3. Get the TMDB token from [your TMDB settings](https://www.themoviedb.org/settings/api). Use the long
   **API Read Access Token**. Save it under **Network secrets**, not as an environment variable.
4. Start a new session and run `TMDB_ACCESS_TOKEN=placeholder python3 -m src.fact_check --demo`. The word
   "placeholder" is meant to be there: the real token is added on the way out. TMDB should give answers.

You can also ask Claude to do it from this page. You will be asked to approve the settings, and
you enter the token yourself.

## Allowed sites (94)

Being on this list only means Claude can open the site. It doesn't make it a good source: see
[Fact-check sources](./FACT_CHECK_SOURCES.md). Some of these sites block automated visits anyway.

```text
411mania.com
a3t-api.onrender.com
www.allelitewrestling.com
www.animecharactersdatabase.com
www.animenewsnetwork.com
api.igdb.com
api.tvmaze.com
www.awn.com
www.bcdb.com
www.beano.com
www.behindthevoiceactors.com
books.google.com
www.britannica.com
www.bubbleblabber.com
www.cagematch.net
www.cartoonbrew.com
www.cbr.com
collider.com
www.comedy.co.uk
comicbook.com
comicsuk.co.uk
comicvine.gamespot.com
d23.com
datasets.imdbws.com
ddragon.leagueoflegends.com
www.denofgeek.com
diablo.fandom.com
www.discogs.com
en.wikipedia.org
www.espn.com
www.fightful.com
finalfantasy.fandom.com
gamebooks.org
gamefaqs.gamespot.com
gamerant.com
gamesdb.launchbox-app.com
www.gamespot.com
www.gamesradar.com
www.ggrecon.com
www.giantbomb.com
www.goodreads.com
graphql.anilist.co
www.imdb.com
www.inmusicalterms.com
jgeekstudies.org
journals.plos.org
kitsu.io
knowyourmeme.com
www.lambiek.net
www.leagueoflegends.com
left4dead.fandom.com
www.looper.com
mangalounge.com
www.mobygames.com
www.neoseeker.com
nickelodeon.fandom.com
ninjago.fandom.com
www.nintendo.com
nintendoeverything.com
www.nintendolife.com
www.njpw1972.com
www.onlineworldofwrestling.com
www.pcgamer.com
plannedallalong.blogspot.com
www.pokemon.com
pokemondb.net
www.postwrestling.com
residentevil.fandom.com
schedule.wttw.com
screenrant.com
www.serebii.net
sidequest.zone
www.slashfilm.com
www.smarkoutmoment.com
sonic.fandom.com
southpark.cc.com
spoiler.mx
www.sportskeeda.com
store.steampowered.com
www.superherodb.com
superluigibros.com
www.suplexdigest.com
www.thegamer.com
themushroomkingdom.net
www.thesmackdownhotel.com
www.thesportster.com
www.thetvdb.com
www.timeextension.com
totallyspies.free.fr
www.tvmaze.com
wegotthiscovered.com
wrestletalk.com
www.wrestlinginc.com
www.wwe.com
```
