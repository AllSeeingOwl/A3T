# Always A (Trivial) Triple Threat (A3T)

## What is A3T?

**Always A (Trivial) Triple Threat (A3T)** is a team trivia game for fans of video games, animation and
comics, and pro wrestling. A host runs the game with this browser-based companion while teams answer
questions and compete for points.

The twist is that the questions connect: each answer, or a word from it, turns up in the next question, linking
all three topics into a chain. If a team gets a question wrong, another team can try to steal the point.
It's designed to make trivia feel like one connected game rather than a list of unrelated questions.

[Open the A3T browser version](https://a3t-web.onrender.com).

## 📱 Playing with phones and a TV

Nothing needs installing: every screen is a web page.

1. The host opens the game on their phone, presses **Play with phones and a TV**, then **Host a game**.
   They pick a deck, name two to six teams and get a four-character code.
2. On the TV (or a laptop plugged into it), open the same page, choose **This is the TV** and enter the code.
3. Everyone else scans the QR code on the TV, enters a name and picks a team.

The host's phone shows each question with its answer and runs the game. Players' phones are buzzers.
See [Buzzer Mode](./docs/Buzzer-Mode.md) for the rules. The free game server sleeps when nobody is
using it, so the first game can take up to two minutes to start.

The guides below explain the rules, how to write questions, and how the app is built.

## 📚 Documentation & Game Rules

- **[Game Design Document](./docs/Game-Design-Document.md)** — Complete ruleset, difficulty tiers, and host guidelines
- **[Rules Reference](./docs/Rules-Reference.md)** — Quick lookup for gameplay rules and Red Card system
- **[Question Writer Guidelines](./docs/Question-Writer-Guidelines.md)** — Guide for creating and validating questions
- **[Fact-Check Sources](./docs/FACT_CHECK_SOURCES.md)** — Where to check each kind of answer, with backups
- **[Technical Specification](./Digital%20PoC%20Technical%20Specification.md)** — Architecture and implementation details
- **[Render Deployment Guide](./docs/RENDER_DEPLOYMENT.md)** — Step-by-step setup guide and Render Blueprint details for hosting A3T on Render
- **[GitHub Workflows & Automated PRs](./docs/GITHUB_WORKFLOWS.md)** — Automated PR question validation, quality reports, auto-merge, and deployment workflows
- **[Contributing](./CONTRIBUTING.md)** — Guidelines for contributing code and questions

---

## 🤖 A3T Question-Validator MCP Server

The project includes a production-ready **Model Context Protocol (MCP)** server for validating, analyzing, and managing trivia questions in the A3T repository.

### 🛠️ Features & Available MCP Tools

The server exposes 10 primary MCP tools:

1. **`validate_question`**: Check CSV schema compliance and safety rules for a single question.
2. **`check_duplicates`**: Search for similar questions in `data/questions.csv` using fuzzy string matching (`fuzzywuzzy`).
3. **`analyze_difficulty`**: Analyze difficulty tier balance across the dataset against the target split (20% Casual / 40% Fan / 30% Hardcore / 10% Expert).
4. **`check_safety`**: Verify all 9 Safety Checks from `docs/Question-Writer-Guidelines.md` for a single question or an entire deck.
5. **`generate_draft`**: Scaffold a new question template given a topic/theme, category, and difficulty tier.
6. **`list_themes`**: Retrieve all available themes and sub-themes from the Theme Encyclopedia.
7. **`find_questions_by_domain`**: Filter questions by core domain (`Animation`, `Video Games`, `Pro Wrestling`).
8. **`validate_chain`**: Validate three or more questions, up to a whole deck, for answer links, category flow, and safety compliance.
9. **`fact_check`**: Compare a film or TV answer (cast and voices, episode titles, or year) with TVmaze, TMDB and an offline IMDb copy. It says "supports", "conflicts" or "can't tell" and gives links to open.
10. **`shared_cast`**: List everyone credited in both of two titles, to spot a second right answer, or the titles two actors share, to link questions.

TV checks work with no setup. For films, set `TMDB_ACCESS_TOKEN` or build the IMDb copy with `python3 -m src.imdb_files`.
Run `python3 -m src.fact_check --demo` to try real questions. [Fact-check sources](./docs/FACT_CHECK_SOURCES.md) has setup, limits and backups for every topic.
This product uses the TMDB API but is not endorsed or certified by TMDB. TV data from [TVmaze](https://www.tvmaze.com), CC BY-SA 4.0.

---

### 🛡️ The 9 Safety Checks

Every question and chain is validated against the 9 Safety Rules:

- **CHECK 1 (Medium Specification):** Verifies explicit medium/version/platform (e.g. video game vs. anime).
- **CHECK 2 (Primary Source Test):** Ensures canon is restricted to on-screen, in-game, or in-ring events.
- **CHECK 3 (Cross-Over Containment):** Validates classification under valid A3T domains (`Animation`, `Video Games`, `Pro Wrestling`).
- **CHECK 4 (Time-Lock Protocol):** Ensures time-sensitive facts (champions, records, patches) are anchored with dates or events.
- **CHECK 5 (Subjectivity Ban):** Disallows opinion words unless tied to objective metrics (e.g., Metacritic score).
- **CHECK 6 (List Question Protocol):** Enforces 3-5 items ("Goldilocks range"), closed loop pools, and explicit quantity tags.
- **CHECK 7 (Specifics Trap):** Prevents singular trap phrasing when multiple answers exist.
- **CHECK 8 (Bridge or Bench Rule):** Checks that each question contains the last answer, a word from it, or a word that sounds like it.
- **CHECK 9 (Deck Balance Rule):** Ensures standard decks maintain category balance (~33% per pillar, no single pillar > 50%).

---

### 📦 Standard Response Format

All MCP tool calls return JSON adhering to the unified schema:

```json
{
  "success": true,
  "message": "Human-readable summary of the tool execution.",
  "data": {},
  "violations": [],
  "suggestions": []
}
```

---

### 🚀 Setup & Running the MCP Server

#### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

#### 2. Start the MCP Server (STDIO Mode)

```bash
./scripts/start_mcp.sh
# or
python3 -m src.mcp_server
```

#### 3. Start the MCP Server (HTTP / FastAPI Mode)

```bash
./scripts/start_mcp.sh http
# or
python3 -m src.mcp_server --http
```
When running in HTTP mode, endpoints are accessible at `http://localhost:8000/api/...` with automatic interactive docs at `http://localhost:8000/docs`.

#### 4. Run Unit Tests

```bash
pytest
```

---

### 💡 Example API Calls

#### Validating a Question (`validate_question`)

```json
{
  "Category / Domain": "Video Games",
  "Difficulty": "Fan (Level 2)",
  "Question Type": "Standard",
  "Question": "In the video game Super Mario Bros., on which console did it originally debut in North America in 1985?",
  "Answer": "Nintendo Entertainment System (NES)"
}
```

#### Checking Safety (`check_safety`)

```json
{
  "Category / Domain": "Pro Wrestling",
  "Difficulty": "Casual (Level 1)",
  "Question Type": "Standard",
  "Question": "Who was the WWE Champion at WrestleMania 40 in 2024?",
  "Answer": "Cody Rhodes"
}
```

---

## 🎯 Question Database

The live questions are kept in a Google Sheet, which [syncs automatically](./scripts/sheets_sync/README.md) to the
database the game reads. [`data/questions.csv`](./data/questions.csv) is a backup copy, used only when the database
can't be reached. See the [Data README](./data/README.md) for details.

### Suggesting Questions

You don't need to know how to code. [Open an issue](https://github.com/AllSeeingOwl/A3T/issues/new) with your question,
answer, category, difficulty and two source links. The [contributing guide](./CONTRIBUTING.md) explains each step.

---

## 🛠️ Local Development (Frontend)

To run the Web UI locally:

1. **Install Node.js dependencies:**
   ```bash
   pnpm install
   ```

2. **Start the Vite dev server:**
   ```bash
   pnpm dev
   ```

   Phones-and-TV games need the game server. To use one on your own computer, run
   `uvicorn api.app:app --port 8000` and start the site with `VITE_API_URL=http://localhost:8000 pnpm dev`.
   Without that setting the site uses `https://a3t-api.onrender.com`.

3. **Run tests & typechecks:**
   ```bash
   pnpm test
   pnpm typecheck
   pnpm lint
   ```

---

## 🌐 Deployment

- **Render Blueprint Deployment:** See the **[Render Deployment Guide](./docs/RENDER_DEPLOYMENT.md)** for deploying the full app (Frontend & Python API) to Render via `render.yaml`.
- **Live game:** [https://a3t-web.onrender.com](https://a3t-web.onrender.com)

## Analytics & Admin Dashboard

A standalone React interface in `dashboard/` provides real-time game statistics, question difficulty accuracy analysis, player leaderboards, and moderation controls.

### Running the Dashboard
```bash
cd dashboard
pnpm install
pnpm dev
```
Access the dashboard at `http://localhost:3001`. See [`dashboard/README.md`](dashboard/README.md) for full endpoint and architectural details.
