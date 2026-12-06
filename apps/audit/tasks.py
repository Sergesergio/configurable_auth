"""Celery discovers tasks in this module; the logic lives in the application layer."""

from celery import shared_task

from apps.audit.application.retention import purge_old_events


@shared_task(name="audit.purge_old_events", ignore_result=True)
def purge_old_events_task() -> None:
    purge_old_events()
