# Answer Links Implementation Plan

**Goal:** Every question in a deck picks up the answer before it, and the board lights up the link.

**Architecture:** Deck questions gain optional `link`, `linkFrom` and `source` fields. One small
helper finds the previous answer and splits text around the link; the board renders it. The Python
checker applies the same rule to rows from the sheet.

**Tech Stack:** React, Zustand, Vitest; Python, pytest.

**Spec:** `docs/superpowers/specs/2026-12-22-answer-links-design.md`

## Global Constraints

- The first question of a deck has no link; every later one does.
- Decks without links still play. List questions neither need nor pass on a link.
- `The Link` holds the word, or `word here = word in the last answer` for a sound-alike.

## Review Focus

- A scanned single card whose first question has a link but no last answer: nothing lit up.
- Link typed in a different case from the text: still found, shown in the text's own case.
- A link word that isn't in the text: text shown whole, no crash.
- A list question between two linked questions: the checker looks past it.
- One- or two-letter "links": the checker rejects them.

### Task 1: Decks and board
Files: `src/types/game.ts`, `src/utils/answerLink.ts`, `src/data/defaultDecks.json`,
`src/components/ArenaBoard.tsx`; tests `src/utils/answerLink.test.ts`,
`src/data/defaultDecks.test.ts`, `src/components/ArenaBoard.test.tsx`.
Produces `splitLink(text, link?): [string, string, string]` and
`previousQuestion(deck, cardIndex, step): Question | null`.
- [x] Failing tests, then helper, decks and board; run vitest, lint, typecheck, build.

### Task 2: Chain checker
Files: `src/validators.py`, `scripts/validate_questions_pr.py`, `src/mcp_server.py`; test
`tests/test_validators.py`.
Produces `parse_link(text) -> (word, source)` and `check_answer_link(question, last_answer=None)`.
`validate_chain` accepts three or more questions, up to a whole deck.
- [x] Failing tests, then implementation; run pytest.

### Task 3: AI prompts and writing rules
Files: `api/prompts.py`, `api/analyzer.py`, `docs/Question-Writer-Guidelines.md`,
`docs/Game-Design-Document.md`, `docs/Rules-Reference.md`, `data/README.md`.
- [x] State the rule and one example wherever links are described; run pytest.

### Task 4: Play it
- [x] Play the new deck in a browser, including a missed question and the Boss Battle.
