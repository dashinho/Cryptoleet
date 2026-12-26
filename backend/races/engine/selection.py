"""Problem selection: the "matchmaking" between a room and the problem bank. Pure functions."""
from collections.abc import Callable
from typing import NamedTuple

from races.engine.ports import Candidate


def effective_rating(p: Candidate, min_games: int) -> int:
    """The rating learned from races once there are enough of them, else the generator's estimate."""
    return p.learned_rating if p.learned_rating is not None and p.games_played >= min_games else p.estimated_difficulty


class Choice(NamedTuple):
    id: str
    rating: int
    last_seen_at: int | None  # last time any of the room's players raced on it (epoch ms)


def choose_problem(choices: list[Choice], target: float, random: Callable[[], float], spread: int = 3) -> str | None:
    """A problem none of the players has seen, close to their average rating: one of the `spread`
    closest, at random, so the same group doesn't always get the same one. If they have seen
    everything, the one they saw least recently."""
    unseen = sorted((c for c in choices if c.last_seen_at is None), key=lambda c: (abs(c.rating - target), c.id))[:spread]
    if unseen:
        return unseen[min(len(unseen) - 1, int(random() * len(unseen)))].id
    seen = sorted(choices, key=lambda c: (c.last_seen_at, abs(c.rating - target)))
    return seen[0].id if seen else None


def difficulty_band(rating: int) -> str:
    return "easy" if rating < 1400 else "medium" if rating < 2000 else "hard"


def average_rating(ratings: list[int], fallback: int) -> float:
    return sum(ratings) / len(ratings) if ratings else fallback
