# Frontend

The Cryptoleet single-page app: landing, sign-up and log-in, home, room lobby, the race (editor, Run/Submit, live board), results, profiles with match history, match detail, leaderboard, Privacy Policy and Terms of Service. Design: the "Cryptoleet MVP Frontend v2" mockups. Contracts it builds on: [`claude/interfaces.md`](../claude/interfaces.md) sections 3 (WebSocket) and 4 (REST).

Stack: React 19, React Router 7, Vite, Tailwind CSS 4, CodeMirror 6 (works on mobile), zod for form checks, react-markdown for problem statements (raw HTML disabled), IBM Plex fonts bundled locally (the CSP allows no third-party fonts).

## Run it

With the whole site: `docker compose up --build` from the repo root. The `proxy` image builds this app and serves it at `https://localhost:8443`.

For development, against services running on your machine:

```sh
# API and game server must allow the dev origin, and the API must send a non-Secure cookie:
#   API:          ALLOWED_ORIGINS=http://localhost:5173 COOKIE_SECURE=false
#   game server:  ALLOWED_ORIGINS=http://localhost:5173
API_URL=http://localhost:3000 GAME_URL=ws://localhost:8080 npm run dev -w frontend   # http://localhost:5173
```

Vite proxies `/api` and `/ws` to those URLs (the defaults are the ones shown), so the app always talks to its own origin, as it does behind nginx.

```sh
npm test -w frontend          # vitest: race state, clock, validation, formatting
npm run typecheck -w frontend
npm run build -w frontend     # dist/
```

## Layout

| Path | What |
|---|---|
| `src/lib/protocol.ts` | WebSocket message types; mirrors `backend/races/protocol.py` |
| `src/lib/race.ts` | Pure reducer that rebuilds room and race state from server messages, plus the live-board ordering |
| `src/lib/socket.ts`, `clock.ts` | One WebSocket with reconnect backoff; server clock offset estimate |
| `src/lib/api.ts` | REST client and response types |
| `src/lib/validation.ts` | Form rules, the same as the backend's |
| `src/state/auth.tsx`, `game.tsx` | Session and game-server connection, shared by every page |
| `src/pages/room/` | Lobby, race view, live board, results |
| `src/pages/` | Every other page |
| `src/components/` | Layout, UI primitives, CodeMirror editor, Markdown, ranking table |

## How it behaves

- **The server owns time and results.** The timer shows `endsAt − (local time + offset)`, with the offset estimated from `serverNow`. Ranks on the live board are provisional; only `race_over` is final.
- **Reloads and dropped connections.** The socket reconnects with backoff. The game server re-attaches the player and replays the problem, the board and their own submissions, so a reload mid-race restores everything. Code drafts are kept in `localStorage` per problem and language.
- **One connection per user.** Opening the app in a second tab closes the first one's connection; that tab offers "Use it here".
- **No `eval`.** nginx's Content-Security-Policy has no `'unsafe-eval'`. zod runs in `jitless` mode (`src/lib/zod-setup.ts`, the first import in `main.tsx`); otherwise its `new Function` probe shows up as a console error.
- **Validation on both sides.** Forms check the backend's rules before sending; code over 64 KB is refused before Submit; the server checks everything again.
- **Rules shown in the UI** (20 s penalty, 8 players, 30 s grace) are the game server's defaults, in `src/lib/rules.ts`. Change both together.

## Tested

`npm test` covers the pure logic. The whole app was also driven in headless Chrome against the real API, game server, Redis and the sandboxed judge: sign-up errors, a two-player race through an invite link (one player on a phone-sized screen), a spectator, Run, a wrong Submit, a reload mid-race, both solves, results, profile, match detail, leaderboard and legal pages. That test is [`scripts/e2e`](../scripts/e2e/README.md); run it against `docker compose up` with `npm test` there.

The test fails on any console error or warning except the 401 from its deliberately wrong password: Chrome logs every 4xx response, and a failed log-in is one.

Not yet checked: Firefox and Edge (the "additional browsers" module), and screen readers beyond labels, roles and live regions.
