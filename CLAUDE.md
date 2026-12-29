# Working in this repository

## Questions: check every answer twice

This applies whenever you create a question, change one, or are given one to check, including
questions the owner wrote. An owner-written question gets both passes too.

1. **First pass: Wikipedia.** Use it to find or write the question and answer. For a question that
   is already written, look its answer up there.
2. **Second pass: a different site.** As a separate step, confirm the answer on an independent
   site, never Wikipedia or a copy of it (Wikiwand, Kiddle, Grokipedia, DBpedia and so on).
   Don't rely on memory. Prefer, in this order:
   - the official source (WWE.com, the game's studio or publisher, the film or TV company);
   - reference works and specialist databases (Britannica, IMDb, BCDB, MobyGames, Cagematch);
   - established news, games, film and wrestling sites.

   Avoid AI-written answer sites unless nothing better exists. BCDB (bcdb.com) covers cartoons, and
   takes some of its data from TMDB, so those two can't be a question's only sources.

   A fan wiki (Fandom, Bulbapedia, Mario Wiki and so on) or TV Tropes can be added as an extra link, after the two sources.
   It never counts as one of them.
3. **Look for a second right answer.** Ask what else a team could fairly argue for, and reword the
   question until only one answer fits. Check every detail in the question, not just the answer.
4. **Record both links**, Wikipedia first. Only record a page you found to support the answer.
   - Decks in `src/data/defaultDecks.json`: the question's `sources` list. The tests fail if a
     question or list question doesn't have two, or if the second is Wikipedia. Fan wikis aren't counted.
   - The A3T-Q&A-Database sheet: both links in the **Source** cell, one per line, then any fan wiki link last. Nothing checks
     this automatically.
5. **If the sources disagree, or there is no second source, don't use the question.** Tell the
   owner what each source says. Don't change the answer of a question they wrote without asking.

In the sheet, "Safety Checks Passed" should only be ticked once both links are there. Questions
ticked before this rule began (22 December 2026) stay in play while they are rechecked.

If Wikipedia has nothing on a fact, use two other independent sites.

## Questions: link every answer

Each question in a deck contains the last answer, a word from it, or a word that sounds like it.
See CHECK 8 in `docs/Question-Writer-Guidelines.md`.

## Cloud environment: keep the backup up to date

`docs/ENVIRONMENT.md` is a copy of the A3T cloud environment's allowed sites and settings. When you add or
remove a site, or change a setting, update the page and its date in the same session. The repository is
public, so never write a token or key there.
