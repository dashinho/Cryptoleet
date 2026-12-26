import uuid

from django.db import models
from django.db.models.functions import Now


class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    email = models.TextField(unique=True)  # lowercase (CHECK in the database)
    username = models.TextField(unique=True)  # ^[a-z0-9_]{3,20}$ (CHECK in the database)
    password_hash = models.TextField()
    created_at = models.DateTimeField(db_default=Now())
    updated_at = models.DateTimeField(db_default=Now())
    # Code of the equipped avatar (progression/avatars.py); null shows the player's initials.
    avatar = models.TextField(null=True)

    class Meta:
        db_table = "users"


class Session(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    user = models.ForeignKey(User, models.CASCADE, db_index=False)
    # Lowercase hex SHA-256 of the cookie value; the cookie itself is never stored.
    token_hash = models.TextField(unique=True)
    created_at = models.DateTimeField(db_default=Now())
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "sessions"
        indexes = [
            models.Index(fields=["user"], name="sessions_user_id_idx"),
            models.Index(fields=["expires_at"], name="sessions_expires_at_idx"),
        ]
