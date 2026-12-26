"""Races. Written only by the `game` process."""
import uuid

from django.db import models
from django.db.models.functions import Now

from accounts.models import User
from core.fields import EnumField
from problems.models import Problem


class Match(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    code = models.TextField(unique=True)
    state = EnumField(enum="match_state", db_default="lobby")
    state_changed_at = models.DateTimeField(db_default=Now())
    created_by = models.ForeignKey(User, models.DO_NOTHING, db_column="created_by", db_index=False, related_name="+")
    problem = models.ForeignKey(Problem, models.DO_NOTHING, null=True, db_index=False)
    duration_s = models.IntegerField()
    starts_at = models.DateTimeField(null=True)
    ends_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "matches"
        indexes = [models.Index(fields=["problem"], name="matches_problem_idx"), models.Index(fields=["state"], name="matches_state_idx")]


class MatchPlayer(models.Model):
    pk = models.CompositePrimaryKey("match_id", "user_id")
    match = models.ForeignKey(Match, models.DO_NOTHING, db_index=False, related_name="players")
    user = models.ForeignKey(User, models.DO_NOTHING, db_index=False)
    forfeited = models.BooleanField(db_default=False)
    final_rank = models.IntegerField(null=True)
    solved = models.BooleanField(db_default=False)
    solve_time_ms = models.IntegerField(null=True)
    rejected_count = models.IntegerField(db_default=0)
    adjusted_time_ms = models.IntegerField(null=True)
    best_tests_passed = models.IntegerField(db_default=0)
    rating_before = models.IntegerField(null=True)
    rating_after = models.IntegerField(null=True)

    class Meta:
        db_table = "match_players"
        indexes = [models.Index(fields=["user"], name="match_players_user_idx")]


class Submission(models.Model):
    """In the database (match_id, user_id) is one foreign key to match_players, so only a player
    in the race can submit. Django can't express that, so here they are two separate links."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    match = models.ForeignKey(Match, models.DO_NOTHING, db_index=False, db_constraint=False)
    user = models.ForeignKey(User, models.DO_NOTHING, db_index=False, db_constraint=False)
    lang = models.TextField()
    code = models.TextField()  # at most 65,536 bytes (CHECK in the database)
    received_at = models.DateTimeField()
    verdict = EnumField(enum="verdict", db_default="pending")
    tests_passed = models.IntegerField(null=True)
    tests_total = models.IntegerField(null=True)
    judged_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "submissions"
        indexes = [models.Index(fields=["match", "received_at"], name="submissions_match_received_idx")]
