"""Celery discovers tasks in this module; the logic lives in the application layer."""

from celery import shared_task

from apps.authentication.application.otp_request import deliver_requested_otp


@shared_task(name="authentication.deliver_requested_otp", ignore_result=True)
def deliver_requested_otp_task(application_id: str, kind: str, value: str, purpose: str) -> None:
    deliver_requested_otp(application_id=application_id, kind=kind, value=value, purpose=purpose)
