import logging

from celery import shared_task

from accounts import sessions

log = logging.getLogger("jobs")


@shared_task
def delete_expired_sessions() -> None:
    log.info("deleted expired sessions", extra={"fields": {"deleted": sessions.delete_expired()}})
