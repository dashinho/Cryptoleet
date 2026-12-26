from pathlib import Path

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
                    name='User',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('email', models.TextField(unique=True)),
                        ('username', models.TextField(unique=True)),
                        ('password_hash', models.TextField()),
                        ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('updated_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('avatar', models.TextField(null=True)),
                    ],
                    options={
                        'db_table': 'users',
                    },
                ),
                migrations.CreateModel(
                    name='Session',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ('token_hash', models.TextField(unique=True)),
                        ('created_at', models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ('expires_at', models.DateTimeField()),
                        ('user', models.ForeignKey(db_index=False, on_delete=django.db.models.deletion.CASCADE, to='accounts.user')),
                    ],
                    options={
                        'db_table': 'sessions',
                        'indexes': [models.Index(fields=['user'], name='sessions_user_id_idx'), models.Index(fields=['expires_at'], name='sessions_expires_at_idx')],
                    },
                ),
            ],
        ),
    ]
