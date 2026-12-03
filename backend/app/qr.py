import hmac
import re
from zlib import crc32


_SPOT_ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
_PAYLOAD = rf"(HP1\|spot:({_SPOT_ID}))\|([0-9A-F]{{8}})"


def _checksum(body: str) -> str:
    return f"{crc32(body.encode('ascii')):08X}"


def encode_anchor(spot_id: str) -> str:
    if not re.fullmatch(_SPOT_ID, spot_id):
        raise ValueError("Invalid spot ID")
    body = f"HP1|spot:{spot_id}"
    return f"{body}|{_checksum(body)}"


def decode_anchor(payload: str) -> str | None:
    match = re.fullmatch(_PAYLOAD, payload)
    if match is None:
        return None
    body, spot_id, checksum = match.groups()
    return spot_id if hmac.compare_digest(checksum, _checksum(body)) else None
