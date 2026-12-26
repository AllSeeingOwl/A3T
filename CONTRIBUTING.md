# Contributing to A3T

Thank you for your interest in contributing to **Always A (Trivial) Triple Threat (A3T)**!

We welcome new questions and improvements to the code. You don't need to know how to code to suggest a question.

## 🎯 Contributing Questions

The live questions are kept in the owner's Google Sheet, which updates the game automatically. Please send your question as a suggestion rather than editing `data/questions.csv`: that file is only a backup copy, so changes to it don't reach the live game.

### 1. Read the Guidelines
The [Question Writer Guidelines](./docs/Question-Writer-Guidelines.md) cover how to write a fair question. The most useful parts are:
- The "Elevator Technique" for choosing a difficulty
- The 9 Safety Checks, which prevent disputes. Checks 1 to 7 apply to every question; checks 8 and 9 are for putting a deck together.

### 2. Write a Standalone Question
Each question should make sense on its own. Don't force a link to another question: natural links and themes are found later, as the collection grows. If you spot one, mention it as an extra.

Make sure only one answer fits. If a team could fairly argue for another answer, reword the question.

### 3. Check Every Answer Twice
Every answer needs two sources: Wikipedia first, then a different site that isn't Wikipedia or a copy of it. If Wikipedia has nothing on it, use two other independent sites. See "Check Every Answer Twice" in the [Question Writer Guidelines](./docs/Question-Writer-Guidelines.md).

### 4. Send Your Suggestion
[Open an issue](https://github.com/AllSeeingOwl/A3T/issues/new) on GitHub (you'll need a free account) and include:

- **Question**
- **Answer**, plus any other wording that should be accepted
- **Category:** Animation, Video Games, Pro Wrestling, or a mix
- **Difficulty:** Casual (Level 1), Fan (Level 2), Hardcore (Level 3) or Triple Threat (Expert)
- **Sources:** both links
- **Link or theme (optional):** a question or theme it would go well with

You can put several questions in one issue.

### 5. What Happens Next
The owner checks the question and its sources, and may reword it. If it's accepted, it's added to the sheet. It can appear in games once its safety checks are ticked.

---

## 💻 Contributing Code

If you want to contribute to the digital game board application (React/TypeScript):

### Local Environment Setup
1. Ensure Node.js and [pnpm](https://pnpm.io/installation) are installed.
2. Clone the repo: `git clone <repository-url>`
3. Install dependencies: `pnpm install`
4. Start the dev server: `pnpm dev`

### Development Guidelines
- **TypeScript:** This project uses strict TypeScript configurations. Ensure all new code is properly typed. Run `pnpm typecheck` before submitting.
- **Linting:** Ensure your code passes standard linting with `pnpm lint`.
- **State Management:** We use Zustand. Avoid prop-drilling; connect components directly to the store where appropriate using selectors.
- **Styling:** We use Tailwind CSS. Stick to the existing dark-synthwave color palette (`slate`, `pink`, `cyan`) defined in `tailwind.config.js`.

### Pull Request Process
1. Create a descriptive branch name (`fix/timer-bug` or `feature/sound-effects`).
2. Keep your PR scope focused on a single issue or feature.
3. Include a description of what changed and why.
4. Ensure all CI checks (Lint, Typecheck, Test, Build) pass.

We look forward to your contributions!
