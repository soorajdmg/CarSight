import json
from defs import Record

def serialize_record(record: Record) -> bytes:
    """
    Serialize a Record into a JSON byte sequence.
    """
    payload = {
        "sensor_id": record.sensor_id.value,
        "value": record.value,
        "timestamp_ns": record.timestamp_ns,
        "status": record.status.value,
    }
    return json.dumps(
        payload,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

def decode_json(data: bytes) -> dict:
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid JSON payload") from exc