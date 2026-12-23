import json


def event(name: str, **fields: object) -> None:
    """Only pass generated metadata here, never request or exception contents."""
    print(json.dumps({"event": name, **fields}), flush=True)
