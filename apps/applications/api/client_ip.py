import ipaddress

from django.conf import settings

END_USER_IP_HEADER = "X-End-User-IP"


def _valid_ip(value: str):
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def get_client_ip(request) -> str:
    """The end user's IP address, trusting only what we can trust.

    - Secret-key callers (servers) may declare the end user's IP in X-End-User-IP.
    - Otherwise we take the address our own reverse proxies recorded: the entry
      TRUSTED_PROXY_COUNT places from the right of X-Forwarded-For, which a client cannot forge.
    - Without proxies (development) we use the socket address.
    """
    if getattr(request.user, "is_secret", False):
        declared = request.headers.get(END_USER_IP_HEADER)
        if declared:
            ip = _valid_ip(declared)
            if ip:
                return ip
    proxies = settings.TRUSTED_PROXY_COUNT
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if proxies > 0 and forwarded:
        hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        if len(hops) >= proxies:
            ip = _valid_ip(hops[-proxies])
            if ip:
                return ip
    return request.META.get("REMOTE_ADDR", "")
