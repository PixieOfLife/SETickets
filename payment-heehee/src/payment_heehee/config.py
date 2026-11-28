import os


def merchant_id() -> str:
    return os.getenv("PAYFAST_MERCHANT_ID", "10000100")


def merchant_key() -> str:
    return os.getenv("PAYFAST_MERCHANT_KEY", "46f0cd694581a")


def passphrase() -> str:
    # Must match the merchant dashboard Salt Passphrase. Leave empty for unsigned
    # sandbox posts against the public test merchant (a wrong signature 400s process).
    return os.getenv("PAYFAST_PASSPHRASE", "")


def sandbox() -> bool:
    return os.getenv("PAYFAST_SANDBOX", "true").lower() in ("1", "true", "yes")


def process_url() -> str:
    if sandbox():
        return "https://sandbox.payfast.co.za/eng/process"
    return "https://www.payfast.co.za/eng/process"


def event_base() -> str:
    return os.getenv("EVENT_BABANA_URL", "http://localhost:8004").rstrip("/")


def db_base() -> str:
    return os.getenv("DB_MICOPAIN_URL", "http://localhost:8001").rstrip("/")
