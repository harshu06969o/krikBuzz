"""Only the pywebpush 2.5 API used by the isolated delivery adapter."""

from requests import Response, Session

class WebPushException(Exception):
    status_code: int | None

def webpush(
    *,
    subscription_info: dict[str, object],
    data: str,
    vapid_private_key: str,
    vapid_claims: dict[str, str],
    ttl: int,
    timeout: int,
    requests_session: Session,
) -> Response: ...
