# Django backend

The REST API, the WebSocket game server and the background jobs of Cryptoleet. It replaced two TypeScript services (API and game server) with the same URLs, messages, database tables and judge queues, so the frontend did not change. How the whole project fits together: [`docs/PROJECT-GUIDE.md`](../docs/PROJECT-GUIDE.md).

One project and one image, three processes and a command-line tool:

| Compose service | Starts with | What it does |
|---|---|---|
| `api` | `start-api.sh` | `/api/*`: accounts, profiles, history, leaderboard, avatars. Django REST Framework under gunicorn, port 3000. |
| `game` | `start-game.sh` | `/ws`: rooms, races, results. Django Channels under uvicorn, port 8080. |
| `jobs` | `start-jobs.sh` | Celery worker with its own schedule: deletes expired sessions at start and every hour. |

`migrate` uses the same image to run `manage.py setup_database`, then exits. The problem generator (`python -m generator`) also uses this image: see [`generator/README.md`](generator/README.md).

**Run `api` and `game` once each.** Rate limits and API metrics live in the memory of `api`. Rooms live in the memory of `game`, and a second `game` (Django or TypeScript) on the same database would abort its races and take its verdicts.

## Run it

The whole site: `make` or `docker compose up --build` in the repo root. On its own, with [uv](https://docs.astral.sh/uv/), Postgres and Redis:

```sh
cd backend
uv sync
cp .env.example .env            # fill in DATABASE_URL, JWT_SECRET and BANK_DIR
set -a; . ./.env; set +a
uv run python manage.py setup_database
uv run sh start-api.sh          # http://localhost:3000/api/...
PORT=8080 uv run sh start-game.sh
uv run sh start-jobs.sh
```

## Layout

| Path | What |
|---|---|
| `config/` | Settings, URLs, reading the environment, one entry point per process (`wsgi.py`, `game.py`, `celery.py`) |
| `core/` | Shared by every app: `ApiView`, errors, input checks, rate limits, logs, metrics, schema check |
| `accounts/` | Users, passwords, sessions, the cleanup task |
| `problems/` | The problem bank (written by the generator) and loading a problem for a race |
| `races/engine/` | The game: ranking, problem choice, room state machine, room manager. No network and no database |
| `races/` | What surrounds the engine: WebSocket (`consumers.py`, `protocol.py`), queries (`store.py`), saving a result (`results.py`), history |
| `generator/` | The problem generator, a command-line tool (its own README) |
| `judging/` | The judge's Redis queues |
| `progression/` | Elo, achievements, topic skills, avatars, profile, leaderboard |

Every event of a room (message, timer, verdict) goes through `Room.run()`, one at a time. Database work runs in a pool of 10 threads, so a slow query only delays the room that made it.

## Database

Django owns the schema. The first migration of each app contains the SQL of the former Drizzle migrations, so new and existing databases are identical. New changes are normal Django migrations, used by the web services and the generator alike.

`manage.py setup_database` runs at every start:

- **New database:** creates the tables. It also writes the history table of the former TypeScript services (Drizzle), so going back stays possible.
- **Database made by the TypeScript services:** compares every column, constraint, index and enum. If all match, it adds the table `django_migrations` and touches nothing else. If not, it lists the differences and changes nothing.

`manage.py check_schema` runs the same comparison alone. It describes the first migrations, so it stops being useful once Django changes a table.

## Sessions

The `sid` cookie is a JWT (HS256, `JWT_SECRET`): `HttpOnly; Secure; SameSite=Lax`, 30 days. Every session also has a row in `sessions` with the SHA-256 of the cookie. Both must be valid, so logging out works at once and a leaked secret alone is not enough to log in. Cookies from the TypeScript API (43 random characters) work until they expire.

## Rules for every request

- All routes are under `/api`. Errors are JSON: `{ "error": "<code>", "message": "..." }`, plus `issues: [{ path, message }]` for `invalid_input`.
- **Request bodies must be `application/json`** (anything else is `415 unsupported_media_type`), at most 16 KB.
- **CSRF:** a `POST` (any method other than GET/HEAD/OPTIONS) whose `Origin` header is missing or not in `ALLOWED_ORIGINS` gets `403 bad_origin`.
- **Rate limits** per client IP (taken from `X-Forwarded-For` behind the proxy): `RATE_LIMIT_MAX` per minute on all routes, `AUTH_RATE_LIMIT_MAX` per minute on sign-up and log-in. Over the limit: `429 rate_limited`.

## Endpoints

| Method and path | Body / query | Success | Errors |
|---|---|---|---|
| `POST /api/auth/signup` | `{ email, username, password }` | `201 { user }` + session cookie | `400 invalid_input`, `409 email_taken` / `username_taken` |
| `POST /api/auth/login` | `{ email, password }` | `200 { user }` + session cookie | `400`, `401 invalid_credentials` (same for unknown email and wrong password) |
| `POST /api/auth/logout` | — | `204`, cookie cleared, session row deleted | — |
| `GET /api/auth/me` | — | `200 { user }`, or `200 { user: null }` when not logged in | — |
| `GET /api/users/:username` | — | `200 profile` | `400`, `404 user_not_found` |
| `GET /api/users/:username/matches` | `?limit=1..50 (20)&before=<cursor>` | `200 { items, nextCursor }` | `400`, `404 user_not_found` |
| `GET /api/matches/:id` | — | `200 match` | `400`, `404 match_not_found` |
| `GET /api/me/avatars` | — | `200 { avatars }` (read-only: unlocks are saved by the game server) | `401 not_logged_in` |
| `PUT /api/me/avatar` | `{ avatar: code \| null }` | `200 { avatar }` | `400 unknown_avatar` / `invalid_input`, `401 not_logged_in`, `403 avatar_locked`, `403 bad_origin` |
| `GET /api/leaderboard` | `?limit=1..100 (50)` | `200 { players }` | `400` |
| `GET /api/health` | — | `200 { ok: true }` (checks the database) | `500` |

Input rules: `email` is trimmed and lowercased, at most 254 characters; `username` matches `^[a-z0-9_]{3,20}$`; `password` is 8–128 characters.

### Shapes

```ts
user = { id, username, email, avatar, createdAt }                // createdAt: ISO string; avatar: code or null

profile = {
  username, joinedAt,
  avatar,                 // equipped avatar code (frontend/public/img/avatars/<code>.svg) or null
  rating,                 // 1200 until the first finished race
  gamesPlayed, wins, solves,   // finished races; a win is rank 1 with a solve
  achievements: [{ code, name, description, earnedAt }],
  skills: [{                   // one per algorithm topic, in a fixed order (progression/skills.py)
    key,                       // dp, backtracking, graphs, trees, greedy, binary_search, sorting,
                               // data_structures, strings, math, implementation
    rating,                    // performance rating: mean difficulty ± 400 × (solved − failed) / attempts; null if never raced
    level,                     // 0–10 with two decimals (rating 800 → 0, 2400 → 10); null if never raced
    attempts, solves, hardestSolved,
  }],
}

avatars[] = {                                                    // the catalogue, in unlock order (progression/avatars.py)
  code, name, description,
  requirements: [{ label, current, target }],                    // met when current >= target
  unlocked, equipped,
}

items[] = {                                                      // finished matches, newest first
  matchId, startedAt, problem: { id, title }, players,
  rank, solved, solveTimeMs, adjustedTimeMs, forfeited,
  ratingBefore, ratingAfter, opponents: [{ username, avatar }],
}
nextCursor = "<startsAt ms>:<matchId>" | null                    // pass back as ?before=

match = {
  id, startedAt, endedAt, durationS,
  problem: { id, title, estimatedDifficulty, statementMd? },     // statementMd only for a player who raced it
  players: [{ username, avatar, rank, solved, solveTimeMs, adjustedTimeMs, rejectedCount,
              testsPassed, forfeited, ratingBefore, ratingAfter }],   // by rank
}

players[] = { rank, username, avatar, rating, gamesPlayed }              // leaderboard: at least one game
```

Unfinished matches (lobby, running, aborted…) never appear in history or match detail.

The WebSocket messages are in `races/protocol.py`.

## Switching an existing site

1. Back up: `make backup`.
2. Add `JWT_SECRET` to `.env`: `make env` does it.
3. When no race is open (`cryptoleet_rooms` in Grafana), run `make up`. Open races would be aborted, as at any restart.

Players stay logged in.

## Going back

The TypeScript services were removed from the project. They are in git: commit `b5e5ee4` has them, with the Compose file that runs them. Check it out in a separate folder and start it on the same database, after stopping `api`, `game` and `jobs` here. Accounts, passwords, sessions and results made on Django keep working there, until Django changes a table in a way that code doesn't know.

## Known differences from the TypeScript services

- **Session cookie:** a JWT of about 230 characters instead of 43 random ones.
- **Speed:** with 40 races and 120 players at once, submit to verdict takes 11 ms at the median (4 ms before), and profile and history pages reach 126 requests per second (329 before).
- **Redis outage:** a Run or Submit gets an error after 5 seconds. Before, the room waited until Redis came back.
- **History cursor:** a hand-made cursor dated after the year 275760 gets a normal answer. Before, it got a `500`.
- **Process metrics:** `cryptoleet_*_process_*` are the same. The Node-only ones (`nodejs_*`: event loop, heap) are gone; no dashboard or alert used them.
- **Request logs:** `game` no longer logs its health checks and scrapes. The other log lines keep their format.
