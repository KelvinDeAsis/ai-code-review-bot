import json
import urllib.request


def serialize_event(event_type: str, data: dict) -> bytes:
    payload = {"type": event_type, "data": data}
    return json.dumps(payload).encode("utf-8")
