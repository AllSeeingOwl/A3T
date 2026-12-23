# Phones and TV: buzzer mode design

**Status:** approved by the owner, 22 December 2026.

**Intent.** Play A3T together without printed cards: the TV shows the game, the host runs it from
their phone, and every other phone is a buzzer. A physical edition may still follow.

## Agreed with the owner

- Phones act as buzzers, a phone is used to read the questions and answers, and a TV or another
  device shows the game.
- Teams race to buzz on **every** question. This mode doesn't use the turn order in the rules.

Everything below was proposed in this document and approved with it.

## What each screen does

**TV**
- Before the game: join code, QR code, and the teams and players who have joined.
- During it: last answer, category, question with its linking word lit up, buzzer state, who
  buzzed, answer timer, scores. The answer appears only once the question is over.
- Red Cards appear full screen when the host shows one. The podium appears at the end.

**Host's phone**
- Sets up the game: deck, two to six teams and their names. The join code goes to the TV.
- Sees the question, answer and accepted variants privately at all times.
- Buttons: show question, open buzzers, correct, wrong, reveal answer, next, undo last ruling,
  Red Card, end game.

**Players' phones**
- Scan the QR code or type the code, enter a name, pick a team. Several players can share a team.
- One big buzzer in the team's colour, with clear states: wait, buzz now, you're first, another
  team is first, locked out. The screen changes and vibrates where the phone supports it.

## Rules in this mode

1. The host shows the question, reads it aloud, then opens the buzzers. Early presses do nothing.
2. The first buzz the server receives wins and locks every other buzzer.
3. That player answers aloud within 5 seconds. The timer is a guide; the host makes the ruling.
4. Correct: the team gets the question's points and the answer is revealed.
5. Wrong: that whole team is locked out of this question and the buzzers reopen for the rest.
6. If every team has missed, or the host gives up waiting, the answer is revealed for no points.
7. **List questions (Boss Battle)** aren't raced. Teams take them in rotation: the first list
   question goes to the first team, the next to the second. If a team fails, the next team needs
   only the missing items (the rules' default mode). The host ticks items off on their phone.
8. **Tie for first:** the host asks a number question of their own. Tied teams type a guess, the
   host enters the right number, and the closest guess wins. An equal distance means another go.

## Goals, non-goals, anti-goals

**Goals.** Nothing to install. Joining takes one scan. A phone that locks, reloads or loses signal
returns to the same player and team with scores intact.

**Non-goals for this version.** App store apps, typed answers to normal questions, players in
different places, a computer-read host voice, accounts, the "easy" penalty, the Hidden Chain bonus,
and playing questions straight from the sheet. The three built-in decks are used, because they
carry the answer links.

**Anti-goals.** An answer reaching the TV or a player's phone early. Any change to how the current
one-screen game plays. A buzz that two phones both think they won.

## Approaches

1. **The A3T server runs the game (chosen).** Every screen shows what the server says, so there is
   one buzz order and one score, and phones can drop out and return. It builds on the server and
   live connections A3T already has. Cost: it depends on that server being awake.
2. **The host's phone runs the game**, with the server only passing messages. Less server work,
   but the game stops whenever the host's phone locks or loses signal.
3. **A separate live-messaging service**, such as Supabase's. No sleeping server, but buzz order
   and hidden answers still need trusted code somewhere, so it adds a service and saves little.

## How it is built

- **Same website**, one build, screens chosen by address: `?tv=CODE`, `?host=CODE`, `?join=CODE`.
  These work on both GitHub Pages and Render. The home page gains a "Play with phones" button.
- **New server module for rooms**, beside the existing `/api/games` code, which is left alone: its
  scoring (10 points plus speed bonuses) and typed answers don't match these rules.
- **Live connection per screen.** Each screen receives a full snapshot on connecting and after
  every change, built for its role. Answers go into the host's snapshot only, until revealed.
- **Private keys.** The host and each player get a random key, kept on their phone and used to
  reconnect. Only the host's key can make rulings. The join code alone gives no control. Keys
  travel in the first message, never in an address.
- **Buzz order** is the order the server receives buzzes. Slow phone signal is a small
  disadvantage; the delay is not corrected for.
- **Surviving a server restart.** The room is saved to the existing database after each host action
  and reloaded on demand. If the database is unavailable, play continues from memory. Rooms are
  deleted after 24 hours; they hold only the names players type.
- **Decks** are read by the server from `src/data/defaultDecks.json`, so there is one copy.
- **Limits.** Names up to 20 characters, 30 players a room, limits on message size and on repeated
  wrong join codes, and codes without easily confused characters such as 0 and O.
- **Server address** is a build setting, defaulting to `https://a3t-api.onrender.com`.

## Constraints

- The free server sleeps when idle. A check on 22 December 2026 took 87 seconds to get a reply. The home page
  wakes it early and shows "Waking the game server". Open screens send a regular signal to keep it
  awake during a game. A paid plan would remove the wait.
- Rooms live on one server process, which is how it runs today.
- Some TVs' built-in browsers are too old. The fallback is a laptop by cable, or casting a tab.
- The built-in decks are part of the public website's code, so a determined player could dig out
  answers. That is already true today and is accepted for a party game.

## Testing

- Server: simultaneous buzzes, early buzzes, lockouts, reopening, list rotation, tie-breaks, undo,
  reconnecting, restoring after a restart, and that no TV or player snapshot contains an unrevealed
  answer.
- Browser: one full game with a TV, a host and three players, including one reload mid-question.
- The existing test suite still passes.
- Before calling it done: a try-out on real phones and the owner's TV, which can't be done here.

## Left to the builder

Layout within the existing A3T look, message names, file layout and the QR code library.
