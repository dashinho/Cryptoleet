"""Saves the outcome of a race in one transaction: results, ratings, achievements and avatars."""
from collections import defaultdict
from uuid import UUID

from django.db import connection, transaction
from django.db.models.functions import Now

from problems.models import ProblemRating
from progression.achievements import qualifying_achievements
from progression.avatars import avatars_earned
from progression.elo import Rating, rate_race
from progression.models import PlayerRating, UserAchievement, UserAvatar
from progression.stats import RaceTotals, player_stats, race_totals
from races.engine.ports import FinishResult
from races.engine.ranking import RankEntry
from races.models import Match, MatchPlayer


def finish_match(match_id: str, problem_id: str, estimated_difficulty: int, ranking: list[RankEntry], start_rating: int) -> FinishResult:
    user_ids = sorted(e.user_id for e in ranking)
    with transaction.atomic():
        before, problem = _lock_ratings(user_ids, problem_id, estimated_difficulty, start_rating)
        after, problem = rate_race(ranking, before, problem)

        for e in ranking:
            old, new = before[e.user_id], after[e.user_id]
            PlayerRating.objects.filter(user_id=e.user_id).update(rating=new.rating, games_played=new.games_played, updated_at=Now())
            MatchPlayer.objects.filter(match_id=match_id, user_id=e.user_id).update(
                forfeited=e.forfeited,
                final_rank=e.rank,
                solved=e.solved,
                solve_time_ms=e.solve_time_ms,
                rejected_count=e.rejected_count,
                adjusted_time_ms=e.adjusted_time_ms,
                best_tests_passed=e.tests_passed,
                rating_before=old.rating,
                rating_after=new.rating,
            )
        ProblemRating.objects.filter(problem_id=problem_id).update(rating=problem.rating, games_played=problem.games_played, updated_at=Now())
        Match.objects.filter(id=match_id).update(state="finished", state_changed_at=Now())

        # From here on, this race counts: its rows and its state were updated just above.
        achievements = _save_achievements(match_id, ranking)
        # After the achievements, so one earned in this race counts towards an avatar.
        earned = [(user_id, code) for user_id in user_ids for code in avatars_earned(player_stats(UUID(user_id), start_rating))]
        avatars = _by_user(_insert_missing(UserAvatar, ["user_id", "avatar_code"], earned))
    return FinishResult({e.user_id: after[e.user_id].rating - before[e.user_id].rating for e in ranking}, achievements, avatars)


def _lock_ratings(user_ids: list[str], problem_id: str, estimated_difficulty: int, start_rating: int) -> tuple[dict[str, Rating], Rating]:
    """Locks the rows in a fixed order (players by id, then the problem), so two races that end
    together wait for each other instead of overwriting a rating or deadlocking."""
    PlayerRating.objects.bulk_create([PlayerRating(user_id=u, rating=start_rating) for u in user_ids], ignore_conflicts=True)
    rows = PlayerRating.objects.select_for_update().filter(user_id__in=user_ids).order_by("user_id")
    players = {str(r.user_id): Rating(r.rating, r.games_played) for r in rows}
    ProblemRating.objects.bulk_create([ProblemRating(problem_id=problem_id, rating=estimated_difficulty)], ignore_conflicts=True)
    problem = ProblemRating.objects.select_for_update().get(problem_id=problem_id)
    return players, Rating(problem.rating, problem.games_played)


def _save_achievements(match_id: str, ranking: list[RankEntry]) -> dict[str, list[str]]:
    totals = race_totals(e.user_id for e in ranking)
    rows = []
    for e in ranking:
        total = totals.get(UUID(e.user_id), RaceTotals())
        rows += [(e.user_id, code, match_id) for code in qualifying_achievements(e.rank, e.solved, e.solve_time_ms, total.solves, total.wins)]
    return _by_user(_insert_missing(UserAchievement, ["user_id", "achievement_code", "match_id"], rows))


def _insert_missing(model, columns: list[str], rows: list[tuple]) -> list[tuple[UUID, str]]:
    """Inserts the rows that don't exist yet and returns the first two columns of those only.
    Django's ignore_conflicts can't tell which ones were new."""
    if not rows:
        return []
    names = ", ".join(columns)
    values = ", ".join([f"({', '.join(['%s'] * len(columns))})"] * len(rows))
    with connection.cursor() as cursor:
        cursor.execute(
            f"insert into {model._meta.db_table} ({names}) values {values} on conflict do nothing returning {columns[0]}, {columns[1]}",
            [value for row in rows for value in row],
        )
        return cursor.fetchall()


def _by_user(rows: list[tuple[UUID, str]]) -> dict[str, list[str]]:
    grouped = defaultdict(list)
    for user_id, code in rows:
        grouped[str(user_id)].append(code)
    return dict(grouped)
