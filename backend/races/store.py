"""The engine's access to PostgreSQL. Each call runs in a thread, so a slow query delays only the
room that made it, never the others."""
import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

from django.db import close_old_connections, connections, transaction
from django.db.models import Max
from django.db.models.functions import Now

from accounts.models import User
from core.text import well_formed
from core.times import to_ms
from problems.loader import load_race_problem
from problems.models import Problem
from progression.avatars import valid_avatar
from progression.elo import Rating
from progression.models import PlayerRating
from races import results
from races.engine.ports import Candidate, FinishResult, GameConfig, RaceProblem
from races.engine.ranking import RankEntry
from races.models import Match, MatchPlayer, Submission

THREADS = 10  # and so at most 10 database connections

_pool = ThreadPoolExecutor(THREADS, thread_name_prefix="db")


async def in_thread[T](fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    def work() -> T:
        close_old_connections()  # replaces a connection that broke since its last use
        return fn(*args, **kwargs)

    return await asyncio.get_running_loop().run_in_executor(_pool, work)


def close_pool() -> None:
    """Waits for running queries, then closes the connections."""
    for _ in range(THREADS):
        _pool.submit(connections.close_all)
    _pool.shutdown()


def abort_unfinished_matches() -> int:
    """At startup: the rooms of the previous run are gone, so their matches can't go on."""
    with transaction.atomic():
        ids = list(Match.objects.select_for_update().exclude(state__in=["finished", "aborted"]).values_list("id", flat=True))
        Match.objects.filter(id__in=ids).update(state="aborted", state_changed_at=Now())
        Submission.objects.filter(match_id__in=ids, verdict="pending").update(verdict="dropped")
    return len(ids)


def problem_candidates(user_ids: list[str]) -> list[Candidate]:
    # A problem counts as seen once its race started: match_players rows are written then.
    seen = dict(
        Match.objects.filter(players__user_id__in=user_ids, problem__isnull=False).values_list("problem_id").annotate(Max("starts_at")).order_by()
    )
    rows = Problem.objects.filter(status="approved").values_list("id", "estimated_difficulty", "learned__rating", "learned__games_played")
    return [Candidate(str(pk), estimate, learned, games or 0, to_ms(seen[pk]) if seen.get(pk) else None) for pk, estimate, learned, games in rows]


class DjangoStore:
    def __init__(self, config: GameConfig, bank: Path):
        self.config, self.bank = config, bank

    async def create_match(self, match_id: str, code: str, created_by: str, duration_s: int) -> None:
        await in_thread(Match.objects.create, id=match_id, code=code, created_by_id=created_by, duration_s=duration_s)

    async def set_match_state(self, match_id: str, state: str, **changes: Any) -> None:
        await in_thread(Match.objects.filter(id=match_id).update, state=state, state_changed_at=Now(), **changes)

    async def add_match_players(self, match_id: str, user_ids: list[str]) -> None:
        await in_thread(MatchPlayer.objects.bulk_create, [MatchPlayer(match_id=match_id, user_id=u) for u in user_ids])

    async def player_ratings(self, user_ids: list[str]) -> dict[str, Rating]:
        rows = await in_thread(lambda: list(PlayerRating.objects.filter(user_id__in=user_ids)))
        return {str(r.user_id): Rating(r.rating, r.games_played) for r in rows}

    async def problem_candidates(self, user_ids: list[str]) -> list[Candidate]:
        return await in_thread(problem_candidates, user_ids)

    async def load_problem(self, problem_id: str) -> RaceProblem:
        return await in_thread(load_race_problem, problem_id, self.bank, self.config.problem_min_games)

    async def insert_submission(self, submission_id: str, match_id: str, user_id: str, lang: str, code: str, received_at: datetime) -> None:
        await in_thread(Submission.objects.create, id=submission_id, match_id=match_id, user_id=user_id, lang=lang, code=well_formed(code), received_at=received_at)

    async def set_verdict(self, submission_id: str, verdict: str, passed: int | None, total: int | None) -> None:
        await in_thread(Submission.objects.filter(id=submission_id).update, verdict=verdict, tests_passed=passed, tests_total=total, judged_at=Now())

    async def drop_pending(self, match_id: str) -> None:
        await in_thread(Submission.objects.filter(match_id=match_id, verdict="pending").update, verdict="dropped")

    async def finish_match(self, match_id: str, problem_id: str, estimated_difficulty: int, ranking: list[RankEntry]) -> FinishResult:
        return await in_thread(results.finish_match, match_id, problem_id, estimated_difficulty, ranking, self.config.start_rating)

    async def equipped_avatar(self, user_id: str) -> str | None:
        return valid_avatar(await in_thread(User.objects.filter(id=user_id).values_list("avatar", flat=True).first))
