class AuditEvents:
    """Names of the events we record. Keep them stable: they are searched and filtered on."""

    OTP_REQUESTED = "otp.requested"
    REGISTRATION_COMPLETED = "registration.completed"
    REGISTRATION_FAILED = "registration.failed"
    LOGIN_SUCCEEDED = "login.succeeded"
    LOGIN_FAILED = "login.failed"
    IDENTITY_LINKED = "identity.linked"
    IDENTITY_LINK_FAILED = "identity.link_failed"
    SESSION_REVOKED = "session.revoked"
    REFRESH_REUSE_DETECTED = "refresh.reuse_detected"
    API_KEY_CREATED = "api_key.created"
    API_KEY_REVOKED = "api_key.revoked"
