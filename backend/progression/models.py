from django.db import models
from django.db.models.functions import Now

from accounts.models import User
from races.models import Match


class PlayerRating(models.Model):
    user = models.OneToOneField(User, models.DO_NOTHING, primary_key=True)
    rating = models.IntegerField()
    games_played = models.IntegerField(db_default=0)
    updated_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "player_ratings"


class Achievement(models.Model):
    """Reference data, written only by the setup_database command (progression/achievements.py)."""

    code = models.TextField(primary_key=True)
    name = models.TextField()
    description = models.TextField()

    class Meta:
        db_table = "achievements"


class UserAchievement(models.Model):
    pk = models.CompositePrimaryKey("user_id", "achievement_id")
    user = models.ForeignKey(User, models.DO_NOTHING, db_index=False)
    achievement = models.ForeignKey(Achievement, models.DO_NOTHING, db_column="achievement_code", db_index=False)
    match = models.ForeignKey(Match, models.DO_NOTHING, null=True, db_index=False)
    earned_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "user_achievements"


class UserAvatar(models.Model):
    """Rows are never deleted: an avatar stays unlocked even if the stats behind it drop later."""

    pk = models.CompositePrimaryKey("user_id", "avatar_code")
    user = models.ForeignKey(User, models.CASCADE, db_index=False)
    avatar_code = models.TextField()
    unlocked_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "user_avatars"
