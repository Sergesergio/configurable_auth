"""Celery discovers tasks in this module; the logic lives in the application layer."""

from celery import shared_task

from apps.authentication.application.housekeeping import purge_expired_challenges
from apps.authentication.application.otp_request import deliver_requested_otp


@shared_task(name="authentication.deliver_requested_otp", ignore_result=True)
def deliver_requested_otp_task(application_id: str, kind: str, value: str, purpose: str) -> None:
    deliver_requested_otp(application_id=application_id, kind=kind, value=value, purpose=purpose)


@shared_task(name="authentication.purge_expired_otp_challenges", ignore_result=True)
def purge_expired_otp_challenges_task() -> None:
    purge_expired_challenges()
