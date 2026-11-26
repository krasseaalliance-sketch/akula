import hmac


_PLACEHOLDER_SECRETS = {"change-me", "change-me-in-a-secret-store", "replace-me", "secret"}


def is_ops_request_allowed(expected: str | None, received: str | None, *, deployed: bool) -> bool:
    """Allow operational endpoints only with an explicit shared secret when deployed."""
    if not deployed and not expected:
        return True
    if not expected or len(expected) < 32 or expected.lower() in _PLACEHOLDER_SECRETS:
        return False
    if not received or len(received) != len(expected):
        return False
    return hmac.compare_digest(expected, received)
