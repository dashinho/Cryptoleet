"""The avatar catalogue and its unlock rules, the only place they are defined.

Avatars are not uploaded: each one is an SVG in the frontend (public/img/avatars/<code>.svg). A
player unlocks an avatar by meeting all of its requirements. Two uses: the end of every race saves
new unlocks (races/results.py), and the catalogue page shows the progress (selectors.py).

Balance notes:
  - Players start at 1200 Elo. One solved 1500-rated problem already gives topic level 6.87, so
    every skill avatar also asks for several solves in the topic.
  - Solving everything puts a topic 400 above its problems' difficulty. With the 5 starter
    problems, strings can reach level 5 at most and implementation 3.75.
  - Neural Core and The Legend need more topics than the starter bank has: long-term goals that
    need generated problems.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypedDict

from progression.achievements import achievement_name
from progression.skills import TopicSkill


@dataclass(frozen=True)
class PlayerStats:
    """What requirements are checked against: the same numbers as the public profile."""

    rating: int
    games_played: int
    wins: int
    solves: int
    achievement_codes: list[str]
    skills: list[TopicSkill]


class Progress(TypedDict):
    """One requirement as the catalogue shows it. It is met when current >= target."""

    label: str
    current: int
    target: int


Requirement = Callable[[PlayerStats], Progress]

TOPIC_NAMES = {
    "dp": "Dynamic Programming",
    "backtracking": "Backtracking",
    "graphs": "Graph Theory",
    "trees": "Trees",
    "greedy": "Greedy Algorithms",
    "binary_search": "Binary Search",
    "sorting": "Sorting & Sweep Line",
    "data_structures": "Data Structures",
    "strings": "String Algorithms",
    "math": "Math & Number Theory",
    "implementation": "Implementation",
}


def _progress(label: str, target: int, current: Callable[[PlayerStats], int]) -> Requirement:
    return lambda stats: {"label": label, "current": current(stats), "target": target}


def _skill(stats: PlayerStats, topic: str) -> TopicSkill:
    return next(s for s in stats.skills if s["key"] == topic)


def _whole_level(skill: TopicSkill) -> int:
    return math.floor(skill["level"] or 0)


def races(minimum: int) -> Requirement:
    return _progress("Races finished", minimum, lambda s: s.games_played)


def solves(minimum: int) -> Requirement:
    return _progress("Problems solved", minimum, lambda s: s.solves)


def wins(minimum: int) -> Requirement:
    return _progress("Wins", minimum, lambda s: s.wins)


def rating(minimum: int) -> Requirement:
    return _progress("Elo rating", minimum, lambda s: s.rating)


def achievement(code: str) -> Requirement:
    return _progress(f"Achievement: {achievement_name(code)}", 1, lambda s: int(code in s.achievement_codes))


def topic_level(topic: str, level: int) -> Requirement:
    return _progress(f"{TOPIC_NAMES[topic]} level", level, lambda s: _whole_level(_skill(s, topic)))


def topic_solves(topic: str, minimum: int) -> Requirement:
    return _progress(f"{TOPIC_NAMES[topic]} problems solved", minimum, lambda s: _skill(s, topic)["solves"])


def topics_at_level(count: int, level: int, min_solves: int) -> Requirement:
    return _progress(
        f"Topics at level {level}+ ({min_solves}+ solves each)",
        count,
        lambda s: sum(_whole_level(k) >= level and k["solves"] >= min_solves for k in s.skills),
    )


@dataclass(frozen=True)
class Avatar:
    code: str
    name: str
    description: str
    requirements: list[Requirement]


# From the first avatar a new player can earn to the hardest one.
AVATARS = [
    # Beginner: earned by playing.
    Avatar("hello_world", "Hello World", "Every coder starts with a blinking cursor.", [races(1)]),
    Avatar("bug_hunter", "Bug Hunter", "Finds the off-by-one before the judge does.", [races(3), solves(3)]),
    Avatar("speedrunner", "Speedrunner", "Reads, codes and submits before the others finish reading.", [achievement("quick_solve"), races(5)]),
    # Intermediate: one or two strong topics, or real wins.
    Avatar("memo_bot", "Memo Bot", "A robot that never computes the same subproblem twice.", [topic_level("dp", 5), topic_solves("dp", 3), races(10)]),
    Avatar("pattern_hacker", "Pattern Hacker", "Sees the structure hidden in strings and arrays.", [topic_level("strings", 4), topic_solves("strings", 3), topic_level("data_structures", 5), topic_solves("data_structures", 3)]),
    Avatar("cyber_warrior", "Cyber Warrior", "Battle-tested in head-to-head races.", [wins(10), rating(1350)]),
    # Advanced: a wide skill graph built over many races.
    Avatar("algorithm_hunter", "Algorithm Hunter", "Tracks down the right algorithm for any problem.", [topics_at_level(count=3, level=5, min_solves=5), solves(20)]),
    Avatar("architect", "The Architect", "Designs clean solutions across the whole skill graph.", [topics_at_level(count=5, level=4, min_solves=5), solves(30), races(30)]),
    Avatar("neural_core", "Neural Core", "Thinks in algorithms, like a trained network.", [topics_at_level(count=6, level=6, min_solves=8), rating(1500), achievement("five_wins")]),
    Avatar("legend", "The Legend", "Top of the leaderboard, master of every topic.", [topics_at_level(count=7, level=7, min_solves=10), rating(1700), wins(50)]),
]
BY_CODE = {avatar.code: avatar for avatar in AVATARS}


def avatars_earned(stats: PlayerStats) -> list[str]:
    """Codes of the avatars whose requirements the player meets right now."""

    def met(requirement: Requirement) -> bool:
        progress = requirement(stats)
        return progress["current"] >= progress["target"]

    return [avatar.code for avatar in AVATARS if all(met(r) for r in avatar.requirements)]


def avatar_name(code: str) -> str:
    return BY_CODE[code].name if code in BY_CODE else code


def valid_avatar(code: str | None) -> str | None:
    """The stored code, or None if it is empty or no longer in the catalogue."""
    return code if code in BY_CODE else None
