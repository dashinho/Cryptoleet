from pathlib import Path

import core.fields
import django.db.models.deletion
import django.db.models.functions.datetime
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('accounts', '0001_initial'),
        ('problems', '0001_initial'),
    ]

    operations = [
        # New databases get the original SQL, so they are identical to existing ones. On an existing
        # database setup_database records this migration without running it. There is no reverse:
        # undoing it would drop the tables.
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunSQL(Path(__file__).with_name("0001_schema.sql").read_text())],
            state_operations=[
                migrations.CreateModel(
                    name='Match',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('code', models.TextField(unique=True)),
                        ('state', core.fields.EnumField(db_default='lobby', enum='match_state', max_length=32)),
                        ('state_changed_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('duration_s', models.IntegerField()),
                        ('starts_at', models.DateTimeField(null=True)),
                        ('ends_at', models.DateTimeField(null=True)),
                        ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('created_by', models.ForeignKey(db_column='created_by', db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, related_name='+', to='accounts.user')),
                        ('problem', models.ForeignKey(db_index=False, null=True, on_delete=django.db.models.deletion.DO_NOTHING, to='problems.problem')),
                    ],
                    options={
                        'db_table': 'matches',
                    },
                ),
                migrations.CreateModel(
                    name='MatchPlayer',
                    fields=[
                        ('pk', models.CompositePrimaryKey('match_id', 'user_id', blank=True, editable=False, primary_key=True, serialize=False)),
                        ('forfeited', models.BooleanField(db_default=False)),
                        ('final_rank', models.IntegerField(null=True)),
                        ('solved', models.BooleanField(db_default=False)),
                        ('solve_time_ms', models.IntegerField(null=True)),
                        ('rejected_count', models.IntegerField(db_default=0)),
                        ('adjusted_time_ms', models.IntegerField(null=True)),
                        ('best_tests_passed', models.IntegerField(db_default=0)),
                        ('rating_before', models.IntegerField(null=True)),
                        ('rating_after', models.IntegerField(null=True)),
                        ('match', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, related_name='players', to='races.match')),
                        ('user', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='accounts.user')),
                    ],
                    options={
                        'db_table': 'match_players',
                    },
                ),
                migrations.CreateModel(
                    name='Submission',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('lang', models.TextField()),
                        ('code', models.TextField()),
                        ('received_at', models.DateTimeField()),
                        ('verdict', core.fields.EnumField(db_default='pending', enum='verdict', max_length=32)),
                        ('tests_passed', models.IntegerField(null=True)),
                        ('tests_total', models.IntegerField(null=True)),
                        ('judged_at', models.DateTimeField(null=True)),
                        ('match', models.ForeignKey(db_constraint=False, db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='races.match')),
                        ('user', models.ForeignKey(db_constraint=False, db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='accounts.user')),
                    ],
                    options={
                        'db_table': 'submissions',
                    },
                ),
                migrations.AddIndex(
                    model_name='match',
                    index=models.Index(fields=['problem'], name='matches_problem_idx'),
                ),
                migrations.AddIndex(
                    model_name='match',
                    index=models.Index(fields=['state'], name='matches_state_idx'),
                ),
                migrations.AddIndex(
                    model_name='matchplayer',
                    index=models.Index(fields=['user'], name='match_players_user_idx'),
                ),
                migrations.AddIndex(
                    model_name='submission',
                    index=models.Index(fields=['match', 'received_at'], name='submissions_match_received_idx'),
                ),
            ],
        ),
    ]
