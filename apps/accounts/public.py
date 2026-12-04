"""Public interface of the accounts module.

Other modules may import only from this file.
"""

from apps.accounts.application.services import create_account

__all__ = ["create_account"]
