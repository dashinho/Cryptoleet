# Problem generator

Offline CLI that fills the problem bank: an LLM (DeepSeek or Claude) drafts a problem package, six validation gates check it through the judge's sandbox, and a team member reviews it. Not needed to play: races only read approved problems. It is part of the Django project because it uses the same tables (`problems/models.py`), but it is not a web service: each command starts, does its work and ends. Judge contract: `judge/worker/jobs.py`.

| File | What |
|---|---|
| `cli.py` | The commands |
| `llm.py`, `deepseek.py`, `drafters.py` | The prompt, Claude, DeepSeek, and choosing between them |
| `package.py` | The shape and limits of a draft |
| `gates.py` | The six checks |
| `judge.py` | Sends programs to the judge and waits for the results |
| `generate.py` | One batch, from draft to "waiting for review" |
| `bank.py` | Rows and test files, approve, reject, retire |
| `bank_file.py` | Export and import |
| `settings.py` | Small Django settings: the bank's tables only, no web secrets |

## Commands

```sh
docker compose run --rm generator generate --topic "prefix sums" --difficulty 1500 --count 5
docker compose run --rm generator list --status pending_review
docker compose run --rm generator review <id> [--programs]
docker compose run --rm generator approve <id> --by <login>
docker compose run --rm generator reject <id> --by <login> --note "two valid answers for n = 1"
docker compose run --rm generator retire <id>
docker compose run --rm generator retire-batch <batchId>
docker compose run --rm generator export-bank /export/bank.json     # ./bank-export/ on your machine
docker compose run --rm generator import-bank /export/bank.json
```

Without Docker, in `backend/`: `uv run python -m generator <command>`. Environment: see `backend/.env.example`. `generate` needs Redis, a running judge worker and LLM credentials: `DEEPSEEK_API_KEY`, or `ANTHROPIC_API_KEY`. `LLM_PROVIDER=deepseek|anthropic` picks one; left empty, Anthropic wins if both are set. A bad key or an empty balance stops the batch at the first draft; every other command needs only the database and `BANK_DIR`.

**Shipping a bank to evaluators:** generate and approve problems once, `export-bank`, commit the JSON, and run `import-bank` on a fresh install. Import is idempotent and needs no API key. `docker compose up` already imports the five hand-written starter problems in [`bank-seed/`](../../bank-seed/README.md) on every start (the `seed-bank` service), so a fresh install can race without generating anything.

## What a run does

1. One `generation_batches` row (model, prompt version), then per draft:
2. **Draft**: the LLM returns a package. Claude (`ANTHROPIC_MODEL`, default `claude-opus-5-5`) answers with schema-constrained structured output (prompt `v1`). DeepSeek (`DEEPSEEK_MODEL`, default `deepseek-v4-pro`, `deepseek.py`) has only a JSON mode, so its prompt adds an example of the shape (prompt `v1-json`). Either way the package holds the statement, 2–3 samples, test sizes, and four Python 3 programs (reference, brute force, test generator `gen.py <seed> <size>`, validator). Only the fixed prompt, the topic, the target difficulty and a variation number are sent.
3. **Check**: the package is validated against strict limits (`package.py`). A malformed draft is counted and dropped.
4. Stored as `validating` with its programs, then the **gates**, each a `run` job on `judge:queue:validation`:
   1. every program builds;
   2. every generated input (3 small, 3 medium, 4 large hidden tests and 30 small cross-check inputs) and every sample passes the validator, and no input is over 1 MB;
   3. the reference reproduces the statement's sample outputs;
   4. reference and brute force agree on the 30 small inputs;
   5. the reference passes every hidden test; time limit = 3 × its slowest run, rounded up to 100 ms, between 1 and 5 s;
   6. the brute force runs out of time on a large test at that limit (skipped below difficulty 1400).
5. **Pass**: test files are written to `BANK_DIR/<id>/sample|hidden/NN.in|out` (hidden outputs from the reference), `test_cases` rows with SHA-256 hashes, status `pending_review`. These tests are frozen; races never run the generator again. **Fail**: `rejected` with `failed_gate` and `failure_note`.

The generator never executes generated code itself, not even in tests: the judge runs it in the sandbox. Judge results come back on a reply list unique to each CLI run (`judge:results:generator:<uuid>`), deleted at the end.

## Tests

```sh
cd backend
uv sync
sh generator/tests/run.sh       # 67 tests, on a temporary PostgreSQL container (needs Docker)
```

No program source is executed and nothing is sent to a language model: a fake judge answers from a Python model of each program, and the API calls stop at a fake HTTP transport, which checks what would have been sent.

**Checked by hand** on 26 Dec 2026: a `generate` run with the real judge, where a small local server answered in place of DeepSeek. **Not checked:** a live answer from DeepSeek or Claude, which needs a paid key.
