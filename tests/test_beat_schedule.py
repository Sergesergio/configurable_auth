import importlib

from django.conf import settings

from config.celery import app


def test_every_scheduled_task_is_registered():
    for module in ("apps.authentication.tasks", "apps.tokens.tasks", "apps.audit.tasks"):
        importlib.import_module(module)

    schedule = settings.CELERY_BEAT_SCHEDULE
    assert len(schedule) == 3
    for entry in schedule.values():
        assert entry["task"] in app.tasks
        assert entry["schedule"] > 0
