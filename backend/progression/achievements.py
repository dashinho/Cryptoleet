"""Achievements: the reference data, and who earns which one when a race ends."""
from typing import NamedTuple

QUICK_SOLVE_MS = 60_000


class AchievementInfo(NamedTuple):
    code: str
    name: str
    description: str


ACHIEVEMENTS = [
    AchievementInfo("first_solve", "First blood", "Solve a problem in a race."),
    AchievementInfo("first_win", "Winner", "Finish first in a race by solving the problem."),
    AchievementInfo("quick_solve", "Quick draw", "Solve a problem within 60 seconds of the start."),
    AchievementInfo("ten_solves", "Regular", "Solve problems in 10 races."),
    AchievementInfo("five_wins", "Champion", "Win 5 races."),
]


def achievement_name(code: str) -> str:
    return next((a.name for a in ACHIEVEMENTS if a.code == code), code)


def qualifying_achievements(rank: int, solved: bool, solve_time_ms: int | None, total_solves: int, total_wins: int) -> list[str]:
    """Everything this result qualifies for, already earned or not. Totals include this race."""
    earned = {
        "first_solve": solved,
        "first_win": solved and rank == 1,  # finishing first without a solve is not a win
        "quick_solve": solved and solve_time_ms is not None and solve_time_ms <= QUICK_SOLVE_MS,
        "ten_solves": total_solves >= 10,
        "five_wins": total_wins >= 5,
    }
    return [code for code, met in earned.items() if met]
