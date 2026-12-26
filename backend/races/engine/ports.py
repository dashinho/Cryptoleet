"""What the engine needs from the outside. races/store.py, problems/loader.py and judging/client.py
provide it for real, tests/unit/fakes.py in memory. User, room and problem ids are strings."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, NamedTuple, Protocol

if TYPE_CHECKING:
    from progression.elo import Rating
    from races.engine.ranking import RankEntry

Message = dict[str, Any]
TestPaths = dict[str, str]  # {"input": ..., "output": ...}, relative to the bank folder


class User(NamedTuple):
    id: str
    username: str


@dataclass(frozen=True)
class GameConfig:
    languages: list[str]
    race_duration_ms: int = 900_000
    countdown_ms: int = 3000
    grace_ms: int = 30_000
    judging_cap_ms: int = 60_000
    penalty_ms: int = 20_000
    max_players: int = 8
    max_code_bytes: int = 65_536
    submit_cooldown_ms: int = 3000
    run_cooldown_ms: int = 2000
    problem_min_games: int = 10
    start_rating: int = 1200


class Candidate(NamedTuple):
    id: str
    estimated_difficulty: int
    learned_rating: int | None = None
    games_played: int = 0
    last_seen_at: int | None = None


@dataclass(frozen=True)
class RaceProblem:
    id: str
    title: str
    statement_md: str
    limits: dict[str, int]
    estimated_difficulty: int
    band: str
    samples: list[dict[str, str]]  # contents, sent to the players
    sample_tests: list[TestPaths]
    hidden_tests: list[TestPaths]  # paths only: the judge reads the files, players never see them


class FinishResult(NamedTuple):
    """By user id. Only what this race added, not what the player already had."""

    rating_deltas: dict[str, int]
    achievements: dict[str, list[str]]
    avatars: dict[str, list[str]]


class Store(Protocol):
    async def create_match(self, match_id: str, code: str, created_by: str, duration_s: int) -> None: ...
    async def set_match_state(self, match_id: str, state: str, **changes: Any) -> None: ...
    async def add_match_players(self, match_id: str, user_ids: list[str]) -> None: ...
    async def player_ratings(self, user_ids: list[str]) -> "dict[str, Rating]": ...
    async def problem_candidates(self, user_ids: list[str]) -> list[Candidate]: ...
    async def load_problem(self, problem_id: str) -> RaceProblem: ...
    async def insert_submission(self, submission_id: str, match_id: str, user_id: str, lang: str, code: str, received_at: datetime) -> None: ...
    async def set_verdict(self, submission_id: str, verdict: str, passed: int | None, total: int | None) -> None: ...
    async def drop_pending(self, match_id: str) -> None: ...
    async def finish_match(self, match_id: str, problem_id: str, estimated_difficulty: int, ranking: "list[RankEntry]") -> FinishResult: ...
    async def equipped_avatar(self, user_id: str) -> str | None: ...


@dataclass(frozen=True)
class JudgeResult:
    id: str
    verdict: str = ""
    tests_passed: int = 0
    tests_total: int = 0
    compile_output: str | None = None
    tests: list[dict[str, Any]] | None = None
    error: str | None = None  # set when the judge could not judge; the rest is then meaningless


class Judge(Protocol):
    on_result: Callable[[JudgeResult], None]

    async def enqueue(self, job: dict[str, Any]) -> None: ...


class Socket(Protocol):
    is_open: bool

    def send(self, data: str) -> None: ...
    def close(self, code: int, reason: str) -> None: ...
