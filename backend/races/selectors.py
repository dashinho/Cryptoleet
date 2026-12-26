"""Read-only queries behind the match history and the match page."""
from collections import defaultdict
from datetime import datetime
from uuid import UUID

from django.db.models import F, Q

from accounts.models import User
from core.times import iso, to_ms
from progression.avatars import valid_avatar
from races.models import Match, MatchPlayer


def history(username: str, limit: int, before: tuple[datetime, UUID] | None) -> dict | None:
    """Finished matches, newest first. `before` is the cursor from the previous page."""
    user_id = User.objects.filter(username=username).values_list("id", flat=True).first()
    if user_id is None:
        return None
    rows = MatchPlayer.objects.select_related("match__problem").filter(user_id=user_id, match__state="finished", match__problem__isnull=False)
    if before:
        starts_at, match_id = before
        rows = rows.filter(Q(match__starts_at__lt=starts_at) | Q(match__starts_at=starts_at, match_id__lt=match_id))
    rows = list(rows.order_by("-match__starts_at", "-match_id")[: limit + 1])
    page = rows[:limit]

    in_match = defaultdict(list)
    for player in MatchPlayer.objects.select_related("user").filter(match_id__in=[r.match_id for r in page]).order_by("user__username"):
        in_match[player.match_id].append(player)

    items = [
        {
            "matchId": str(r.match_id),
            "startedAt": iso(r.match.starts_at),
            "problem": {"id": str(r.match.problem_id), "title": r.match.problem.title},
            "players": len(in_match[r.match_id]),
            "rank": r.final_rank,
            "solved": r.solved,
            "solveTimeMs": r.solve_time_ms,
            "adjustedTimeMs": r.adjusted_time_ms,
            "forfeited": r.forfeited,
            "ratingBefore": r.rating_before,
            "ratingAfter": r.rating_after,
            "opponents": [{"username": p.user.username, "avatar": valid_avatar(p.user.avatar)} for p in in_match[r.match_id] if p.user_id != user_id],
        }
        for r in page
    ]
    more = len(rows) > limit
    return {"items": items, "nextCursor": f"{to_ms(page[-1].match.starts_at)}:{page[-1].match_id}" if more else None}


def match_detail(match_id: UUID, requester_id: UUID | None) -> dict | None:
    """A finished match. Only a player who raced it gets the statement."""
    match = Match.objects.select_related("problem").filter(id=match_id, state="finished", problem__isnull=False).first()
    if not match:
        return None
    players = list(match.players.select_related("user").order_by(F("final_rank").asc(nulls_last=True), "user__username"))
    problem = {"id": str(match.problem_id), "title": match.problem.title, "estimatedDifficulty": match.problem.estimated_difficulty}
    if any(p.user_id == requester_id for p in players):
        problem["statementMd"] = match.problem.statement_md
    return {
        "id": str(match.id),
        "startedAt": iso(match.starts_at),
        "endedAt": iso(match.state_changed_at),
        "durationS": match.duration_s,
        "problem": problem,
        "players": [
            {
                "username": p.user.username,
                "avatar": valid_avatar(p.user.avatar),
                "rank": p.final_rank,
                "solved": p.solved,
                "solveTimeMs": p.solve_time_ms,
                "adjustedTimeMs": p.adjusted_time_ms,
                "rejectedCount": p.rejected_count,
                "testsPassed": p.best_tests_passed,
                "forfeited": p.forfeited,
                "ratingBefore": p.rating_before,
                "ratingAfter": p.rating_after,
            }
            for p in players
        ],
    }
