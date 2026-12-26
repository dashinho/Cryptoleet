from pathlib import Path

import core.fields
import django.contrib.postgres.fields
import django.db.models.deletion
import django.db.models.functions.datetime
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        # New databases get the original SQL, so they are identical to existing ones. On an existing
        # database setup_database records this migration without running it. There is no reverse:
        # undoing it would drop the tables.
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunSQL(Path(__file__).with_name("0001_schema.sql").read_text())],
            state_operations=[
                migrations.CreateModel(
                    name='GenerationBatch',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('model', models.TextField()),
                        ('prompt_version', models.TextField()),
                        ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                    ],
                    options={
                        'db_table': 'generation_batches',
                    },
                ),
                migrations.CreateModel(
                    name='Problem',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('generation_seed', models.BigIntegerField()),
                        ('status', core.fields.EnumField(db_default='validating', enum='problem_status', max_length=32)),
                        ('failed_gate', models.SmallIntegerField(null=True)),
                        ('failure_note', models.TextField(null=True)),
                        ('title', models.TextField()),
                        ('statement_md', models.TextField()),
                        ('tags', django.contrib.postgres.fields.ArrayField(base_field=models.TextField(), default=list, size=None)),
                        ('time_limit_ms', models.IntegerField()),
                        ('memory_limit_mb', models.IntegerField()),
                        ('estimated_difficulty', models.IntegerField()),
                        ('difficulty_note', models.TextField(null=True)),
                        ('reviewed_by', models.TextField(null=True)),
                        ('reviewed_at', models.DateTimeField(null=True)),
                        ('review_note', models.TextField(null=True)),
                        ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('batch', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='problems.generationbatch')),
                    ],
                    options={
                        'db_table': 'problems',
                    },
                ),
                migrations.CreateModel(
                    name='ProblemRating',
                    fields=[
                        ('problem', models.OneToOneField(on_delete=django.db.models.deletion.DO_NOTHING, primary_key=True, related_name='learned', serialize=False, to='problems.problem')),
                        ('rating', models.IntegerField()),
                        ('games_played', models.IntegerField(db_default=0)),
                        ('updated_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                    ],
                    options={
                        'db_table': 'problem_ratings',
                    },
                ),
                migrations.CreateModel(
                    name='ProblemProgram',
                    fields=[
                        ('pk', models.CompositePrimaryKey('problem_id', 'kind', blank=True, editable=False, primary_key=True, serialize=False)),
                        ('kind', core.fields.EnumField(enum='program_kind', max_length=32)),
                        ('lang', models.TextField()),
                        ('source', models.TextField()),
                        ('problem', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='problems.problem')),
                    ],
                    options={
                        'db_table': 'problem_programs',
                    },
                ),
                migrations.CreateModel(
                    name='TestCase',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('kind', core.fields.EnumField(enum='test_kind', max_length=32)),
                        ('ordinal', models.IntegerField()),
                        ('input_path', models.TextField()),
                        ('output_path', models.TextField()),
                        ('input_sha256', models.TextField()),
                        ('output_sha256', models.TextField()),
                        ('gen_seed', models.BigIntegerField(null=True)),
                        ('gen_size', models.IntegerField(null=True)),
                        ('problem', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='problems.problem')),
                    ],
                    options={
                        'db_table': 'test_cases',
                    },
                ),
                migrations.AddIndex(
                    model_name='problem',
                    index=models.Index(fields=['status'], name='problems_status_idx'),
                ),
                migrations.AddConstraint(
                    model_name='testcase',
                    constraint=models.UniqueConstraint(fields=('problem', 'kind', 'ordinal'), name='test_cases_problem_kind_ordinal'),
                ),
            ],
        ),
    ]
