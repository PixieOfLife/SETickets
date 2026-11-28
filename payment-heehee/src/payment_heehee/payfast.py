import hashlib
from urllib.parse import urlencode

from payment_heehee.config import merchant_id, merchant_key, passphrase, process_url

# PayFast custom-form signature order (docs "Create your checkout form") — not alphabetical
CHECKOUT_FIELD_ORDER = [
    "merchant_id",
    "merchant_key",
    "return_url",
    "cancel_url",
    "notify_url",
    "name_first",
    "name_last",
    "email_address",
    "cell_number",
    "m_payment_id",
    "amount",
    "item_name",
    "item_description",
]


def _pf_encode(value: str) -> str:
    # PayFast wants spaces as + and urlencoded otherwise. their docs are a vibes-based experience.
    return urlencode({"v": value})[2:].replace("%20", "+")


def build_signature(fields: dict[str, str]) -> str:
    # Prefer documented checkout order; fall back to insertion order for unknown keys (ITN extras).
    pairs = []
    seen: set[str] = set()
    for key in CHECKOUT_FIELD_ORDER:
        if key not in fields:
            continue
        value = fields[key]
        seen.add(key)
        if value is None or value == "":
            continue
        pairs.append(f"{key}={_pf_encode(str(value))}")
    for key, value in fields.items():
        if key in seen or key == "signature":
            continue
        if value is None or value == "":
            continue
        pairs.append(f"{key}={_pf_encode(str(value))}")
    param_string = "&".join(pairs)
    phrase = passphrase()
    if phrase:
        param_string = f"{param_string}&passphrase={_pf_encode(phrase)}"
    return hashlib.md5(param_string.encode("utf-8")).hexdigest()


def initiate_fields(
    *,
    m_payment_id: str,
    amount_cents: int,
    item_name: str,
    email_address: str,
    name_first: str,
    return_url: str,
    cancel_url: str,
    notify_url: str,
) -> dict[str, str]:
    amount = f"{amount_cents / 100:.2f}"
    raw = {
        "merchant_id": merchant_id(),
        "merchant_key": merchant_key(),
        "return_url": return_url,
        "cancel_url": cancel_url,
        "notify_url": notify_url,
        "name_first": name_first[:100],
        "email_address": email_address,
        "m_payment_id": m_payment_id,
        "amount": amount,
        "item_name": item_name[:100],
    }
    # Emit in PayFast order so the browser form matches the signature string
    fields: dict[str, str] = {}
    for key in CHECKOUT_FIELD_ORDER:
        value = raw.get(key)
        if value is None or value == "":
            continue
        fields[key] = value
    # Public sandbox merchant 10000100 currently rejects the docs passphrase; an incorrect
    # signature 400s the process URL, while an unsigned form is accepted. Only sign when a
    # passphrase is configured (must match the merchant dashboard Salt Passphrase).
    if passphrase():
        fields["signature"] = build_signature(fields)
    return fields


def verify_itn(data: dict[str, str]) -> bool:
    # ITN paranoia hour: rebuild signature without the signature field itself
    received = data.get("signature", "")
    check = {k: v for k, v in data.items() if k != "signature"}
    ordered = {k: v for k, v in check.items() if v not in (None, "")}
    expected = build_signature(ordered)
    return received.lower() == expected.lower()


def payment_process_url() -> str:
    return process_url()
