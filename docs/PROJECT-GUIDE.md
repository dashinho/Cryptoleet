# Project guide

What each part of Cryptoleet does, how the parts work together, and why they are built this way.

The backend, the judge and the problem generator were first written in TypeScript. They are now all in Python. The frontend is still TypeScript, because it runs in the browser.

1. [The whole picture](#1-the-whole-picture)
2. [One race, step by step](#2-one-race-step-by-step)
3. [API](#3-api-backend-service-api)
4. [Game server](#4-game-server-backend-service-game)
5. [Background jobs](#5-background-jobs-backend-service-jobs)
6. [Database and migrations](#6-database-and-migrations)
7. [Judge](#7-judge-judge)
8. [Problem generator](#8-problem-generator-backendgenerator)
9. [Docker, logs and monitoring](#9-docker-logs-and-monitoring)
10. [What replaced what](#10-what-replaced-what)
11. [Decisions and reasons](#11-decisions-and-reasons)
12. [What changed in behaviour](#12-what-changed-in-behaviour)
13. [Tests, and what was not tested](#13-tests-and-what-was-not-tested)
14. [Where do I change…?](#14-where-do-i-change)

## 1. The whole picture

| Folder | What | Language |
|---|---|---|
| `frontend/` | The site players see | TypeScript, React |
| `backend/` | API, game server, background jobs, problem generator | Python, Django |
| `judge/` | Runs players' code safely | Python |
| `bank-seed/` | Five hand-written problems, loaded at every start | Python, JSON |
| `infra/` | nginx, logs (ELK), monitoring (Prometheus, Grafana) | Configuration |
| `scripts/e2e/` | Tests that play whole races on the running site | JavaScript |

```
Browser ──HTTPS──▶ nginx ──/api──▶ api  ──┐
                     └─────/ws───▶ game ──┼──▶ PostgreSQL ◀── jobs, generator
                                     │    
                                     ▼    
                                   Redis (queues) ◀──▶ judge ──▶ sandbox
```

The full diagram, with every queue and table (open it to zoom):

[![Architecture of Cryptoleet](architecture/architecture.svg)](architecture/architecture.svg)

Its source is `docs/architecture/architecture.puml`. After a change, draw it again from the project folder:

```sh
cd docs/architecture
for t in svg png; do docker run --rm -i plantuml/plantuml -pipe -t$t < architecture.puml > architecture.$t; done
```

`api`, `game`, `jobs` and `generator` are four processes made from the same code and the same Docker image. `judge` is a separate program with its own image and **no access to the database**.

## 2. One race, step by step

1. A player signs up. `api` stores the account and sends a session cookie.
2. The browser opens a WebSocket to `game`, which reads the same cookie.
3. A player creates a room and others join with its code. When everyone is ready, `game` picks an approved problem near the players' level.
4. A countdown runs, then everyone gets the problem at the same moment.
5. A player submits code. `game` puts a job in a Redis list.
6. `judge` takes the job, compiles the code, runs it on the hidden tests and puts the verdict in another Redis list.
7. `game` reads the verdict and updates everyone's board.
8. When the race ends, `game` saves the ranks, ratings and achievements in one transaction.
9. Profile, history and leaderboard pages read those results through `api`.

## 3. API (`backend/`, service `api`)

Accounts, profiles, match history, leaderboard and avatars, over HTTP. Built with Django REST Framework.

| Folder | What |
|---|---|
| `accounts/` | Sign-up, log-in, log-out. Passwords are stored as argon2 hashes |
| `progression/` | Rating, achievements, topic skills, avatars, profile, leaderboard |
| `races/` | Match history and match detail |
| `core/` | Shared: errors, input checks, rate limits, logs, metrics |
| `config/` | Settings and URLs |

- **Sessions.** The cookie is a signed token (JWT), and each session also has a row in the database. Both must be valid, so logging out works at once.
- **Protection.** Writes from another site are refused (`Origin` check), and requests are limited per IP address.
- **Same contract as before.** URLs, JSON and error codes did not change.

All routes: [`backend/README.md`](../backend/README.md).

## 4. Game server (`backend/`, service `game`)

Rooms and live races, over WebSocket. Built with Django Channels.

| File | What |
|---|---|
| `races/engine/` | The rules: room states, ranking, problem choice. No network and no database, so it is easy to test |
| `races/consumers.py`, `protocol.py` | The WebSocket, and the shape of every message |
| `races/store.py`, `results.py` | Reading problems, saving results |
| `judging/client.py` | Sends jobs to the judge, receives verdicts |

- **One event at a time per room.** Two verdicts arriving together can't give two players the same rank.
- **The server's clock decides** every time, never the player's.
- **Run only one.** Rooms live in this process's memory. After a restart, open races are marked aborted.

## 5. Background jobs (`backend/`, service `jobs`)

A Celery worker with one task: every hour it deletes expired sessions (`accounts/tasks.py`). The site works without it.

## 6. Database and migrations

PostgreSQL. Django's models (`backend/*/models.py`) describe the tables, and its migrations create them.

The command `manage.py setup_database` runs at every start:

- **New database:** creates the tables.
- **Database from the TypeScript version:** compares every column, index and constraint with what is expected. If all match, it only adds Django's own history table. If something differs, it says what and changes nothing.

No existing data is changed or deleted. To change a table, edit the model, run `manage.py makemigrations`, and commit the new file.

## 7. Judge (`judge/`)

Runs code written by strangers, so it is the most sensitive part. It is a small Python program with three dependencies (Redis, Prometheus, pydantic).

| File | What |
|---|---|
| `worker/loop.py` | Takes jobs from Redis, sends back exactly one result per job |
| `worker/jobs.py` | The shape and limits of a job |
| `worker/judge.py` | Compiles, runs the tests, compares, chooses the verdict |
| `worker/sandbox.py` | Runs one program in the sandbox |

**Two queues.** `judge:queue:race` (players) always goes before `judge:queue:validation` (generator).

**The sandbox.** Each compile and each run gets a new one, made with bubblewrap. Inside it, a program has no network, sees no files except the system's programs and its own code, can't write outside a 64 MB `/tmp`, and has no rights. Its time, memory, processes and output are limited. The expected answers never enter the sandbox: the worker compares outputs outside.

**Verdicts.**

| Verdict | Meaning |
|---|---|
| AC | Every test passed |
| WA | A wrong answer |
| TLE | Too slow |
| MLE | Too much memory |
| RE | It crashed |
| CE | It did not compile |

If the sandbox itself fails, the job gets an error and never a verdict: a player is not punished for a server problem. At start the judge checks that the sandbox works, and refuses to run if it doesn't.

Every protection and the remaining risks: [`judge/README.md`](../judge/README.md).

## 8. Problem generator (`backend/generator/`)

A command-line tool that fills the problem bank. Players don't need it: races only use approved problems.

```
language model ──▶ shape and size checks ──▶ six gates ──▶ a person approves ──▶ races
```

1. **Draft.** Claude or DeepSeek writes a problem with four programs: a good solution, a slow but simple one, a test maker and an input checker.
2. **Gates.** All of those programs run in the judge's sandbox, never in the generator:
   1. the programs compile;
   2. the checker accepts every sample and every generated input;
   3. the good solution gives the sample answers of the statement;
   4. both solutions agree on 30 small inputs;
   5. the good solution is fast enough; its slowest run sets the time limit;
   6. the slow solution is too slow, so the right algorithm matters (from difficulty 1400).
3. **Freeze.** The tests are written to the bank with their SHA-256 hashes, and never change after that.
4. **Review.** A person reads the problem, then approves or rejects it.

```sh
make gen TOPIC="greedy" DIFFICULTY=1600 COUNT=2
make pending
make review ID=<id>
make approve ID=<id> BY=<login>
```

Only the topic, the difficulty and a number are sent to the language model, never user data. All commands: [`backend/generator/README.md`](../backend/generator/README.md).

## 9. Docker, logs and monitoring

`make` starts everything. `docker-compose.yml` describes it:

| Service | Image | What |
|---|---|---|
| `migrate` | backend | Prepares the database, then stops |
| `seed-bank` | backend | Loads the starter problems, then stops |
| `api`, `game`, `jobs` | backend | See above |
| `judge` | judge | See above. Not privileged, no capabilities |
| `generator` | backend | Only when you call it |
| `proxy` | nginx + built frontend | HTTPS, and sends requests to `api` and `game` |
| `db`, `redis` | official images | Data, and queues |

- **Logs.** The services print one JSON object per line. Logstash reads them and Kibana shows them. The format is the same as before, so the dashboards still work.
- **Metrics.** Prometheus reads `/metrics` of `api`, `game` and `judge`; Grafana shows them. Metric names are the same as before.

## 10. What replaced what

| Before (TypeScript) | Now (Python) |
|---|---|
| `services/api` (Fastify) | `backend/` with Django REST Framework |
| `services/game-server` (ws) | `backend/races/` with Django Channels |
| `services/judge` | `judge/worker/` |
| `services/generator` | `backend/generator/` |
| `packages/db` (Drizzle) | `backend/*/models.py` and `migrations/` |
| zod | DRF-style checks in `core/validation.py`; pydantic in the judge and generator |
| prom-client, pino | `prometheus-client`, `logging` with a JSON format |
| `infra/node-service.Dockerfile` | `backend/Dockerfile`, `judge/Dockerfile` |

The last TypeScript version is in git, commit `b5e5ee4`.

## 11. Decisions and reasons

| Decision | Reason |
|---|---|
| The judge shares no code with Django | It runs hostile code, so it should know as little as possible: no database, no secrets |
| The generator is inside the Django project | It writes the same tables, so they are described only once |
| The generator has its own small settings | It never receives the secret that signs sessions |
| The judge uses threads, one per job at a time | The work happens in other processes; threads keep the code simple |
| The judge runs on Debian's own Python 3.11 | It is the Python that players' programs had before, so results stay the same |
| `pydantic` in the judge and the generator | They receive data from outside with many limits; it also describes the shape asked of Claude |
| DeepSeek is called over HTTP, without a library | It is one request, and `httpx2` already comes with the Anthropic library |

## 12. What changed in behaviour

URLs, messages, tables, queues, commands and verdicts are the same. The differences:

- **Judge:** if Redis is away when a result is ready, the judge keeps trying until Redis is back. Before, it could give up and the result was lost.
- **Judge and generator:** the text after `malformed job:` or `malformed package:` is worded differently (pydantic instead of zod).
- **Generator:** ids are checked before the database is asked, and `<command> --help` works for each command.
- **API and game server:** listed in [`backend/README.md`](../backend/README.md#known-differences-from-the-typescript-services).

## 13. Tests, and what was not tested

```sh
make install
make test
```

| Tests | Number | Needs |
|---|---|---|
| Judge | 58, of which 31 in the real sandbox | Linux with bubblewrap, python3 and g++ |
| Generator | 67 | Docker (a temporary PostgreSQL) |
| Frontend | 21 | Node.js |
| Whole site | `scripts/e2e` | The site running, Chrome |

The API, game server and jobs have **no automatic tests in the project**: they were removed on request after passing. `scripts/e2e` still covers their main paths.

Checked on 26 December 2026, on Ubuntu 22.04: a fresh install, both end-to-end tests, a whole generator run with the real judge, and 42 jobs sent to the old and the new judge with the same answers.

Not checked: a live answer from Claude or DeepSeek (needs a paid key), Ubuntu 23.10 or newer as the host, and the Python judge on Docker Desktop.

## 14. Where do I change…?

| I want to… | Go to |
|---|---|
| Add an API route | `backend/config/urls.py` and the `views.py` of the right folder |
| Change a race rule | `backend/races/engine/` |
| Change a WebSocket message | `backend/races/protocol.py` **and** `frontend/src/lib/protocol.ts` |
| Add an achievement or avatar | `backend/progression/achievements.py` or `avatars.py` |
| Add a language | `judge/worker/languages.py`, `judge/Dockerfile`, `LANGUAGES` in `.env`, and the frontend's editor |
| Change the sandbox | `judge/worker/sandbox.py`, then run `judge/tests/test_sandbox.py` |
| Change the prompt for new problems | `backend/generator/llm.py` (and its version number) |
| Change a check on new problems | `backend/generator/gates.py` |
| Change a table | The model, then `manage.py makemigrations` |
