"""The `api` process."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()

from core.metrics import start_process_metrics  # noqa: E402  (after Django is set up)

start_process_metrics("cryptoleet_api")
