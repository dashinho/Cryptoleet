"""Keeps the migration history of the former TypeScript services in step.

Going back to the TypeScript backend must stay possible: on a database that Django created, its
migrate step has to see that the tables already exist.
"""
from django.db import connection

# When and SHA-256 of each file in packages/db/drizzle (git commit b5e5ee4), as Drizzle records them. The TypeScript
# schema is frozen: Django owns new changes.
MIGRATIONS = [
    (1796394594019, "5bc58d0fe3ae36771a7d1c37d1d2c4a740b54402002f88191bab4ce904b3b3c2"),
    (1796827910739, "5ee2559bb6d8bcb372f3cf04f3bd7ad4e426cf7f2c7c4d4aa86173ff2dd58f3c"),
]


def applied() -> list[int]:
    with connection.cursor() as cursor:
        cursor.execute("select to_regclass('drizzle.__drizzle_migrations') is not null")
        if not cursor.fetchone()[0]:
            return []
        cursor.execute("select created_at from drizzle.__drizzle_migrations order by created_at")
        return [row[0] for row in cursor.fetchall()]


def record() -> None:
    """Writes the history Drizzle would have written, on a new database."""
    with connection.cursor() as cursor:
        cursor.execute("create schema if not exists drizzle")
        cursor.execute("create table if not exists drizzle.__drizzle_migrations (id serial primary key, hash text not null, created_at bigint)")
        cursor.executemany("insert into drizzle.__drizzle_migrations (created_at, hash) values (%s, %s)", MIGRATIONS)
