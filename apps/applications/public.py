"""Public interface of the applications module.

Other modules may import only from this file.
"""

from apps.applications.application.services import (
    get_active_application,
    register_application,
)
from apps.applications.domain.exceptions import ApplicationNotFound

__all__ = ["ApplicationNotFound", "get_active_application", "register_application"]
