"""The `jobs` process: periodic work that no request should wait for. The site runs without it."""
import os

from celery import Celery
from celery.signals import setup_logging, worker_ready

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

HOUR = 60 * 60

app = Celery("cryptoleet")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.update(
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        # `expires`: after an outage, run once and not once per missed hour.
        "delete-expired-sessions": {"task": "accounts.tasks.delete_expired_sessions", "schedule": HOUR, "options": {"expires": HOUR}},
    },
)
app.autodiscover_tasks()


@worker_ready.connect
def run_once_at_start(**kwargs):
    app.send_task("accounts.tasks.delete_expired_sessions", expires=HOUR)


@setup_logging.connect
def keep_django_logging(**kwargs):
    """Having a receiver stops Celery from replacing our JSON logs with its own format."""
