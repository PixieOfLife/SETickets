import os


def db_base() -> str:
    return os.getenv("DB_MICOPAIN_URL", "http://localhost:8001").rstrip("/")


def qr_base() -> str:
    return os.getenv("IMAGE_MICROWAVE_URL", "http://localhost:8002").rstrip("/")


def payment_base() -> str:
    return os.getenv("PAYMENT_HEEHEE_URL", "http://localhost:8003").rstrip("/")


TOTP_PERIOD = int(os.getenv("TOTP_PERIOD", "60"))
TOTP_DIGITS = 6
CANCEL_HOURS = 48
