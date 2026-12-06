"""Celery discovers tasks in this module; the logic lives in the application layer."""

from celery import shared_task

from apps.tokens.application.housekeeping import purge_expired_refresh_tokens


@shared_task(name="tokens.purge_expired_refresh_tokens", ignore_result=True)
def purge_expired_refresh_tokens_task() -> None:
    purge_expired_refresh_tokens()
