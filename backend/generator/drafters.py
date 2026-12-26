"""Picks the language model that drafts."""
from collections.abc import Mapping

from generator import deepseek, llm
from generator.llm import DraftError, Drafter


def create_drafter(env: Mapping[str, str]) -> Drafter:
    """LLM_PROVIDER chooses. Left empty: Anthropic if it has credentials, otherwise DeepSeek."""
    anthropic = any(env.get(name) for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"))
    key = env.get("DEEPSEEK_API_KEY")
    match env.get("LLM_PROVIDER", "").strip().lower() or ("anthropic" if anthropic else "deepseek" if key else ""):
        case "anthropic":
            if not anthropic:
                raise DraftError("LLM_PROVIDER=anthropic but no Anthropic credentials: set ANTHROPIC_API_KEY")
            return llm.ClaudeDrafter(env.get("ANTHROPIC_MODEL") or llm.DEFAULT_MODEL)
        case "deepseek":
            if not key:
                raise DraftError("LLM_PROVIDER=deepseek but DEEPSEEK_API_KEY is not set")
            return deepseek.DeepSeekDrafter(key, env.get("DEEPSEEK_MODEL") or deepseek.DEFAULT_MODEL, env.get("DEEPSEEK_BASE_URL") or deepseek.BASE_URL)
        case "":
            raise DraftError("no LLM credentials: set ANTHROPIC_API_KEY or DEEPSEEK_API_KEY in .env. The other commands work without them.")
        case _:
            raise DraftError(f'LLM_PROVIDER must be "anthropic" or "deepseek", not "{env["LLM_PROVIDER"]}"')
