import json
import urllib.parse
import urllib.request


BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}


def serialize_event(event_type: str, data: dict) -> bytes:
    payload = {"type": event_type, "data": data}
    return json.dumps(payload).encode("utf-8")


def validate_webhook_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("Webhook URL must use HTTPS")
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise ValueError("Webhook URL must include a hostname")
    if hostname in BLOCKED_HOSTS:
        raise ValueError("Webhook host is not allowed")
    return url


def send_webhook(url: str, event_type: str, data: dict, timeout: float = 5.0) -> int:
    safe_url = validate_webhook_url(url)
    body = serialize_event(event_type, data)
    req = urllib.request.Request(
        safe_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status
