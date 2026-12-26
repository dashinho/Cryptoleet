*This project has been created as part of the 42 curriculum by ikarouat, mohben-t, atigzim, abhmidat, abouknan.*

# Cryptoleet

## Description

**Cryptoleet is a live coding race.** Two to eight players join a room, receive the same
algorithm problem at the same second, and race to pass all of its hidden tests. Opponents'
progress appears live. The fastest correct solution wins; each rejected submission adds a
20-second penalty. Friends can watch a race as spectators.

The problems are written ahead of time by an **AI generation pipeline**: an LLM drafts each
problem with a reference solution, a brute-force solution, a test generator and an input
validator; the judge checks it through six automatic gates; a team member reviews and approves
it. Races never call the AI: they only use approved problems, so playing needs no API key.

### Key features

- Sign-up and log-in with email and password (argon2id hashes, secure session cookie).
- Rooms with an invite link or a 6-character code; ready-up lobby; 3-second countdown.
- In-browser code editor (CodeMirror 6) for **Python 3** and **C++17**.
- **Run** on the sample tests (only you see the result) and **Submit** on the hidden tests.
- Untrusted code compiled and run in an isolated **bubblewrap sandbox** (no network, no files,
  CPU, memory and process limits).
- Live board over WebSocket: tests passed, attempts, provisional ranks, server-side timer.
- Reconnection: reload or lose Wi-Fi mid-race and everything comes back (30-second grace period).
- Spectator mode.
- Elo rating, leaderboard, match history, match detail, achievements, topic skill levels with a
  radar chart, and avatars unlocked by playing.
- Privacy Policy and Terms of Service, linked from every page.
- Works on phones: the race becomes Problem / Code / Board tabs.

## Instructions

### Prerequisites

| Tool | Version | Why |
|---|---|---|
| Docker Engine or Docker Desktop | 24+ with Compose v2 (`docker compose`) | Runs everything |
| A Linux kernel that allows unprivileged user namespaces | — | The judge's sandbox. Docker Desktop (macOS, Windows) works as is. **On Ubuntu 23.10+ hosts** run `sudo sysctl kernel.apparmor_restrict_unprivileged_userns=0` first, or the judge refuses to start with a clear message. |
| Google Chrome | latest stable | The supported browser |
| Memory for Docker | 6 GB free recommended | The full stack (game + logs + monitoring, 20 containers) used about 2.9 GB in our tests; Elasticsearch, Kibana and Logstash take most of it |
| Node.js, [uv](https://docs.astral.sh/uv/) | 22+, any | Only to run the tests outside Docker (uv installs Python) |

### Run it (one command)

```sh
cp .env.example .env
# Edit .env: set POSTGRES_PASSWORD, JWT_SECRET and the four monitoring passwords (ELASTIC_PASSWORD,
# KIBANA_SYSTEM_PASSWORD, LOGSTASH_WRITER_PASSWORD, GRAFANA_ADMIN_PASSWORD) to long random
# values, e.g. `openssl rand -hex 24` for each. Nothing else is required.
docker compose up --build
```

Or, with GNU make: **`make`** does all of the above. It creates `.env` and fills every empty
password with a random value (existing values are kept), warns if the host blocks the judge's
sandbox, then starts everything in the background. `make help` lists the other shortcuts:
`re`, `down`, `fclean` (deletes all data), `logs`, `test`, `gen`, `pending`, `review`,
`approve`, `backup`, `restore`.

Open **https://localhost:8443**. The certificate is self-signed, so the browser shows a warning
the first time: accept it. Plain `http://localhost:8080` redirects to HTTPS.

The first start builds the images (a few minutes). Docker then:

1. starts PostgreSQL and Redis and waits until they are healthy;
2. runs `migrate` (creates the tables) and `seed-bank` (loads the 5 starter problems), which then exit;
3. starts the API, the game server, the background jobs and the judge;
4. creates a self-signed certificate and starts nginx on ports 8443 (HTTPS) and 8080 (redirect);
5. starts the logging stack (Elasticsearch, Logstash, Kibana), sets its users, retention and
   archive policies (`elk-setup`) and imports the Kibana dashboard (`kibana-setup`);
6. starts the monitoring stack (Prometheus, Alertmanager, Grafana and two exporters).

| Tool | Address | Login |
|---|---|---|
| The game | https://localhost:8443 | your account |
| Grafana (metrics, alerts) | https://localhost:3001 | `admin` / `GRAFANA_ADMIN_PASSWORD` |
| Kibana (logs) | https://localhost:5601 | `elastic` / `ELASTIC_PASSWORD` |

Grafana and Kibana are published on `127.0.0.1` only (change `MONITORING_BIND` to open them to
the network). Kibana needs 1–2 minutes after the first start.

Stop with `Ctrl+C` or `docker compose down`. Data stays in Docker volumes; `docker compose down -v`
deletes it.

### Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_PASSWORD` | — (required) | Database password |
| `JWT_SECRET` | — (required) | Signs the session cookies, at least 32 characters. Changing it logs everyone out. |
| `PUBLIC_ORIGIN` | `https://localhost:8443` | The exact address players use. The API and game server refuse other origins. Change it with the ports. |
| `HTTPS_PORT`, `HTTP_PORT` | 8443, 8080 | Ports on your machine |
| `POSTGRES_USER`, `POSTGRES_DB` | cryptoleet | Database user and name |
| `LANGUAGES` | `python3,cpp17` | Languages players can submit in |
| `JUDGE_CONCURRENCY` | 2 | Programs judged at the same time |
| `RATE_LIMIT_MAX`, `AUTH_RATE_LIMIT_MAX` | 100, 10 | Requests per minute per IP (all routes / sign-up and log-in) |
| `LLM_PROVIDER` | empty | `anthropic` or `deepseek`; empty picks whichever key is set (Anthropic first) |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | empty | Problem generator, Claude |
| `DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL` | empty, `deepseek-v4-pro` | Problem generator, DeepSeek |

`.env` is git-ignored. Never commit it.

### Generate problems with AI (optional)

Needs `DEEPSEEK_API_KEY` or `ANTHROPIC_API_KEY` in `.env`. The generator is a command, not a running service:

```sh
docker compose run --rm generator generate --topic "greedy" --difficulty 1400 --count 2
docker compose run --rm generator list --status pending_review
docker compose run --rm generator review <id>
docker compose run --rm generator approve <id> --by <login>
docker compose run --rm generator export-bank /export/bank.json   # written to ./bank-export/
```

All commands: `docker compose run --rm generator --help` and `backend/generator/README.md`.

### Tests

```sh
make install               # npm packages (frontend) and Python packages (judge, generator)
make test                  # frontend, judge and generator tests
make typecheck             # frontend TypeScript
```

The judge's real-sandbox tests need Linux with bubblewrap (`judge/README.md`).
The generator's tests start a temporary PostgreSQL container.

### Backup and restore

The database is the only state that matters (Redis holds only the judge queue).

```sh
# Backup
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > backup.dump

# Restore (stop the services that write first)
docker compose stop api game
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < backup.dump
docker compose start api game
```

Problem test files live in the `bank` volume. The starter problems are reloaded on every start;
save generated problems with `export-bank` (above) and load them back with `import-bank`.

### Logs and troubleshooting

```sh
docker compose ps                  # health of every service
docker compose logs -f api game judge proxy
```

All logs of the api, game, judge and proxy services are also sent to Elasticsearch: search them in
Kibana (https://localhost:5601 → Discover, or the "Cryptoleet logs" dashboard). Logs are kept
**7 days**; a snapshot of them is taken every night at 01:30 UTC and kept **30 days**. Metrics
and alerts are in Grafana (https://localhost:3001 → "Cryptoleet overview").

To restore archived logs, list the snapshots with `GET _snapshot/log-archive/_all` in Kibana's
Dev Tools, then:

```
POST _snapshot/log-archive/<snapshot name>/_restore
{ "indices": "cryptoleet-logs-*", "include_global_state": false,
  "rename_pattern": "(.+)", "rename_replacement": "$1-restored" }
```

The restored index shows in the same dashboard; delete it afterwards with
`DELETE cryptoleet-logs-*-restored`.

| Symptom | Cause |
|---|---|
| `set POSTGRES_PASSWORD in .env` | `.env` is missing or the password is empty |
| `set JWT_SECRET in .env` | New since the Django backend: run `make env`, or add 32 random characters or more |
| Judge exits: "the sandbox does not work here" | The host blocks user namespaces: see Prerequisites |
| `403 bad_origin` | You opened the site on another address than `PUBLIC_ORIGIN` |
| Port already allocated | Change `HTTPS_PORT`/`HTTP_PORT` **and** `PUBLIC_ORIGIN` |
| `required variable ELASTIC_PASSWORD is missing` (or another monitoring password) | Add the four monitoring passwords to `.env` |
| Elasticsearch or Kibana restarts, `exit code 137` | Not enough memory for Docker: give it at least 6 GB |
| Kibana shows "Kibana server is not ready yet" | Wait 1–2 minutes after start |

## Team information

| Login | Role(s) | Responsibilities |
|---|---|---|
| `ikarouat` | Product Owner, Developer (backend) | Defines the product vision and priorities, maintains the backlog, validates finished work; backend development |
| `mohben-t` | Technical Lead, Developer (backend) | Defines the architecture and the technical stack, reviews critical changes, keeps code quality; backend development |
| `atigzim` | Developer (backend) | Backend development |
| `abhmidat` | Developer (frontend) | Frontend development (React single-page app) |
| `abouknan` | Developer (DevOps) | Deployment with Docker Compose, log management (ELK), monitoring (Prometheus, Grafana) |

## Project management

- **Work organisation:** The SPA was handed to abhmidat(frontend developer), while the backend was split between ikarouat (worked on the game-server & generator), mohben-t (worked on the judge and it's integration with the game-server), atigzim(worked on the API, contracts and integration with the frontend), abouknan(worked on the infrastructure, deployment and monitoring).
- **Tools:** GitHub Issues, plantUML diagrams, a shared document.
- **Communication:** Discord.
- **Design documents:** the architecture and database schema below, and what each part does
  (`docs/PROJECT-GUIDE.md`), and one README per part (`backend/`, `backend/generator/`, `judge/`,
  `frontend/`, `bank-seed/`).

## Technical stack

| Part | Technology | Why |
|---|---|---|
| Frontend | **React 19**, TypeScript, Vite, react-router, **Tailwind CSS 4**, CodeMirror 6, react-markdown | React is a full framework for a single-page app. CodeMirror works on phones (Monaco does not). Markdown statements are rendered with raw HTML disabled. |
| API | **Django 5.2** with **Django REST Framework** (Python 3.13), gunicorn, argon2-cffi, PyJWT | A complete, well-documented backend framework: ORM, migrations and request handling fit together |
| Game server | **Django Channels** under uvicorn | Same framework and models as the API; WebSockets for live updates |
| Background jobs | **Celery** | Deletes expired sessions every hour, apart from the requests |
| Judge | Python worker + **bubblewrap** + `prlimit` | Real isolation without a privileged container |
| Generator | Python CLI on the Django models; DeepSeek (chat completions, JSON mode) or Claude (Anthropic SDK) | Offline: problems are made before races |
| Database | **PostgreSQL 17** with the **Django ORM** | The API and the game server write at the same time: Postgres gives real transactions and row locks. Django owns the models and migrations, for the web services and the generator. |
| Queue | **Redis 7** (lists, `BLPOP`) | Simple job queue between the game server and the judges; race jobs go before generator jobs. Celery uses a separate Redis database. |
| Proxy | **nginx** | HTTPS termination, serves the built SPA, routes `/api` and `/ws`, security headers |
| Deployment | Docker Compose | One command; health checks and start order |
| Logs | **Elasticsearch, Logstash, Kibana 8.19** (ELK); Docker's GELF log driver | One place to search the logs of every service; retention and archives built in |
| Monitoring | **Prometheus 3**, **Alertmanager**, **Grafana 12**, `prometheus-client`, postgres-exporter, redis_exporter | Real metrics from our code and the databases, dashboards and alerts, all configured as files |
| Tests | pytest, Vitest | The generator's tests use a real PostgreSQL, the judge's a real sandbox |

**Major choices:** the game server is the only writer of race results (no conflicts); each room
handles one event at a time (no race conditions inside a race); the server's clock decides every
time (players can't cheat with their clock); the session cookie is a signed JWT, and its session is
also stored server-side so log-out really logs out; the judge has no database access and never sees the expected outputs.

## Architecture

```
Browser (React SPA)
   │  HTTPS: REST /api/*            WSS: /ws
   ▼                                 ▼
nginx (infra/proxy) ─── serves the SPA, terminates HTTPS
   │                                 │
   ▼                                 ▼
API (backend: api)               Game server (backend: game)
   │  users, sessions               │  rooms, race state machine, results
   │                                │──── Redis queue ────▶ Judge workers (judge)
   │                                │◀─── verdicts ──────── bubblewrap sandbox
   ▼                                ▼
            PostgreSQL (models and migrations: backend) ◀── Jobs (backend: jobs, Celery)
                         ▲
                         │  offline CLI
              Generator (backend/generator) ── LLM (DeepSeek or Claude)
```

Logs and monitoring run next to the game, on the same Docker network:

```
api, game, judge, nginx ──(Docker GELF driver, UDP)──▶ Logstash ──▶ Elasticsearch ◀── Kibana
                                                                        │ nightly snapshot
                                                                        ▼ (volume log-archive)
api /metrics, game /metrics, judge :9100,
postgres-exporter, redis-exporter ◀──(every 10 s)── Prometheus ──▶ Alertmanager ──▶ Logstash
                                                         ▲
                                                      Grafana
Browser ──HTTPS──▶ nginx :3001 → Grafana,  nginx :5601 → Kibana   (login required)
```

Full diagram: [`docs/architecture/architecture.svg`](docs/architecture/architecture.svg).

Details: `docs/PROJECT-GUIDE.md` and the README of each part; the WebSocket
protocol is in `backend/races/protocol.py`, the judge queue jobs in `judge/worker/jobs.py`.

## Database schema

PostgreSQL, defined by the Django models and migrations in `backend/*/models.py` and
`backend/*/migrations/`.
**Every table has exactly one service that writes it**; the others only read.

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o| player_ratings : has
    users ||--o{ matches : creates
    users ||--o{ match_players : "plays as"
    users ||--o{ user_achievements : earns
    users ||--o{ user_avatars : unlocks
    achievements ||--o{ user_achievements : "awarded as"
    matches ||--o{ match_players : has
    match_players ||--o{ submissions : makes
    problems ||--o{ matches : "raced in"
    problems ||--o| problem_ratings : has
    problems ||--o{ test_cases : has
    problems ||--o{ problem_programs : has
    generation_batches ||--o{ problems : produced
```

| Table | Key fields (type) | Written by |
|---|---|---|
| `users` | `id` uuid PK, `email` text unique, `username` text unique, `password_hash` text, `avatar` text | API |
| `sessions` | `id` uuid PK, `user_id` → users, `token_hash` text unique (SHA-256), `expires_at` timestamptz | API |
| `player_ratings` | `user_id` PK → users, `rating` int, `games_played` int | Game server |
| `matches` | `id` uuid PK, `code` text, `state` enum (lobby … finished/aborted), `problem_id` → problems, `starts_at`, `ends_at` | Game server |
| `match_players` | (`match_id`, `user_id`) PK, `final_rank`, `solved`, `solve_time_ms`, `adjusted_time_ms`, `forfeited`, `rating_before`, `rating_after` | Game server |
| `submissions` | `id` uuid PK, `match_id`, `user_id`, `lang`, `code`, `received_at`, `verdict` enum, `tests_passed` | Game server |
| `achievements`, `user_achievements` | `code` PK; (`user_id`, `achievement_code`) PK, `match_id` | Migrate step / game server |
| `user_avatars` | (`user_id`, `avatar_code`) PK | Game server |
| `problems`, `test_cases`, `problem_programs`, `generation_batches` | statement, status enum, `estimated_difficulty`; test file paths + SHA-256 | Generator |
| `problem_ratings` | `problem_id` PK, `rating`, `games_played` (learned difficulty) | Game server |

Full column list: `backend/accounts/models.py`, `problems/models.py`, `races/models.py` and
`progression/models.py`.

## Features

| Feature | What it does | Team member(s) |
|---|---|---|
| Accounts | Sign-up, log-in, log-out, sessions, rate limits, CSRF protection | abhmidat/atigzim |
| Rooms and lobby | Create, join by link or code, ready-up, countdown | atigzim |
| Race | Same problem and clock for everyone, Run and Submit, penalties, ranking | ikarouat |
| Live board | WebSocket progress, provisional ranks, timer | ikarouat |
| Reconnection | Grace period, full state replay after a reload | ikarouat |
| Spectator mode | Watch a race live with a room code | atigzim |
| Judge and sandbox | Compile and run untrusted code safely; verdicts AC/WA/TLE/MLE/RE/CE | mohben-t |
| AI generator | LLM drafts, six validation gates, review CLI, bank import/export | ikarouat |
| Ratings | Elo for players; learned difficulty for problems | atigzim |
| Profile and statistics | Elo, races, wins, losses, solves, skills radar, history, match detail | abhmidat/atigzim |
| Leaderboard | Best players by Elo | abhmidat/atigzim |
| Achievements and avatars | 5 achievements, 10 avatars unlocked by playing | abhmidat/atigzim |
| Legal pages | Privacy Policy, Terms of Service | ikarouat |
| Deployment | Docker Compose, nginx HTTPS, health checks, backups | abouknan |

## Modules

| Module | Type | Points | How it is implemented |
|---|---|---|---|
| Web — frameworks for frontend and backend | Major | 2 | React (frontend), Django (API and game server) |
| Web — real-time features with WebSockets | Major | 2 | `/ws`: room state, live board and verdicts pushed to every client; heartbeat; grace period; reconnection replays the race |
| Gaming — complete web-based game | Major | 2 | The race: rules and win/loss below |
| Gaming — remote players | Major | 2 | Players on different computers; server clock with client offset (latency); 30 s grace period; reconnection |
| Gaming — multiplayer (3+ players) | Major | 2 | Up to 8 players per room, same reveal time for all, one ranking |
| DevOps — backend as microservices | Major | 2 | API (REST), game server (WebSocket), judge workers (Redis queue), generator (CLI); one job each; contracts in `backend/races/protocol.py` and `judge/worker/jobs.py` |
| DevOps — log management with ELK | Major | 2 | Every service's logs go to Logstash (parsed, secrets removed) then Elasticsearch; Kibana dashboard; 7-day retention; nightly snapshots kept 30 days; logins required, no public Elasticsearch port. `infra/elk/` |
| DevOps — monitoring with Prometheus and Grafana | Major | 2 | Metrics from the API, game server and judge and from Postgres and Redis (exporters); provisioned Grafana dashboard; 7 alert rules sent by Alertmanager; Grafana login over HTTPS. `infra/prometheus/`, `infra/grafana/` |
| Module of choice — AI problem-generation pipeline | Major | 2 | See justification below |
| Web — ORM | Minor | 1 | Django ORM for the API, game server, jobs and generator (`backend/*/models.py`) |
| User Management — game statistics and match history | Minor | 1 | Wins, losses, Elo, leaderboard rank, topic levels, history with dates, results and opponents, achievements |
| Gaming — spectator mode | Minor | 1 | "Watch" a room by code: live board, no Run/Submit |
| Gaming — gamification | Minor | 1 | Achievements, leaderboard, topic levels 0–10, avatars as rewards; stored in the database; unlock notice and progress bars; rules on the Avatars page |
| **Total** | | **22** | 14 required + at most 5 bonus points counted | |


### Rules of the game (win/loss condition)

1. Everyone gets the same problem at the same server time. The race lasts 15 minutes.
2. A player who passes every hidden test has **solved**. Solvers rank above non-solvers.
3. Solvers are ordered by **adjusted time = solve time + 20 s × rejected submissions** before the
   accepted one. Lowest wins. A compile error doesn't count as a rejection; Run never counts.
4. Non-solvers are ordered by the most hidden tests passed in one submission, then by who got
   there first. Players who left or disconnected for more than 30 s (forfeit) rank last.
5. The **winner** is rank 1 with a solve; everyone else loses. Elo ratings change after every race.

Code: `backend/races/engine/ranking.py`.

### Module of choice: AI problem-generation pipeline (Major, 2 points)

- **Why we chose it:** a coding race needs many good problems of known difficulty. Writing them
  by hand doesn't scale, and an LLM alone makes wrong problems: statements that don't match the
  solution, tests that break the constraints, "hard" problems that a naive solution passes.
- **Technical challenges:** never trusting LLM output. Each problem package (statement, reference
  solution, brute force, test generator, validator, difficulty estimate) must pass six gates,
  all executed in the same sandbox as player code: (1) everything compiles; (2) every generated
  input passes the validator; (3) the reference matches the statement's samples; (4) reference
  and brute force agree on many random small inputs; (5) the reference is fast on the largest
  tests, which sets the time limit; (6) the brute force is too slow on them, so the intended
  algorithm matters. Then a human reviews and approves. Tests are frozen (stored with SHA-256
  hashes) at approval. Generation jobs never slow down races: race jobs go first in the queue.
- **Value:** an endless, validated problem bank. Difficulty is estimated by the LLM, then
  **learned** from real races (problems get an Elo rating), and the two can be compared.
- **Why Major:** it combines an external LLM API with structured output, a multi-stage
  validation pipeline over a distributed sandboxed judge, a review workflow and a learned
  difficulty model. Code: `backend/generator` (67 tests), validation jobs in `judge`.

## Resources

- Subject: ft_transcendence v21.2.
- [React](https://react.dev/learn), [React Router](https://reactrouter.com/), [Tailwind CSS](https://tailwindcss.com/docs), [CodeMirror 6](https://codemirror.net/docs/)
- [Django](https://docs.djangoproject.com/en/5.2/), [Django REST Framework](https://www.django-rest-framework.org/), [Django Channels](https://channels.readthedocs.io/), [Celery](https://docs.celeryq.dev/)
- [PostgreSQL](https://www.postgresql.org/docs/17/), [Redis lists and BLPOP](https://redis.io/docs/latest/commands/blpop/)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) (argon2id settings), [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [bubblewrap](https://github.com/containers/bubblewrap), `man prlimit`, `man user_namespaces`
- [Elo rating system](https://en.wikipedia.org/wiki/Elo_rating_system)
- [Docker Compose](https://docs.docker.com/compose/), [nginx reverse proxy and WebSockets](https://nginx.org/en/docs/http/websocket.html)
- [DeepSeek API](https://api-docs.deepseek.com/), [Anthropic API](https://docs.anthropic.com/)

### How AI was used

- **Inside the product:** the problem generator calls an LLM (DeepSeek, or Anthropic's Claude)
  to draft problem packages. Only a topic and a target difficulty are sent, never user data. Every generated
  program is untrusted and runs only in the sandbox; a human approves every problem.
- **While building it:** Claude (Anthropic) was used as an assistant for design discussions
  (game rules, service contracts, database schema), code review, tests and documentation.
  Claude Code ran a full audit against the subject: it ran every test, tested failures (database,
  Redis, judge, game-server restarts), fixed two deployment bugs, filled the legal pages and
  wrote this README's structure. At the DevOps member's request, Claude Code wrote the ELK and
  Prometheus/Grafana setup (`infra/elk/`, `infra/prometheus/`, `infra/grafana/`, the metrics
  code, the compose and nginx changes), tested it, and documented it. Claude was also used to
  clean the repository before the evaluation (removing prototypes, browser test scripts and
  working notes). Claude Code also rewrote the API, the game server, the judge
  worker and the generator from TypeScript to Python (`backend/`, `judge/`).
  TEAM: list your own uses (who, which tool, which task).

## Known limitations

- The starter bank has only 5 hand-written problems (no "hard" one); players who race often see
  repeats until generated problems are approved.
- The judge measures wall-clock time, so a very busy machine can turn a borderline solution into
  TLE. Memory-limit detection is a heuristic (`judge/README.md`).
- The judge needs unprivileged user namespaces on the host (see Prerequisites).
- One game-server process keeps every room in memory: restarting it aborts the races in progress
  (players are told, and the matches are marked aborted).
- The certificate is self-signed (local deployment).
- Showing the AI generation module live needs a DeepSeek or Anthropic API key in `.env`; the
  five starter problems are hand-written.
- Deleting an account is done by the team on request (no self-service button yet).
- The logging stack needs memory: about 2.3 GB for Elasticsearch, Logstash and Kibana. On a busy
  machine the judge gets slower too.
- Inside the Docker network, Elasticsearch talks plain HTTP (only the containers can reach it,
  and it requires a password). Browsers reach Kibana and Grafana only over HTTPS.
- Log archives are stored on the same machine (a Docker volume). For real disaster recovery,
  copy the `log-archive` volume to another machine.

## License

See `LICENSE`.
