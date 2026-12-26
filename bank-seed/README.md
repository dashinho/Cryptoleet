# Starter bank

Five hand-written problems, loaded into the database and the `bank` volume on every `docker compose up` by the one-shot `seed-bank` service, so a fresh install can race without an Anthropic API key. Problems made by the generator are added next to them.

| Problem | Rating | Band | Idea |
|---|---|---|---|
| Rising Days | 1000 | easy | one pass |
| Bracket Repair | 1200 | easy | greedy depth counter |
| Target Stretches | 1500 | medium | prefix sums + hash map |
| Lecture Halls | 1600 | medium | sort events, sweep |
| Longest Climb | 1900 | medium | LIS in O(n log n) |

There is no hard (2000+) problem yet. All five are hand-written, not LLM-generated: the AI generation module still has to be shown with a live `generate` run.

Checked through the real sandbox (5 Dec 2026): every reference passes every test in under 130 ms against the 2 s limit, and the Python brute forces time out on the largest tests of the three medium problems. In C++, a quadratic solution still passes Lecture Halls (about 0.6 s at n = 5·10^4) and only just fails Target Stretches and Longest Climb, so those three play easier in C++. Fixing that needs bigger tests than are worth committing. The learned problem ratings correct the difficulty as games are played. With five problems, a group that plays often will see repeats: the game server picks an unseen problem near the room's average rating, and falls back to the one they saw longest ago.

## Files

- `problems/<n>-<slug>/`: `meta.json` (fixed id, title, tags, rating, limits, sample inputs, test sizes), `statement.md`, and four Python programs: `reference.py`, `brute.py`, `gen.py` (`gen.py <seed> <size>`), `validator.py`. Same rules as generated problems (see the prompt in `backend/generator/llm.py`).
- `build.py`: runs the programs and writes `starter-bank.json`. It checks that the validator accepts every sample and generated input, that the reference and the brute force agree on 30 small inputs and on every small and medium hidden test, and that each sample is in the statement. Expected outputs come from the reference. The output is deterministic.
- `starter-bank.json`: the `cryptoleet-bank` v1 file that `import-bank` reads. Generated; don't edit it by hand.

The checks run on your machine, not in the sandbox. That's fine for programs we wrote ourselves; LLM-written programs only ever run through the generator's gates in the judge.

## Change or add a problem

```sh
python bank-seed/build.py          # Python 3.10+, standard library only; about a minute
```

A new problem needs a new folder with a new random UUID in `meta.json`. **Don't change a problem that has been raced**: import never overwrites a problem row that already exists (only its test files), and match history refers to it. Retire it (`docker compose run --rm generator retire <id>`) and add a new one instead. A retired starter problem stays retired across restarts.

To load the bank by hand: `docker compose run --rm seed-bank`, or outside Docker, in `backend/`: `DATABASE_URL=… BANK_DIR=… uv run python -m generator import-bank ../bank-seed/starter-bank.json`.
