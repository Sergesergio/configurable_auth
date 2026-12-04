from apps.applications.domain.exceptions import ApplicationNotFound
from apps.applications.domain.models import Application


def register_application(*, name: str, slug: str) -> Application:
    return Application.objects.create(name=name, slug=slug)


def get_active_application(application_id) -> Application:
    try:
        return Application.objects.get(pk=application_id, is_active=True)
    except Application.DoesNotExist as exc:
        raise ApplicationNotFound(str(application_id)) from exc
