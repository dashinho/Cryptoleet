"""Race ranking. Pure: it works on the submissions so far, so the same function gives provisional
ranks during the race and the final ranking when it ends."""
import math
from dataclasses import dataclass, field

REJECTED = {"WA", "TLE", "MLE", "RE"}  # CE, pending and dropped cost nothing


@dataclass
class Submission:
    id: str
    received_at: int  # when the server received it (epoch ms): the time that ranking uses
    verdict: str = "pending"
    tests_passed: int | None = None
    tests_total: int | None = None


@dataclass
class RankInput:
    user_id: str
    forfeited: bool = False
    subs: list[Submission] = field(default_factory=list)


@dataclass
class RankEntry:
    user_id: str
    forfeited: bool  # only players who hadn't solved can forfeit; a solve always stands
    tests_passed: int  # most hidden tests passed by one Submit
    tests_passed_at: int | None  # when that best count was first reached
    solved: bool = False
    accepted_submission_id: str | None = None
    solve_time_ms: int | None = None
    adjusted_time_ms: int | None = None
    rejected_count: int = 0  # rejected Submits received before the accepted one
    rank: int = 0


def _summarize(player: RankInput, starts_at: int, penalty_ms: int) -> RankEntry:
    by_time = sorted(player.subs, key=lambda s: s.received_at)
    best, best_at = 0, None
    for s in by_time:
        if s.tests_passed is not None and s.verdict not in ("pending", "dropped") and (best_at is None or s.tests_passed > best):
            best, best_at = s.tests_passed, s.received_at

    accepted = next((s for s in by_time if s.verdict == "AC"), None)
    if not accepted:
        return RankEntry(player.user_id, player.forfeited, best, best_at)
    rejected = sum(s.received_at < accepted.received_at and s.verdict in REJECTED for s in by_time)
    solve_time = accepted.received_at - starts_at
    return RankEntry(player.user_id, False, best, best_at, True, accepted.id, solve_time, solve_time + penalty_ms * rejected, rejected)


def _order(e: RankEntry) -> tuple:
    if e.solved:
        return (0, e.adjusted_time_ms, e.solve_time_ms, e.user_id)
    return (2 if e.forfeited else 1, -e.tests_passed, math.inf if e.tests_passed_at is None else e.tests_passed_at, e.user_id)


def rank_players(players: list[RankInput], starts_at: int, penalty_ms: int) -> list[RankEntry]:
    """Solvers first, by adjusted time (solve time + penalty per rejected Submit). Then players
    still in the race, by most tests passed, then who got there first. Forfeits come last."""
    entries = sorted((_summarize(p, starts_at, penalty_ms) for p in players), key=_order)
    for rank, entry in enumerate(entries, start=1):
        entry.rank = rank
    return entries
