# Chains to Decks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A command that turns one chain in the owner's question sheet into a playable deck, or lists everything wrong with it.

**Architecture:** `src/chain_decks.py` holds plain functions: read the workbook, build and check a deck, put it in the deck list. `scripts/chain_to_deck.py` is a thin command around them that prints the result. The website and the rooms server already read `src/data/defaultDecks.json`, so neither changes.

**Tech Stack:** Python 3.10, openpyxl, pytest; the existing Vitest deck tests.

**Spec:** `docs/superpowers/specs/2026-12-27-chains-to-decks-design.md`

## Global Constraints

- List every problem at once; write nothing if there are any. Never fix a question quietly.
- The three built-in decks (`uk-invasion-01`, `robots-and-rebel-01`, `unbroken-chain-01`) never change.
- Reuse `src/validators.py` (`check_answer_link`, `parse_link`, `normalize_domain`, `_answers_asked_for`) and `src/csv_parser.py` (`parse_list_answer`).
- Linked questions are worth 1 point, list questions 3. Fewer than 10 or more than 20 linked questions is a warning, not a problem.
- Messages are plain English and name the step and the question ID, e.g. `Step 4 (Q-0420): not ticked`.
- Never commit the owner's workbook. Tests build their own small one.
- Deck file format: `json.dumps(decks, indent=2, ensure_ascii=False) + "\n"`, which reproduces today's file exactly.

## Review Focus

1. The sheet copy has no `Decks` tab, or no rows for the chain: say so plainly, no traceback. (Task 1)
2. An answer cell holds a number, such as `1998`, not text: treat it as `"1998"`. (Task 1)
3. The link is only in the answer's "(accept X)" part, which the board moves out of the answer: report it, since players would never see it. (Task 2)
4. Two chain rows share a step, or a step is missing: report it instead of guessing the order. (Task 2)
5. A card theme gives away an answer on its own card, since the board shows the theme throughout: report it. (Task 2)

## Files

- Create `src/chain_decks.py`, `scripts/chain_to_deck.py`, `tests/test_chain_decks.py`
- Modify `requirements.txt` (`openpyxl>=3.1.0` under "Testing & Quality"), `src/types/game.ts`, `src/data/defaultDecks.test.ts`, `docs/Question-Writer-Guidelines.md`
- Modify `src/data/defaultDecks.json` in Task 4 only, by running the command

---

### Task 1: Read the workbook

**Interfaces, produced:**

```python
class SheetError(Exception): ...          # message is shown to the owner as is

@dataclass
class Sheet:
    questions: dict[str, dict[str, Any]]  # by ID; keys are the sheet's own headers
    chains: list[dict[str, Any]]          # Linked Chains rows with an ID
    decks: list[dict[str, Any]]           # Decks rows with a Chain

def read_sheet(path: str | Path) -> Sheet
```

Open with `data_only=True, read_only=True`. Find columns by header, not position. Text is
stripped and empty cells are `""`; whole-number cells become `int`-style text (`1998.0` → `"1998"`),
except `Step` and `Card`, which become `int`. `Safety Checks Passed` stays `bool`. Ignore the
formula columns in Linked Chains: only `Chain`, `Step`, `ID` and `The Link` are read.

- [ ] **Step 1: Write failing tests**, with a `make_sheet(tmp_path, questions, chains, decks)` helper that saves a real workbook with the three tabs and a six-question valid chain `Z`.
  - `test_reads_the_three_tabs`: IDs, a link and a deck row come back; `Step` is `1`, not `1.0`.
  - `test_number_answers_become_text`: an answer cell of `1998` gives `"1998"`.
  - `test_missing_tab_is_explained`: no `Decks` tab raises `SheetError` with `The sheet has no "Decks" tab`.
  - `test_missing_column_is_explained`: Decks without `Card Theme` raises `SheetError` with `The "Decks" tab has no "Card Theme" column`.
- [ ] **Step 2:** `pytest tests/test_chain_decks.py -v`. Expected: import error.
- [ ] **Step 3:** Implement `read_sheet`; add openpyxl to `requirements.txt`.
- [ ] **Step 4:** Same command. Expected: PASS.
- [ ] **Step 5:** Commit `feat: read chains and decks from a copy of the sheet`.

### Task 2: Build and check a deck

**Interfaces.** Consumes `Sheet`. Produces:

```python
@dataclass
class Result:
    deck: dict[str, Any] | None   # None when there are problems
    problems: list[str]
    warnings: list[str]

def build_deck(sheet: Sheet, chain: str) -> Result
```

**Deck shape** (as in the built-in decks, plus `sheetId` and `pairId`):
- `deckId` is `chain-` + the chain letter in lower case; cards are `chain-a-001`, `chain-a-002`...
- `category` is Animation, Video Games or Pro Wrestling. A question in two categories takes the one its card needs: try the combinations until the three are all different.
- `answer` is the sheet's answer without `(accept X)`; `acceptedVariants` holds each `X`.
- `link` is the word in this question; `linkFrom` is set only when it differs. Step 1 has neither.
- `sources` is the Source cell split on line breaks. `pairId` is the Pair cell, left out when empty.
- `bridgeLinkExplanation` is built from the card's links: `Bruno Sammartino > Sam. Max > Max.` (last answer > link).
- With no list question, `listQuestion` is the same disabled block the built-in decks use.
- With one, `correctItems` is `parse_list_answer(answer)`, `requiredToPass` is `_answers_asked_for(question)` or the number of items, `listCategory` is its first category.

- [ ] **Step 1: Write failing tests.** Each changes one thing in the valid chain and asserts on `problems`.
  - `test_builds_a_deck`: full expected dict for card 1, including a `Video Games / Animation` question placed as Animation, an `(accept X)` answer, and a `word = Word` link.
  - `test_builds_a_list_question`: "Name three of the five..." with `Any three of: A, B, C, D, E` gives 5 items, `requiredToPass` 3, `points` 3.
  - `test_reports_every_problem_at_once`: two faults in different steps give two problems and `deck is None`.
  - Parametrised `test_refuses`, one case each: unknown ID; not ticked; one source; second source Wikipedia; both sources the same site; link not in the question; link not in the last answer; link only in the last answer's `(accept X)`; card without all three categories; repeated question; both halves of a pair; a pair split between a linked and a list question; question count not divisible by three; duplicate step; missing step; question containing its own answer; a `List Question` used as a linked step; a `Standard` question used as the list question; a list question asking for more answers than it has; no Decks rows for the chain; card numbers not 1 to n; two different deck names; blank deck name, description or theme; theme containing an answer from its card.
  - `test_short_chain_only_warns`: six questions build, with one warning naming the 10 to 20 range.
- [ ] **Step 2:** Run; expected FAIL, `build_deck` not defined.
- [ ] **Step 3:** Implement. The source rule mirrors `src/utils/sources.ts`, including its full `WIKIPEDIA_LIKE` list. Check links against the answer as the board shows it, so after removing `(accept X)`. The pair check looks at the Pair cell from both sides. Deck name and description may be blank on every card but the first.
- [ ] **Step 4:** Run; expected PASS.
- [ ] **Step 5:** Commit `feat: build and check a deck from a chain`.

### Task 3: The command, and the deck tests

**Interfaces.** Consumes `read_sheet`, `build_deck`. Produces:

```python
def put_deck(decks: list[dict], deck: dict) -> list[dict]   # replaces the same deckId in place, else appends
def describe(deck: dict) -> str                             # the look-over text
# scripts/chain_to_deck.py
def main(argv: list[str] | None = None) -> int              # 0 written or fine, 1 problems
```

Usage: `python scripts/chain_to_deck.py SHEET.xlsx A [--check] [--decks-file PATH]`. `--check`
prints without writing. `describe` lists the deck name and description, then for each card its
theme and, for each question, its ID, category, text, answer, variants and link, then the list question.

- [ ] **Step 1: Write failing tests**, using `--decks-file` on a copy in `tmp_path`.
  - `test_adds_the_deck_after_the_built_in_ones`: the first three decks are unchanged and the new one is last.
  - `test_running_it_again_replaces_only_that_deck`: run, change a theme, run again: still four decks, in the same order.
  - `test_problems_write_nothing`: returns 1, the file's bytes are unchanged, every problem is printed.
  - `test_check_writes_nothing`: returns 0, bytes unchanged, deck printed.
  - `test_sheet_error_is_printed_plainly`: returns 1, no traceback.
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3:** Implement. In `src/types/game.ts` add optional `sheetId?: string; pairId?: string;` to `Question` and `ListQuestion`. In `defaultDecks.test.ts` add `it('never has both halves of a pair or the same question twice')`, over linked and list questions that have a `sheetId`.
- [ ] **Step 4:** `pytest tests/test_chain_decks.py -v`, `npx vitest run`, `npm run typecheck`. Expected: all pass.
- [ ] **Step 5:** Add a short "Turning a chain into a deck" section to `docs/Question-Writer-Guidelines.md`: the Decks tab's six columns, cards of three, and that a deck is looked over before release. Commit `feat: command to turn a chain into a deck`.

### Task 4: Chain A

Needs the owner's `Decks` tab and the three swaps in the sheet.

- [ ] **Step 1:** Download a fresh sheet copy to the scratchpad. Run with `--check`. Expected: no problems. If there are any, stop and give the owner the list.
- [ ] **Step 2:** Run without `--check`. `git diff --stat` shows only `src/data/defaultDecks.json`, with additions only.
- [ ] **Step 3:** Run the full checks: `pytest tests/`, `npx vitest run`, `npm run typecheck`, `npm run lint`, `npm run build`.
- [ ] **Step 4:** Play the deck from start to finish in a browser on the classic board, and with a host and a phone in the phones-and-TV version. Take screenshots of the lobby and of one linked question.
- [ ] **Step 5:** Commit `feat: add the deck made from chain A` and push. Send the owner the look-over text and screenshots. **Nothing goes live until they approve the deck**; no pull request unless they ask.
