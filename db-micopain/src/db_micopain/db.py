import os
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def mongo_uri() -> str:
    return os.getenv("MONGO_URI", "mongodb://root:root@localhost:27017")


def db_name() -> str:
    return os.getenv("MONGO_DB", "setickets")


async def connect() -> AsyncIOMotorDatabase:
    global _client, _db
    if _db is not None:
        return _db
    # authSource=admin cos root lives there and compose loves being pedantic about it
    uri = mongo_uri()
    _client = AsyncIOMotorClient(uri)
    _db = _client[db_name()]
    await ensure_indexes(_db)
    return _db


async def close() -> None:
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None


def get_db() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("db not connected yet, lifespan goof?")
    return _db


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.users.create_index("email", unique=True)
    await db.tickets.create_index("seed", unique=True)
    await db.tickets.create_index([("event_id", 1), ("status", 1)])
    await db.tickets.create_index([("attendee_id", 1), ("status", 1)])
    await db.code_snapshots.create_index("code")
    await db.code_snapshots.create_index([("ticket_id", 1), ("created_at", -1)])
    await db.payments.create_index("m_payment_id", unique=True)
    await db.payments.create_index("pf_payment_id", sparse=True)
    await db.event_secrets.create_index("event_id", unique=True)
    await db.events.create_index([("starts_at", 1), ("status", 1)])
    await db.events.create_index("org_id")
