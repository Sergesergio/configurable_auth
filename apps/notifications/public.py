"""Public interface of the notifications module.

Other modules may import only from this file.
"""

from apps.notifications.application.services import send_email, send_sms
from apps.notifications.domain.exceptions import DeliveryFailed, SmsProviderNotConfigured

__all__ = ["DeliveryFailed", "SmsProviderNotConfigured", "send_email", "send_sms"]
