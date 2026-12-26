# A3T Question Database

> **The live question database is now the A3T-Q&A-Database Google Sheet.** It syncs
> automatically to the Supabase `questions` table (see
> [`scripts/sheets_sync/`](../scripts/sheets_sync/README.md)), and the game loads its
> questions from there. `questions.csv` is only a fallback for when the database
> can't be reached, such as local development without Supabase, and may be out of date.
>
> **Games only use questions that have an Answer and have "Safety Checks Passed"
> ticked (`TRUE`).** If a deck has none, creating a game fails with
> "No safety-checked questions available for this deck."

The `questions.csv` file contains a snapshot of the trivia questions for **Always A (Trivial) Triple Threat (A3T)**.
It was last refreshed from the sheet on 25 December 2026 and holds only the questions that were ready to play
(answered, with "Safety Checks Passed" ticked). Each question's source links are in the sheet, not in this file.

## 📝 CSV Schema

The CSV file must adhere to the following schema:

| Column Name | Required | Description |
| :--- | :--- | :--- |
| **Deck / Theme** | Optional | The specific theme or deck the question belongs to (e.g., "Certain Years & Decades"). |
| **Sequence / Q#** | Optional | The order of the question within a specific chain (e.g., "Q1", "Q2"). |
| **Category / Domain** | **Yes** | The core pillar: `Animation`, `Video Games`, `Pro Wrestling`, or combinations (e.g., `Video Games / Animation`). |
| **Difficulty** | **Yes** | The difficulty tier: `Casual (Level 1)`, `Fan (Level 2)`, `Hardcore (Level 3)`, `Triple Threat (Expert)`. |
| **Question Type** | **Yes** | Either `Standard` or `List Question`. |
| **Question** | **Yes** | The trivia question text. |
| **Answer** | **Yes** | The correct answer. For list questions, format as a comma-separated list or natural sentence (e.g., "Blinky, Pinky, Inky, and Clyde"). |
| **The Link** | Optional | The word in this question that picks up the last answer (e.g., `Giant`). For a sound-alike, write `word here = word in the last answer` (e.g., `raptor = Rapture`). Blank for a deck's first question and for list questions. |
| **Notes / Hidden Chain** | Optional | Additional context, host notes, or the hidden meta-theme connection. |
| **Connection Type** | Optional | The type of link (e.g., "Narrative", "Meta"). |
| **Franchise / IP** | Optional | The specific franchise the question is about (e.g., "Pokémon", "WWE"). |
| **Status / Playtested** | Optional | Development status (e.g., "Draft", `TRUE`, `FALSE`). |
| **Safety Checks Passed** | Optional | Whether the question has passed the Safety Checks (`TRUE` / `FALSE`). |
| **Sub-Theme** | Optional | A more specific categorization within a larger theme. |

## ✍️ Suggesting Questions

Please don't add questions to `questions.csv`: it's a backup copy, so changes to it don't reach the live game.
Follow the [contributing guide](../CONTRIBUTING.md) to send a question as a GitHub issue instead.

## 💻 Using Questions in Development

The game provides a custom hook to interact with the database:

```typescript
import { useQuestionDatabase } from '@/hooks/useQuestionDatabase';

const { loadQuestions, getQuestionsByDifficulty, getQuestionsByDomain, getQuestionsByDeck } = useQuestionDatabase();

// Load the CSV data (e.g., via fetch or import)
loadQuestions(csvString);

// Retrieve questions
const casualAnimationQuestions = getQuestionsByDomain('Animation');
```
