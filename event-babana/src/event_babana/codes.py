import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timezone

import pyotp

from event_babana.config import TOTP_DIGITS, TOTP_PERIOD


def new_seed() -> str:
    return secrets.token_hex(32)


def new_master_key() -> str:
    return secrets.token_hex(32)


def derive_otp_secret(master_key_hex: str, seed_hex: str) -> str:
    # HMAC(master, seed) -> base32 so pyotp/otpauth dont scream at us
    digest = hmac.new(
        bytes.fromhex(master_key_hex),
        bytes.fromhex(seed_hex),
        hashlib.sha256,
    ).digest()
    return base64.b32encode(digest).decode("ascii").rstrip("=")


def totp_for(otp_secret_b32: str, for_time: datetime | None = None) -> str:
    # pad base32 cos we stripped padding for compact storage vibes
    padded = otp_secret_b32 + ("=" * ((8 - len(otp_secret_b32) % 8) % 8))
    totp = pyotp.TOTP(padded, digits=TOTP_DIGITS, interval=TOTP_PERIOD)
    if for_time is None:
        return totp.now()
    return totp.at(for_time)


def make_payload(ticket_id: str, totp_code: str) -> str:
    # compact stable: ticket_id:totp — scanners eat this, microwave QRs it
    return f"{ticket_id}:{totp_code}"


def parse_payload(payload: str) -> tuple[str, str] | None:
    parts = payload.strip().split(":")
    if len(parts) != 2:
        return None
    ticket_id, code = parts[0].strip(), parts[1].strip()
    if not ticket_id or not code:
        return None
    return ticket_id, code


def verify_totp(otp_secret_b32: str, code: str, valid_window: int = 1) -> bool:
    padded = otp_secret_b32 + ("=" * ((8 - len(otp_secret_b32) % 8) % 8))
    totp = pyotp.TOTP(padded, digits=TOTP_DIGITS, interval=TOTP_PERIOD)
    # window=1 means ±1 period so clock skew at the door doesnt ruin lives
    return bool(totp.verify(code, valid_window=valid_window))


def window_payloads(ticket_id: str, otp_secret_b32: str, windows: int = 1) -> list[str]:
    now = datetime.now(timezone.utc).timestamp()
    period = TOTP_PERIOD
    out: list[str] = []
    for offset in range(-windows, windows + 1):
        t = datetime.fromtimestamp(now + offset * period, tz=timezone.utc)
        out.append(make_payload(ticket_id, totp_for(otp_secret_b32, t)))
    return out
