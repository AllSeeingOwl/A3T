# Playable decks from the sheet's Linked Chains: design

**Status:** approved on 27 December 2026 and built. The chain A deck passed every check, but the owner is holding it back while more questions are written, so it is not in the game.

**Intent.** The website only plays three built-in decks, none of which use the question sheet.
Finished chains in the sheet's Linked Chains tab should become decks people can play, on the
classic board and in the phones-and-TV version.

## Agreed

- The owner keeps building chains in the Linked Chains tab.
- A tool turns a finished chain into a deck in the game's existing format.
- It refuses a deck that contains both halves of a pair (the sheet's Pair column).
- The owner looks over each deck before it goes live. The three built-in decks stay.
- Chain A is first.

**Non-goals.** Random or live picking from Supabase; storing pairs in Supabase; building chains
automatically; changing scoring, steals, Red Cards or the look of the board.
**Anti-goals.** An unticked question reaching players; a deck the tool quietly "fixed"; the
built-in decks changing.

## Approaches

1. **A tool that writes decks into the game's deck file (chosen).** The board and the phones
   version already read that file, and its tests already check links, sources and categories.
   A new deck needs a new release of the site.
2. The game loads chains from Supabase while running. New decks would appear without a release,
   but chains would have to be synced too, the free server's sleep would delay the lobby, and
   there would be no look-over before a deck goes live.
3. Pairs in Supabase only. Nothing players see would change.

## How it works

1. **A new `Decks` tab in the sheet**, one row per card: Deck, Description, Chain, Card, Card
   Theme, List Question ID. This holds what a chain doesn't: names, and the list question that
   can end a card. The list question is optional: only two of the six built-in cards have one.
2. **The tool reads a downloaded copy of the sheet** (Master Database, Linked Chains, Decks) and
   splits the chain into cards of three.
3. **It checks everything, lists every problem at once, and writes nothing if there are any:**
   - every question exists, is ticked, and has two sources, the second not Wikipedia;
   - each link is in the question and in the last answer;
   - each card has one Animation, one Video Games and one Wrestling question;
   - no question appears twice, and no deck has both halves of a pair, list questions included;
   - the chain divides into threes, and no question contains its own answer.
4. **It writes the deck** to `src/data/defaultDecks.json`, after the built-in ones. Running it
   again replaces only that chain's deck.
5. **It prints the deck in plain English** for the owner to look over before release.

## Chain A

It has 15 questions, but its first two cards don't have one question from each category. Three
questions already in the sheet fix that:

| Step | Now | Change to | Link |
|---|---|---|---|
| 1 | Q-0193 (Sam) | Q-0580 (Bruno Sammartino) | start |
| 2 | Q-0007 (Max) | same, played as Animation | Sam = Sammartino |
| 3 | Q-0174 (Life is Strange; Chloe) | same | Max |
| 4 | Q-0420 (A mannequin head) | Q-0686 (Gordon Freeman) | Life |
| 5 | Q-0258 (A gold coin) | Q-0222 (He is Riley's grandfather) | Freeman |
| 6 | Q-0294 (Dusty Rhodes) | same | father = grandfather |
| 7-15 | | same | same |

The three questions taken out go back to the pool.

## Calls made while writing this up

- A question in two categories, such as `Video Games / Animation`, counts as whichever its card
  needs.
- "(accept X)" in an answer becomes the board's "Also accept" line. The rest of the answer is
  kept as written.
- A linked question is worth 1 point and a list question 3, as in the built-in decks. The number
  of list answers needed comes from the question ("Name five...").
- 10 to 20 questions is a warning, not a refusal, because two built-in decks have three.
- The pair check is also added to the deck tests, using sheet IDs stored with each question.

## Left to the builder

The tool's name and language, the layout of its report, and its tests.
