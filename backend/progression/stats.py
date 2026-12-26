"""Player totals, counted in one place so the profile and the end of a race always agree."""
from collections.abc import Iterable
from typing import NamedTuple
from uuid import UUID

from django.db.models import Count, Q

from progression.models import PlayerRating, UserAchievement
from progression.avatars import PlayerStats
from progression.skills import Attempt, TopicSkill, compute_topic_skills
from races.models import MatchPlayer

# Only the most recent races count for the skill graph, so long histories stay cheap.
SKILL_HISTORY_LIMIT = 1000


class RaceTotals(NamedTuple):
    races: int = 0
    solves: int = 0
    wins: int = 0


def race_totals(user_ids: Iterable[UUID]) -> dict[UUID, RaceTotals]:
    """Totals over finished races. Players without one are missing from the result."""
    rows = (
        MatchPlayer.objects.filter(user_id__in=user_ids, match__state="finished")
        .values("user_id")
        .annotate(races=Count("match_id"), solves=Count("match_id", filter=Q(solved=True)), wins=Count("match_id", filter=Q(solved=True, final_rank=1)))
        .order_by()
    )
    return {r["user_id"]: RaceTotals(r["races"], r["solves"], r["wins"]) for r in rows}


def topic_skills(user_id: UUID) -> list[TopicSkill]:
    rows = (
        MatchPlayer.objects.filter(user_id=user_id, match__state="finished", match__problem__isnull=False)
        .order_by("-match__starts_at", "-match_id")
        .values_list("match__problem__tags", "match__problem__estimated_difficulty", "solved")[:SKILL_HISTORY_LIMIT]
    )
    return compute_topic_skills(Attempt(*row) for row in rows)


def player_stats(user_id: UUID, start_rating: int) -> PlayerStats:
    rating = PlayerRating.objects.filter(user_id=user_id).values_list("rating", flat=True).first()
    totals = race_totals([user_id]).get(user_id, RaceTotals())
    return PlayerStats(
        rating=start_rating if rating is None else rating,
        games_played=totals.races,
        wins=totals.wins,
        solves=totals.solves,
        achievement_codes=list(UserAchievement.objects.filter(user_id=user_id).values_list("achievement_id", flat=True)),
        skills=topic_skills(user_id),
    )
