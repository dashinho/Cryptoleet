from django.core.management.base import BaseCommand, CommandError

from core.schema import differences


class Command(BaseCommand):
    help = "Checks that the tables are exactly as the first migrations describe them. Changes nothing."

    def handle(self, **options):
        if found := differences():
            raise CommandError("the database differs from the expected schema:\n  " + "\n  ".join(found))
        self.stdout.write("schema ok")
