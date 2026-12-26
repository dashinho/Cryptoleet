"""Elo ratings for players and problems."""
from typing import TYPE_CHECKING, NamedTuple

from core.numbers import js_round

if TYPE_CHECKING:
    from races.engine.ranking import RankEntry

# New players and new problems move faster until their rating settles.
PROVISIONAL_GAMES = 10
PLAYER_K = {"provisional": 40, "settled": 20}
PROBLEM_K = {"provisional": 40, "settled": 16}


class Rating(NamedTuple):
    rating: int
    games_played: int


def _expected(rating: int, opponent: int) -> float:
    return 1 / (1 + 10 ** ((opponent - rating) / 400))


def _k(factors: dict[str, int], games_played: int) -> int:
    return factors["provisional" if games_played < PROVISIONAL_GAMES else "settled"]


def rate_race(ranking: "list[RankEntry]", players: dict[str, Rating], problem: Rating) -> tuple[dict[str, Rating], Rating]:
    """New ratings after a race.

    Players: every pair is one game, won by the better-ranked player. A player's change is
    averaged over their opponents, so a race of 8 moves ratings about as much as a 1v1.

    Problem: each player who didn't forfeit plays one game against it, and solving it wins. Leaving
    says nothing about how hard the problem is.
    """
    after = {}
    for me in ranking:
        mine = players[me.user_id]
        score = 0.0
        for other in ranking:
            if other.user_id != me.user_id:
                score += (me.rank < other.rank) - _expected(mine.rating, players[other.user_id].rating)
        opponents = len(ranking) - 1
        delta = js_round(_k(PLAYER_K, mine.games_played) * score / opponents) if opponents else 0
        after[me.user_id] = Rating(mine.rating + delta, mine.games_played + 1)

    counted = [e for e in ranking if not e.forfeited]
    score = 0.0
    for e in counted:
        score += (not e.solved) - _expected(problem.rating, players[e.user_id].rating)
    delta = js_round(_k(PROBLEM_K, problem.games_played) * score / len(counted)) if counted else 0
    return after, Rating(problem.rating + delta, problem.games_played + len(counted))
