"""Read-only queries behind the profile, the leaderboard and the avatar catalogue."""
from django.conf import settings

from accounts.models import User
from core.times import iso
from progression.avatars import AVATARS, valid_avatar
from progression.models import PlayerRating, UserAchievement, UserAvatar
from progression.stats import player_stats


def profile(username: str) -> dict | None:
    user = User.objects.filter(username=username).first()
    if not user:
        return None
    stats = player_stats(user.id, settings.START_RATING)
    earned = UserAchievement.objects.filter(user=user).order_by("earned_at", "achievement_id").values_list("achievement_id", "achievement__name", "achievement__description", "earned_at")
    return {
        "username": user.username,
        "avatar": valid_avatar(user.avatar),
        "joinedAt": iso(user.created_at),
        "rating": stats.rating,
        "gamesPlayed": stats.games_played,
        "wins": stats.wins,
        "solves": stats.solves,
        "achievements": [{"code": code, "name": name, "description": text, "earnedAt": iso(at)} for code, name, text, at in earned],
        "skills": stats.skills,
    }


def leaderboard(limit: int) -> list[dict]:
    rows = (
        PlayerRating.objects.filter(games_played__gte=1)
        .order_by("-rating", "-games_played", "user__username")
        .values_list("user__username", "user__avatar", "rating", "games_played")[:limit]
    )
    return [
        {"rank": rank, "username": name, "avatar": valid_avatar(avatar), "rating": rating, "gamesPlayed": games}
        for rank, (name, avatar, rating, games) in enumerate(rows, start=1)
    ]


def avatar_catalogue(user: User) -> list[dict]:
    """Every avatar with the player's progress on each requirement."""
    stats = player_stats(user.id, settings.START_RATING)
    unlocked = set(UserAvatar.objects.filter(user=user).values_list("avatar_code", flat=True))
    return [
        {
            "code": avatar.code,
            "name": avatar.name,
            "description": avatar.description,
            "requirements": [requirement(stats) for requirement in avatar.requirements],
            "unlocked": avatar.code in unlocked,
            "equipped": user.avatar == avatar.code,
        }
        for avatar in AVATARS
    ]
