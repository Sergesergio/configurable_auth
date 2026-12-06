from django.utils.crypto import salted_hmac


def target_fingerprint(application_id, kind: str, value: str) -> str:
    """A stable one-way fingerprint of an email or phone number.

    It lets investigators find every event about the same address without the audit trail
    storing the address itself.
    """
    message = "\x1f".join([str(application_id or ""), kind, value.strip().lower()])
    return salted_hmac("audit.target-fingerprint", message, algorithm="sha256").hexdigest()
