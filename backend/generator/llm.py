"""Drafting problem packages with a language model: Claude here, DeepSeek in deepseek.py. Only the
rules, the topic, the target difficulty and a variation number are sent: never any user data."""
from typing import Any, NamedTuple, Protocol

import anthropic

from core import strict_json
from generator.package import Draft

PROMPT_VERSION = "v1"
DEFAULT_MODEL = "claude-opus-5-5"
MAX_TOKENS = 64_000


class DraftRequest(NamedTuple):
    topic: str
    difficulty: int
    variation: int  # makes the drafts of one batch differ; stored as problems.generation_seed


class DraftError(Exception):
    """No draft. `fatal` means that trying again can't help (bad key, no balance): the batch stops."""

    def __init__(self, message: str, fatal: bool = False):
        super().__init__(message)
        self.fatal = fatal


class Drafter(Protocol):
    model: str
    prompt_version: str

    def draft(self, request: DraftRequest) -> Any:
        """The model's package as decoded JSON, not checked yet."""


# The rules every provider gets. Change the prompt version when you change them.
SYSTEM_PROMPT = """\
You write competitive programming problems for Cryptoleet, a live coding race where players get the same problem at once and race to pass hidden tests.

Return one problem package as JSON matching the given schema.

Rules for the problem:
- Every input has exactly ONE correct output. No floating-point answers, no "print any valid answer". Output is compared token by token (whitespace-separated).
- The statement is Markdown with sections Input, Output, Constraints and Examples. No raw HTML. State every constraint precisely.
- samples: 2 or 3 examples. Their inputs and outputs must be exactly what the reference solution reads and prints, and must also appear in the statement's Examples.
- estimatedDifficulty is a Codeforces-style rating (800-3000); difficultyNote is one sentence justifying it.

Rules for the four programs (all Python 3, standard library only, read stdin, write stdout, no files, no network):
- reference: the intended efficient solution. It must solve the largest allowed input in well under 1.5 seconds in CPython.
- bruteForce: a deliberately simple, obviously correct solution written independently of the reference (exponential or quadratic is fine). It must finish in under 1 second on inputs of size testSizes.small.
- testGenerator: run as `python3 gen.py <seed> <size>`. Prints ONE valid input, deterministic for a given seed (use random.Random(seed)). "size" scales the input (typically n); every input it prints must respect the constraints.
- validator: reads one input from stdin and exits with code 0 if it respects every constraint and format rule in the statement, non-zero otherwise. It must accept every sample input.
- testSizes: small = a size the brute force handles quickly (at most 50); medium = a moderate size; large = the largest size the constraints allow, so the brute force is too slow on it."""


def user_prompt(request: DraftRequest) -> str:
    """The only part that differs between drafts."""
    return (
        f"Topic: {request.topic}\nTarget difficulty: {request.difficulty}\n"
        f"Variation: {request.variation} (make this problem clearly different from other variations on the same topic)"
    )


class ClaudeDrafter:
    """Structured output (the answer has to fit Draft), adaptive thinking, and Anthropic's own fallback
    to another model if this one declines."""

    prompt_version = PROMPT_VERSION

    def __init__(self, model: str = DEFAULT_MODEL, client: anthropic.Anthropic | None = None):
        self.model = model
        self._client = client or anthropic.Anthropic()

    def draft(self, request: DraftRequest) -> Any:
        try:
            # Streamed, because a package (a statement and four programs) can take long.
            with self._client.beta.messages.stream(
                model=self.model,
                max_tokens=MAX_TOKENS,
                thinking={"type": "adaptive"},
                output_config={"effort": "high", "format": {"type": "json_schema", "schema": anthropic.transform_schema(Draft)}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt(request)}],
            ) as stream:
                message = stream.get_final_message()
        except anthropic.AuthenticationError as err:
            raise DraftError("the Anthropic API rejected the credentials (check ANTHROPIC_API_KEY)", fatal=True) from err
        except anthropic.RateLimitError as err:
            raise DraftError("rate limited by the Anthropic API; try again later") from err
        except anthropic.BadRequestError as err:
            raise DraftError(f"the Anthropic API rejected the request: {err.message}") from err
        except anthropic.APIStatusError as err:
            raise DraftError(f"Anthropic API error {err.status_code}: {err.message}") from err
        except anthropic.APIError as err:
            raise DraftError(f"could not reach the Anthropic API: {err}") from err

        if message.stop_reason == "refusal":
            raise DraftError(f"the model declined ({(message.stop_details and message.stop_details.category) or 'no category'})")
        if message.stop_reason == "max_tokens":
            raise DraftError("the draft was cut off at max_tokens")
        text = next((block.text for block in reversed(message.content) if block.type == "text"), "")
        try:
            if message.stop_reason == "end_turn":
                return strict_json.loads(text)
        except ValueError:
            pass
        raise DraftError("the model returned no parseable package")
