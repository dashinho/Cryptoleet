from pathlib import Path

import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('accounts', '0001_initial'),
        ('races', '0001_initial'),
    ]

    operations = [
        # New databases get the original SQL, so they are identical to existing ones. On an existing
        # database setup_database records this migration without running it. There is no reverse:
        # undoing it would drop the tables.
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunSQL(Path(__file__).with_name("0001_schema.sql").read_text())],
            state_operations=[
                migrations.CreateModel(
                    name='Achievement',
                    fields=[
                        ('code', models.TextField(primary_key=True, serialize=False)),
                        ('name', models.TextField()),
                        ('description', models.TextField()),
                    ],
                    options={
                        'db_table': 'achievements',
                    },
                ),
                migrations.CreateModel(
                    name='PlayerRating',
                    fields=[
                        ('user', models.OneToOneField(on_delete=django.db.models.deletion.DO_NOTHING, primary_key=True, serialize=False, to='accounts.user')),
                        ('rating', models.IntegerField()),
                        ('games_played', models.IntegerField(db_default=0)),
                        ('updated_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                    ],
                    options={
                        'db_table': 'player_ratings',
                    },
                ),
                migrations.CreateModel(
                    name='UserAchievement',
                    fields=[
                        ('pk', models.CompositePrimaryKey('user_id', 'achievement_id', blank=True, editable=False, primary_key=True, serialize=False)),
                        ('earned_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('achievement', models.ForeignKey(db_column='achievement_code', db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='progression.achievement')),
                        ('match', models.ForeignKey(db_index=False, null=True, on_delete=django.db.models.deletion.DO_NOTHING, to='races.match')),
                        ('user', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.DO_NOTHING, to='accounts.user')),
                    ],
                    options={
                        'db_table': 'user_achievements',
                    },
                ),
                migrations.CreateModel(
                    name='UserAvatar',
                    fields=[
                        ('pk', models.CompositePrimaryKey('user_id', 'avatar_code', blank=True, editable=False, primary_key=True, serialize=False)),
                        ('avatar_code', models.TextField()),
                        ('unlocked_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('user', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.CASCADE, to='accounts.user')),
                    ],
                    options={
                        'db_table': 'user_avatars',
                    },
                ),
            ],
        ),
    ]
