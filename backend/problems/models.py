"""The problem bank. The generator (generator/) writes these tables; the web services only read
them, except problem_ratings, which the game server writes when a race ends."""
import uuid

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models.functions import Now

from core.fields import EnumField


class GenerationBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    model = models.TextField()
    prompt_version = models.TextField()
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "generation_batches"


class Problem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    batch = models.ForeignKey(GenerationBatch, models.DO_NOTHING, db_index=False)
    generation_seed = models.BigIntegerField()
    status = EnumField(enum="problem_status", db_default="validating")
    failed_gate = models.SmallIntegerField(null=True)
    failure_note = models.TextField(null=True)
    title = models.TextField()
    statement_md = models.TextField()
    tags = ArrayField(models.TextField(), default=list)
    time_limit_ms = models.IntegerField()
    memory_limit_mb = models.IntegerField()
    estimated_difficulty = models.IntegerField()
    difficulty_note = models.TextField(null=True)
    reviewed_by = models.TextField(null=True)
    reviewed_at = models.DateTimeField(null=True)
    review_note = models.TextField(null=True)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "problems"
        indexes = [models.Index(fields=["status"], name="problems_status_idx")]


class ProblemProgram(models.Model):
    pk = models.CompositePrimaryKey("problem_id", "kind")
    problem = models.ForeignKey(Problem, models.DO_NOTHING, db_index=False)
    kind = EnumField(enum="program_kind")
    lang = models.TextField()
    source = models.TextField()

    class Meta:
        db_table = "problem_programs"


class TestCase(models.Model):
    __test__ = False  # not a pytest class
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    problem = models.ForeignKey(Problem, models.DO_NOTHING, db_index=False)
    kind = EnumField(enum="test_kind")
    ordinal = models.IntegerField()
    input_path = models.TextField()  # relative to the bank folder
    output_path = models.TextField()
    input_sha256 = models.TextField()
    output_sha256 = models.TextField()
    gen_seed = models.BigIntegerField(null=True)
    gen_size = models.IntegerField(null=True)

    class Meta:
        db_table = "test_cases"
        constraints = [models.UniqueConstraint(fields=["problem", "kind", "ordinal"], name="test_cases_problem_kind_ordinal")]


class ProblemRating(models.Model):
    """Difficulty learned from races. `rating` is on the players' Elo scale."""

    problem = models.OneToOneField(Problem, models.DO_NOTHING, primary_key=True, related_name="learned")
    rating = models.IntegerField()
    games_played = models.IntegerField(db_default=0)
    updated_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "problem_ratings"
