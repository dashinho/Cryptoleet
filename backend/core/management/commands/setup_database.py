from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.migrations.recorder import MigrationRecorder

from core import drizzle
from core.schema import APPS, differences
from progression.achievements import ACHIEVEMENTS
from progression.models import Achievement


class Command(BaseCommand):
    help = """Creates or updates the tables and the reference data; safe to run at every start.

    A database made by the TypeScript services keeps its tables and data: after checking that they
    are as expected, only Django's own history table (django_migrations) is added."""

    def handle(self, **options):
        with transaction.atomic(), connection.cursor() as cursor:
            # One run at a time, and all or nothing.
            cursor.execute("select pg_advisory_xact_lock(hashtext('cryptoleet setup_database'))")
            if ("accounts", "0001_initial") in MigrationRecorder(connection).applied_migrations():
                pass
            elif "users" in connection.introspection.table_names(cursor):
                self.adopt()
            else:
                self.stdout.write("new database: creating the tables")
                for app in APPS:
                    call_command("migrate", app, "0001", verbosity=0)
                drizzle.record()
            call_command("migrate", verbosity=0)
            Achievement.objects.bulk_create(
                [Achievement(**info._asdict()) for info in ACHIEVEMENTS],
                update_conflicts=True,
                unique_fields=["code"],
                update_fields=["name", "description"],
            )
        self.stdout.write("database ready")

    def adopt(self) -> None:
        wanted = [when for when, _ in drizzle.MIGRATIONS]
        if drizzle.applied() != wanted:
            raise CommandError("this database is not at the last TypeScript migration: run `docker compose run --rm migrate` in a checkout of git commit b5e5ee4 first")
        if found := differences():
            raise CommandError("the tables are not as expected, nothing was changed:\n  " + "\n  ".join(found))
        self.stdout.write("existing database: tables verified and kept as they are")
        for app in APPS:
            call_command("migrate", app, "0001", fake=True, verbosity=0)
