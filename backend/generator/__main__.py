import os
import sys

import django
from django.core.exceptions import ImproperlyConfigured

if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "generator.settings"
    try:
        django.setup()
    except ImproperlyConfigured as err:
        print(f"{err} (see .env.example)", file=sys.stderr)
        sys.exit(2)

    from generator.cli import main  # after setup: it imports models

    sys.exit(main())
