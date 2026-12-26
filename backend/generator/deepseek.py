"""Drafting problem packages with DeepSeek (https://api-docs.deepseek.com).

It has a JSON mode but can't be held to a schema, so the prompt shows an example of the shape. The
answer then gets the same checks as any draft."""
from typing import Any

import httpx2

from core import strict_json
from generator.llm import MAX_TOKENS, SYSTEM_PROMPT, DraftError, DraftRequest, user_prompt

DEFAULT_MODEL = "deepseek-v4-pro"
BASE_URL = "https://api.deepseek.com"
TIMEOUT_SECONDS = 20 * 60

JSON_SHAPE = r"""Reply with one json object and nothing else, with exactly these keys (strings use \n for line breaks):
{
  "title": "Short Title",
  "statementMd": "Markdown statement with ## Input, ## Output, ## Constraints and ## Examples",
  "tags": ["prefix sums"],
  "estimatedDifficulty": 1500,
  "difficultyNote": "One sentence justifying the rating.",
  "samples": [{ "input": "3\n1 2 3\n", "output": "6\n" }],
  "testSizes": { "small": 10, "medium": 1000, "large": 100000 },
  "programs": {
    "reference": "Python 3 source",
    "bruteForce": "Python 3 source",
    "testGenerator": "Python 3 source",
    "validator": "Python 3 source"
  }
}"""

STOPPED = {
    "length": f"the draft was cut off at max_tokens ({MAX_TOKENS})",
    "content_filter": "the model declined (content filter)",
    "insufficient_system_resource": "DeepSeek ran out of capacity mid-draft; try again later",
}


class DeepSeekDrafter:
    prompt_version = "v1-json"  # not Claude's: this prompt has an example instead of a schema

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL, base_url: str = BASE_URL, transport: httpx2.BaseTransport | None = None):
        self.model = model
        self._client = httpx2.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT_SECONDS,
            transport=transport,  # replaced in tests
        )

    def draft(self, request: DraftRequest) -> Any:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{JSON_SHAPE}"},
                {"role": "user", "content": user_prompt(request)},
            ],
            "response_format": {"type": "json_object"},
            "reasoning_effort": "high",
            "max_tokens": MAX_TOKENS,
            "stream": False,
        }
        try:
            response = self._client.post("/chat/completions", json=body)
        except httpx2.HTTPError as err:
            raise DraftError(f"could not reach the DeepSeek API: {err}") from err
        if not response.is_success:
            raise _http_error(response)
        # While the model thinks, DeepSeek sends blank lines; JSON ignores them.
        completion = _json(response.text)
        if not isinstance(completion, dict):
            raise DraftError("the DeepSeek API returned a response that is not JSON")
        choice = (completion.get("choices") or [{}])[0]
        reason = choice.get("finish_reason")
        if reason != "stop":
            raise DraftError(STOPPED.get(reason, f"unexpected finish_reason from DeepSeek: {reason or 'none'}"))
        package = _json((choice.get("message") or {}).get("content") or "")
        if package is None:
            raise DraftError("the model returned no parseable package")
        return package


def _json(text: str) -> Any:
    try:
        return strict_json.loads(text)
    except ValueError:
        return None


def _http_error(response: httpx2.Response) -> DraftError:
    answer = _json(response.text)
    error = answer.get("error") if isinstance(answer, dict) else None
    message = (error.get("message") if isinstance(error, dict) else None) or response.text.strip()[:200] or "no details"
    match response.status_code:
        case 401:
            return DraftError("the DeepSeek API rejected the credentials (check DEEPSEEK_API_KEY)", fatal=True)
        case 402:
            return DraftError("the DeepSeek account has no balance left: top it up at platform.deepseek.com", fatal=True)
        case 429:
            return DraftError("rate limited by the DeepSeek API; try again later")
        case 400 | 422:
            return DraftError(f"the DeepSeek API rejected the request: {message}", fatal=True)
        case status:
            return DraftError(f"DeepSeek API error {status}: {message}")
