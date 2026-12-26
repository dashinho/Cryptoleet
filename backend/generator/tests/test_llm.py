"""The requests sent to the language models, and what each kind of answer becomes. No network."""
import json

import anthropic
import httpx2
import pytest

from generator import deepseek, llm
from generator.drafters import create_drafter
from generator.llm import DraftError, DraftRequest
from generator.package import parse_package
from generator.tests.fakes import package

REQUEST = DraftRequest("prefix sums", 1500, 7)


def claude(answer, sent=None):
    def reply(request: httpx2.Request) -> httpx2.Response:
        if sent is not None:
            sent.append((dict(request.headers), json.loads(request.content)))
        return answer

    http = httpx2.Client(transport=httpx2.MockTransport(reply))
    return llm.ClaudeDrafter(client=anthropic.Anthropic(api_key="k", http_client=http, max_retries=0))


def stream(text="", stop="end_turn", details=None) -> httpx2.Response:
    message = {"id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
    events = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None, "stop_details": details}, "usage": {"output_tokens": 5}},
        {"type": "message_stop"},
    ]
    body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, text=body)


def test_what_claude_is_asked():
    sent = []
    assert parse_package(claude(stream(json.dumps(package())), sent).draft(REQUEST)).title == "Sum of a List"
    [(headers, body)] = sent
    assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
    assert (body["model"], body["max_tokens"], body["stream"]) == ("claude-opus-5-5", 64000, True)
    assert body["thinking"] == {"type": "adaptive"} and body["fallbacks"] == "default"
    assert body["output_config"]["effort"] == "high"
    schema = body["output_config"]["format"]["schema"]
    assert body["output_config"]["format"]["type"] == "json_schema" and schema["additionalProperties"] is False
    assert set(schema["required"]) == set(package())
    assert body["system"] == llm.SYSTEM_PROMPT
    text = "Topic: prefix sums\nTarget difficulty: 1500\nVariation: 7 (make this problem clearly different from other variations on the same topic)"
    assert body["messages"] == [{"role": "user", "content": text}]


@pytest.mark.parametrize(
    "answer, message, fatal",
    [
        (stream(stop="refusal", details={"type": "refusal", "category": "cyber", "explanation": None}), r"declined \(cyber\)", False),
        (stream(stop="refusal"), "declined", False),
        (stream('{"title": "cut', stop="max_tokens"), "cut off at max_tokens", False),
        (stream("not json"), "no parseable package", False),
        (stream("{}", stop="schema_enforcement_failed"), "no parseable package", False),
        (httpx2.Response(401, json={"error": {"message": "bad key"}}), "ANTHROPIC_API_KEY", True),
        (httpx2.Response(429, json={"error": {"message": "slow down"}}), "rate limited", False),
        (httpx2.Response(400, json={"error": {"message": "nope"}}), "rejected the request", False),
        (httpx2.Response(529, json={"error": {"message": "busy"}}), "API error 529", False),
    ],
)
def test_when_claude_gives_no_draft(answer, message, fatal):
    with pytest.raises(DraftError, match=message) as caught:
        claude(answer).draft(REQUEST)
    assert caught.value.fatal is fatal


def seek(answer: httpx2.Response, sent=None) -> deepseek.DeepSeekDrafter:
    def reply(request):
        if sent is not None:
            sent.append((request.url, request.headers["authorization"], json.loads(request.content)))
        return answer

    return deepseek.DeepSeekDrafter("secret", transport=httpx2.MockTransport(reply))


def completion(content, finish="stop") -> httpx2.Response:
    # DeepSeek sends blank lines while the model thinks.
    return httpx2.Response(200, text="\n\n" + json.dumps({"choices": [{"finish_reason": finish, "message": {"content": content}}]}))


def test_what_deepseek_is_asked():
    sent = []
    assert seek(completion(json.dumps(package())), sent).draft(REQUEST) == package()
    [(url, authorization, body)] = sent
    assert (str(url), authorization) == ("https://api.deepseek.com/chat/completions", "Bearer secret")
    assert (body["model"], body["response_format"], body["stream"]) == ("deepseek-v4-pro", {"type": "json_object"}, False)
    system = body["messages"][0]["content"]
    assert system.startswith(llm.SYSTEM_PROMPT) and "json object" in system


def test_the_example_shape_is_json_with_the_right_keys():
    example = json.loads(deepseek.JSON_SHAPE.split("\n", 1)[1])
    assert example.keys() == package().keys() and example["programs"].keys() == package()["programs"].keys()


@pytest.mark.parametrize(
    "answer, message, fatal",
    [
        (httpx2.Response(401, json={"error": {"message": "x"}}), "DEEPSEEK_API_KEY", True),
        (httpx2.Response(402, json={"error": {"message": "x"}}), "no balance left", True),
        (httpx2.Response(422, json={"error": {"message": "bad field"}}), "bad field", True),
        (httpx2.Response(429, text=""), "rate limited", False),
        (httpx2.Response(500, text="oops"), "API error 500: oops", False),
        (httpx2.Response(200, text="<html>"), "not JSON", False),
        (completion("", "length"), "cut off at max_tokens", False),
        (completion("", "content_filter"), "declined", False),
        (completion("", "other"), "unexpected finish_reason from DeepSeek: other", False),
        (completion("not json"), "no parseable package", False),
        (completion(None), "no parseable package", False),
    ],
)
def test_when_deepseek_gives_no_draft(answer, message, fatal):
    with pytest.raises(DraftError, match=message) as caught:
        seek(answer).draft(REQUEST)
    assert caught.value.fatal is fatal


def test_which_model_drafts():
    both = {"ANTHROPIC_API_KEY": "a", "DEEPSEEK_API_KEY": "d"}
    assert create_drafter(both).model == llm.DEFAULT_MODEL
    assert create_drafter({"DEEPSEEK_API_KEY": "d", "ANTHROPIC_API_KEY": ""}).model == deepseek.DEFAULT_MODEL
    assert create_drafter(both | {"LLM_PROVIDER": " DeepSeek ", "DEEPSEEK_MODEL": "m"}).model == "m"
    assert create_drafter(both | {"ANTHROPIC_MODEL": "claude-x"}).model == "claude-x"
    for env, message in [({}, "no LLM credentials"), ({"LLM_PROVIDER": "anthropic"}, "ANTHROPIC_API_KEY"), ({"LLM_PROVIDER": "deepseek"}, "DEEPSEEK_API_KEY"), (both | {"LLM_PROVIDER": "gpt"}, "must be")]:
        with pytest.raises(DraftError, match=message):
            create_drafter(env)
