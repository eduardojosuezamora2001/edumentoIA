import base64
import binascii
import json
import uuid

from fastapi import HTTPException


def encode_name_cursor(name: str, entity_id: uuid.UUID) -> str:
    payload = json.dumps([name, str(entity_id)], ensure_ascii=False).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def decode_name_cursor(cursor: str) -> tuple[str, uuid.UUID]:
    try:
        payload = base64.b64decode(
            cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True
        )
        value = json.loads(payload)
        if (
            not isinstance(value, list)
            or len(value) != 2
            or not isinstance(value[0], str)
            or len(value[0]) > 200
            or "\x00" in value[0]
            or not isinstance(value[1], str)
        ):
            raise ValueError
        value[0].encode("utf-8")
        return value[0], uuid.UUID(value[1])
    except (ValueError, binascii.Error, RecursionError) as exc:
        raise HTTPException(422, "Invalid pagination cursor") from exc
