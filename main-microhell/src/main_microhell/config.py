import os


def jwt_secret() -> str:
    return os.getenv("JWT_SECRET", "dev-setickets-secret-change-me")


def jwt_algo() -> str:
    return "HS256"


def jwt_expire_hours() -> int:
    return int(os.getenv("JWT_EXPIRE_HOURS", "72"))


def db_base() -> str:
    return os.getenv("DB_MICOPAIN_URL", "http://localhost:8001").rstrip("/")


def event_base() -> str:
    return os.getenv("EVENT_BABANA_URL", "http://localhost:8004").rstrip("/")


def payment_base() -> str:
    return os.getenv("PAYMENT_HEEHEE_URL", "http://localhost:8003").rstrip("/")


def public_base() -> str:
    # browser-facing URL for PayFast return/notify — ngin-nox edge (port 80)
    return os.getenv("PUBLIC_BASE_URL", "http://localhost").rstrip("/")
