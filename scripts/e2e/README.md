# Browser end-to-end test

`race.mjs` drives the whole site in headless Chrome, through the same HTTPS origin players use, against the real API, game server, Redis and sandboxed judge. Nothing is mocked. In about 20 seconds it:

1. checks the landing page, the sign-up form's errors, a wrong log-in, and that a guest opening `/room` is sent to log-in;
2. signs up three users: alice creates a room, bob joins with the invite link on a phone-sized screen, both ready up;
3. erin types the room code and watches the race;
4. alice runs the samples (passes), submits wrong code (rejected; erin's board shows the attempt), and reloads the page mid-race (her submissions and the board come back);
5. bob submits a correct solution, which is accepted, and his code stays in the now read-only editor;
6. alice solves after the submit cooldown; all three pages show the final results;
7. the first finished race unlocks the Hello World avatar: alice and bob see the "New avatar unlocked!" notice, alice opens the catalogue and equips it, and the leaderboard shows it on her row;
8. then the profile with match history, match detail, leaderboard, Privacy, Terms, home, and a 404.

It fails on any console error or warning except the 401 that the browser logs for the deliberately wrong log-in. Screenshots of each step go to `shots/`, plus a `fail-*.png` of the page where it stopped.

## Multiplayer and concurrency test

`multiplayer.mjs` (`npm run multiplayer`) needs no browser: it speaks the WebSocket protocol
directly. It signs up 7 users at the same moment and plays **two races at the same time** (4
players and 3 players). In each room everyone submits a wrong answer at the same instant, then
all but one submit the right answer at the same instant, and the last player leaves (a forfeit).
Then it reads the results back through the REST API and checks that every player is saved, the
ranks are 1..N with no duplicates, the forfeit is last, and each profile counts exactly one race.
It covers the subject's "3+ players" module and the mandatory "no race conditions" rule.
Takes about 10 seconds; it uses 7 sign-ups (see rate limits below). Its accounts follow the same
naming rule, so `npm run cleanup` removes them too.

## Run it

You need Node 22+ and Chrome, Chromium or Edge installed. The test drives an existing browser; it doesn't download one.

```sh
cp .env.example .env               # set POSTGRES_PASSWORD
docker compose up --build -d       # wait until `docker compose ps` shows proxy running
cd scripts/e2e
npm install
npm test                           # prints RESULT: PASS or RESULT: FAIL, exit code 0 or 1
npm run multiplayer                # two parallel races over WebSocket, same output format
npm run cleanup                    # optional: deletes the test accounts again (see below)
```

To replace the editor's code it presses Cmd+A on macOS and Ctrl+A elsewhere, the select-all shortcut Chrome uses on each system.

| Variable | Default | |
|---|---|---|
| `E2E_BASE_URL` | `https://localhost:8443` | Site to test. Self-signed certificates are accepted. |
| `CHROME_PATH` | usual install paths on Windows, macOS, Linux | Browser executable |
| `E2E_BANK` | `../../bank-seed/starter-bank.json` | Bank file the solutions come from |
| `E2E_SHOTS` | `./shots` | Screenshot folder |
| `E2E_HEADFUL` | unset | `1` shows the browser windows |

## Things to know

- **Which problem.** The game server picks the problem; the test submits that problem's reference program from the bank file. With only the starter bank loaded, every race can be solved. If the database also holds generated problems, a race may land on one that isn't in `E2E_BANK`, and the test stops with a clear message. Point `E2E_BANK` at an `export-bank` file of the same database to cover those too.
- **Rate limits.** Each run makes 4 sign-up or log-in attempts. The API allows 10 per minute per client IP (`AUTH_RATE_LIMIT_MAX`), so with the defaults wait about 30 seconds between runs, or raise the limit in `.env` while testing.
- **It leaves data behind, until you clean up.** Each run creates three users (`e2e_alice_xxxx`, …) and one finished match, which show on the leaderboard. `npm run cleanup` deletes them from the local Docker database (`cleanup.sql`, one transaction). It only touches accounts named `e2e_<name>_<4 characters>` whose email is that name `@example.com`, and only matches in which every player is such an account, so real players and their history are never touched. It can't undo the learned difficulty of the raced problem (`problem_ratings`), which moves slightly with every race. Don't run the test against a database you're presenting from.
- **One language.** It races in Python 3. C++ goes through the same judge path and is covered by the judge's own tests (`judge/tests`).
- **Last checked** on 5 Dec 2026 against `docker compose up --build` (Docker Desktop 29.10.1 on Windows 11, Chrome). Five runs passed, including one after a full `docker compose down` and `up`, landing on Rising Days, Bracket Repair and Target Stretches. The first Docker run caught two bugs that running the services directly had missed: the judge's sandbox couldn't start in a container, and a console error from the Content-Security-Policy. Checked again on 12 Dec 2026 on macOS (Docker Desktop, Chrome for Testing) with the avatar steps and Cmd+A; that change wasn't re-run on Windows or Linux.
