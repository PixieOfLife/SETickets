from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pymongo import ReturnDocument

from db_micopain.db import close, connect, get_db
from db_micopain.models import (
    CheckInRequest,
    CodeSnapshotCreate,
    CodeSnapshotOut,
    EventCreate,
    EventOut,
    EventSecretCreate,
    EventSecretOut,
    EventUpdate,
    OrgCreate,
    OrgOut,
    PaymentCreate,
    PaymentOut,
    PaymentUpdate,
    ReserveCapacityRequest,
    TicketCreate,
    TicketOut,
    TicketUpdate,
    UserCreate,
    UserOut,
)

app = FastAPI(title="db-micopain", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid id") from exc


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _doc_id(doc: dict[str, Any]) -> str:
    return str(doc["_id"])


def _user_out(doc: dict[str, Any]) -> UserOut:
    return UserOut(
        id=_doc_id(doc),
        email=doc["email"],
        password_hash=doc["password_hash"],
        role=doc["role"],
        org_id=doc.get("org_id"),
        name=doc.get("name"),
        created_at=doc["created_at"],
    )


def _org_out(doc: dict[str, Any]) -> OrgOut:
    return OrgOut(
        id=_doc_id(doc),
        name=doc["name"],
        owner_user_id=doc.get("owner_user_id"),
        created_at=doc["created_at"],
    )


def _event_out(doc: dict[str, Any]) -> EventOut:
    return EventOut(
        id=_doc_id(doc),
        name=doc["name"],
        venue=doc["venue"],
        starts_at=doc["starts_at"],
        capacity=doc["capacity"],
        sold_count=doc.get("sold_count", 0),
        org_id=doc["org_id"],
        status=doc["status"],
        ticket_types=doc.get("ticket_types", []),
        created_at=doc["created_at"],
    )


def _ticket_out(doc: dict[str, Any]) -> TicketOut:
    return TicketOut(
        id=_doc_id(doc),
        event_id=doc["event_id"],
        ticket_type_id=doc["ticket_type_id"],
        ticket_type_name=doc["ticket_type_name"],
        attendee_id=doc["attendee_id"],
        status=doc["status"],
        seed=doc["seed"],
        master_key_id=doc["master_key_id"],
        payment_id=doc.get("payment_id"),
        price_cents=doc.get("price_cents", 0),
        issued_at=doc["issued_at"],
        checked_in_at=doc.get("checked_in_at"),
    )


def _snapshot_out(doc: dict[str, Any]) -> CodeSnapshotOut:
    return CodeSnapshotOut(
        id=_doc_id(doc),
        ticket_id=doc["ticket_id"],
        code=doc["code"],
        purpose=doc["purpose"],
        created_at=doc["created_at"],
    )


def _payment_out(doc: dict[str, Any]) -> PaymentOut:
    return PaymentOut(
        id=_doc_id(doc),
        m_payment_id=doc["m_payment_id"],
        event_id=doc["event_id"],
        user_id=doc["user_id"],
        amount_cents=doc["amount_cents"],
        status=doc["status"],
        ticket_drafts=doc.get("ticket_drafts", []),
        pf_payment_id=doc.get("pf_payment_id"),
        ticket_ids=doc.get("ticket_ids", []),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _secret_out(doc: dict[str, Any]) -> EventSecretOut:
    return EventSecretOut(
        id=_doc_id(doc),
        event_id=doc["event_id"],
        master_key=doc["master_key"],
        created_at=doc["created_at"],
    )


@app.on_event("startup")
async def startup() -> None:
    await connect()


@app.on_event("shutdown")
async def shutdown() -> None:
    await close()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# --- users ---


@app.post("/users", response_model=UserOut)
async def create_user(body: UserCreate) -> UserOut:
    db = get_db()
    doc = {
        "email": body.email.lower(),
        "password_hash": body.password_hash,
        "role": body.role,
        "org_id": body.org_id,
        "name": body.name,
        "created_at": _now(),
    }
    try:
        result = await db.users.insert_one(doc)
    except Exception as exc:
        # unique email go boom -> attendee already exists energy
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    doc["_id"] = result.inserted_id
    return _user_out(doc)


@app.get("/users/{user_id}", response_model=UserOut)
async def get_user(user_id: str) -> UserOut:
    doc = await get_db().users.find_one({"_id": _oid(user_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="User not found")
    return _user_out(doc)


@app.get("/users/by-email/{email}", response_model=UserOut)
async def get_user_by_email(email: str) -> UserOut:
    doc = await get_db().users.find_one({"email": email.lower()})
    if not doc:
        raise HTTPException(status_code=404, detail="User not found")
    return _user_out(doc)


@app.patch("/users/{user_id}", response_model=UserOut)
async def patch_user(user_id: str, patch: dict[str, Any]) -> UserOut:
    allowed = {"org_id", "name", "role", "password_hash"}
    update = {k: v for k, v in patch.items() if k in allowed}
    if not update:
        raise HTTPException(status_code=400, detail="Nothing to update")
    result = await get_db().users.find_one_and_update(
        {"_id": _oid(user_id)},
        {"$set": update},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return _user_out(result)


# --- orgs ---


@app.post("/orgs", response_model=OrgOut)
async def create_org(body: OrgCreate) -> OrgOut:
    doc = {
        "name": body.name,
        "owner_user_id": body.owner_user_id,
        "created_at": _now(),
    }
    result = await get_db().orgs.insert_one(doc)
    doc["_id"] = result.inserted_id
    return _org_out(doc)


@app.get("/orgs/{org_id}", response_model=OrgOut)
async def get_org(org_id: str) -> OrgOut:
    doc = await get_db().orgs.find_one({"_id": _oid(org_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Org not found")
    return _org_out(doc)


@app.patch("/orgs/{org_id}", response_model=OrgOut)
async def patch_org(org_id: str, patch: dict[str, Any]) -> OrgOut:
    allowed = {"name", "owner_user_id"}
    update = {k: v for k, v in patch.items() if k in allowed}
    if not update:
        raise HTTPException(status_code=400, detail="Nothing to update")
    result = await get_db().orgs.find_one_and_update(
        {"_id": _oid(org_id)},
        {"$set": update},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Org not found")
    return _org_out(result)


# --- events ---


@app.post("/events", response_model=EventOut)
async def create_event(body: EventCreate) -> EventOut:
    doc = {
        "name": body.name,
        "venue": body.venue,
        "starts_at": body.starts_at,
        "capacity": body.capacity,
        "sold_count": 0,
        "org_id": body.org_id,
        "status": body.status,
        "ticket_types": [t.model_dump() for t in body.ticket_types],
        "created_at": _now(),
    }
    result = await get_db().events.insert_one(doc)
    doc["_id"] = result.inserted_id
    return _event_out(doc)


@app.get("/events/{event_id}", response_model=EventOut)
async def get_event(event_id: str) -> EventOut:
    doc = await get_db().events.find_one({"_id": _oid(event_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Event not found")
    return _event_out(doc)


@app.get("/events", response_model=list[EventOut])
async def list_events(
    upcoming: bool = False,
    org_id: str | None = None,
    status: str | None = None,
) -> list[EventOut]:
    query: dict[str, Any] = {}
    if org_id:
        query["org_id"] = org_id
    if status:
        query["status"] = status
    if upcoming:
        query["starts_at"] = {"$gte": _now()}
        query.setdefault("status", "published")
    cursor = get_db().events.find(query).sort("starts_at", 1)
    return [_event_out(doc) async for doc in cursor]


@app.patch("/events/{event_id}", response_model=EventOut)
async def patch_event(event_id: str, body: EventUpdate) -> EventOut:
    update = body.model_dump(exclude_none=True)
    if "ticket_types" in update:
        update["ticket_types"] = [
            t if isinstance(t, dict) else t for t in update["ticket_types"]
        ]
    if not update:
        raise HTTPException(status_code=400, detail="Nothing to update")
    result = await get_db().events.find_one_and_update(
        {"_id": _oid(event_id)},
        {"$set": update},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Event not found")
    return _event_out(result)


@app.post("/events/{event_id}/reserve", response_model=EventOut)
async def reserve_capacity(event_id: str, body: ReserveCapacityRequest) -> EventOut:
    # atomic capacity gate — if two people race the last seat, one eats dirt. good.
    result = await get_db().events.find_one_and_update(
        {
            "_id": _oid(event_id),
            "$expr": {"$lte": [{"$add": ["$sold_count", body.quantity]}, "$capacity"]},
            "status": "published",
        },
        {"$inc": {"sold_count": body.quantity}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=409, detail="Event is sold out or unavailable")
    return _event_out(result)


@app.post("/events/{event_id}/release", response_model=EventOut)
async def release_capacity(event_id: str, body: ReserveCapacityRequest) -> EventOut:
    result = await get_db().events.find_one_and_update(
        {"_id": _oid(event_id), "sold_count": {"$gte": body.quantity}},
        {"$inc": {"sold_count": -body.quantity}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Event not found or nothing to release")
    return _event_out(result)


# --- tickets ---


@app.post("/tickets", response_model=TicketOut)
async def create_ticket(body: TicketCreate) -> TicketOut:
    doc = {
        "event_id": body.event_id,
        "ticket_type_id": body.ticket_type_id,
        "ticket_type_name": body.ticket_type_name,
        "attendee_id": body.attendee_id,
        "status": body.status,
        "seed": body.seed,
        "master_key_id": body.master_key_id,
        "payment_id": body.payment_id,
        "price_cents": body.price_cents,
        "issued_at": _now(),
        "checked_in_at": None,
    }
    try:
        result = await get_db().tickets.insert_one(doc)
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Ticket seed collision (wow)") from exc
    doc["_id"] = result.inserted_id
    return _ticket_out(doc)


@app.post("/tickets/bulk", response_model=list[TicketOut])
async def create_tickets_bulk(bodies: list[TicketCreate]) -> list[TicketOut]:
    docs = []
    now = _now()
    for body in bodies:
        docs.append(
            {
                "event_id": body.event_id,
                "ticket_type_id": body.ticket_type_id,
                "ticket_type_name": body.ticket_type_name,
                "attendee_id": body.attendee_id,
                "status": body.status,
                "seed": body.seed,
                "master_key_id": body.master_key_id,
                "payment_id": body.payment_id,
                "price_cents": body.price_cents,
                "issued_at": now,
                "checked_in_at": None,
            }
        )
    if not docs:
        return []
    result = await get_db().tickets.insert_many(docs)
    for doc, inserted_id in zip(docs, result.inserted_ids, strict=True):
        doc["_id"] = inserted_id
    return [_ticket_out(doc) for doc in docs]


@app.get("/tickets/{ticket_id}", response_model=TicketOut)
async def get_ticket(ticket_id: str) -> TicketOut:
    doc = await get_db().tickets.find_one({"_id": _oid(ticket_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _ticket_out(doc)


@app.get("/tickets", response_model=list[TicketOut])
async def list_tickets(
    event_id: str | None = None,
    attendee_id: str | None = None,
    status: str | None = None,
) -> list[TicketOut]:
    query: dict[str, Any] = {}
    if event_id:
        query["event_id"] = event_id
    if attendee_id:
        query["attendee_id"] = attendee_id
    if status:
        query["status"] = status
    cursor = get_db().tickets.find(query).sort("issued_at", -1)
    return [_ticket_out(doc) async for doc in cursor]


@app.patch("/tickets/{ticket_id}", response_model=TicketOut)
async def patch_ticket(ticket_id: str, body: TicketUpdate) -> TicketOut:
    update = body.model_dump(exclude_none=True)
    if not update:
        raise HTTPException(status_code=400, detail="Nothing to update")
    result = await get_db().tickets.find_one_and_update(
        {"_id": _oid(ticket_id)},
        {"$set": update},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _ticket_out(result)


@app.post("/tickets/{ticket_id}/check-in", response_model=TicketOut)
async def check_in_ticket(ticket_id: str, body: CheckInRequest | None = None) -> TicketOut:
    # findAndModify vibe: only valid -> checked_in wins. double scan = clear reject.
    when = (body.checked_in_at if body and body.checked_in_at else _now())
    result = await get_db().tickets.find_one_and_update(
        {"_id": _oid(ticket_id), "status": "valid"},
        {"$set": {"status": "checked_in", "checked_in_at": when}},
        return_document=ReturnDocument.AFTER,
    )
    if result:
        return _ticket_out(result)
    existing = await get_db().tickets.find_one({"_id": _oid(ticket_id)})
    if not existing:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if existing["status"] == "checked_in":
        raise HTTPException(status_code=409, detail="Ticket already checked in")
    if existing["status"] == "cancelled":
        raise HTTPException(status_code=409, detail="Ticket is cancelled")
    raise HTTPException(status_code=409, detail="Ticket is not valid for check-in")


# --- code_snapshots ---


@app.post("/code_snapshots", response_model=CodeSnapshotOut)
async def create_snapshot(body: CodeSnapshotCreate) -> CodeSnapshotOut:
    doc = {
        "ticket_id": body.ticket_id,
        "code": body.code,
        "purpose": body.purpose,
        "created_at": _now(),
    }
    result = await get_db().code_snapshots.insert_one(doc)
    doc["_id"] = result.inserted_id
    return _snapshot_out(doc)


@app.post("/code_snapshots/bulk", response_model=list[CodeSnapshotOut])
async def create_snapshots_bulk(bodies: list[CodeSnapshotCreate]) -> list[CodeSnapshotOut]:
    now = _now()
    docs = [
        {
            "ticket_id": b.ticket_id,
            "code": b.code,
            "purpose": b.purpose,
            "created_at": now,
        }
        for b in bodies
    ]
    if not docs:
        return []
    result = await get_db().code_snapshots.insert_many(docs)
    for doc, inserted_id in zip(docs, result.inserted_ids, strict=True):
        doc["_id"] = inserted_id
    return [_snapshot_out(doc) for doc in docs]


@app.get("/code_snapshots", response_model=list[CodeSnapshotOut])
async def list_snapshots(
    ticket_id: str | None = None,
    code: str | None = None,
    limit: int = Query(default=100, ge=1, le=5000),
) -> list[CodeSnapshotOut]:
    query: dict[str, Any] = {}
    if ticket_id:
        query["ticket_id"] = ticket_id
    if code:
        query["code"] = code
    cursor = get_db().code_snapshots.find(query).sort("created_at", -1).limit(limit)
    return [_snapshot_out(doc) async for doc in cursor]


# --- payments ---


@app.post("/payments", response_model=PaymentOut)
async def create_payment(body: PaymentCreate) -> PaymentOut:
    now = _now()
    doc = {
        "m_payment_id": body.m_payment_id,
        "event_id": body.event_id,
        "user_id": body.user_id,
        "amount_cents": body.amount_cents,
        "status": body.status,
        "ticket_drafts": body.ticket_drafts,
        "pf_payment_id": body.pf_payment_id,
        "ticket_ids": [],
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = await get_db().payments.insert_one(doc)
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Payment id already exists") from exc
    doc["_id"] = result.inserted_id
    return _payment_out(doc)


@app.get("/payments/{payment_id}", response_model=PaymentOut)
async def get_payment(payment_id: str) -> PaymentOut:
    doc = await get_db().payments.find_one({"_id": _oid(payment_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Payment not found")
    return _payment_out(doc)


@app.get("/payments/by-m-payment-id/{m_payment_id}", response_model=PaymentOut)
async def get_payment_by_m(m_payment_id: str) -> PaymentOut:
    doc = await get_db().payments.find_one({"m_payment_id": m_payment_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Payment not found")
    return _payment_out(doc)


@app.patch("/payments/{payment_id}", response_model=PaymentOut)
async def patch_payment(payment_id: str, body: PaymentUpdate) -> PaymentOut:
    update = body.model_dump(exclude_none=True)
    if not update:
        raise HTTPException(status_code=400, detail="Nothing to update")
    update["updated_at"] = _now()
    result = await get_db().payments.find_one_and_update(
        {"_id": _oid(payment_id)},
        {"$set": update},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Payment not found")
    return _payment_out(result)


# --- event_secrets ---


@app.post("/event_secrets", response_model=EventSecretOut)
async def create_event_secret(body: EventSecretCreate) -> EventSecretOut:
    doc = {
        "event_id": body.event_id,
        "master_key": body.master_key,
        "created_at": _now(),
    }
    try:
        result = await get_db().event_secrets.insert_one(doc)
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Secret already exists for event") from exc
    doc["_id"] = result.inserted_id
    return _secret_out(doc)


@app.get("/event_secrets/by-event/{event_id}", response_model=EventSecretOut)
async def get_secret_by_event(event_id: str) -> EventSecretOut:
    doc = await get_db().event_secrets.find_one({"event_id": event_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Event secret not found")
    return _secret_out(doc)


@app.get("/event_secrets/{secret_id}", response_model=EventSecretOut)
async def get_secret(secret_id: str) -> EventSecretOut:
    doc = await get_db().event_secrets.find_one({"_id": _oid(secret_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Event secret not found")
    return _secret_out(doc)


@app.get("/stats/events/{event_id}")
async def event_stats(event_id: str) -> dict[str, Any]:
    db = get_db()
    event = await db.events.find_one({"_id": _oid(event_id)})
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    pipeline = [
        {"$match": {"event_id": event_id}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ]
    counts = {row["_id"]: row["count"] async for row in db.tickets.aggregate(pipeline)}
    sold = counts.get("valid", 0) + counts.get("checked_in", 0) + counts.get("cancelled", 0)
    checked_in = counts.get("checked_in", 0)
    remaining = max(event["capacity"] - event.get("sold_count", 0), 0)
    return {
        "event_id": event_id,
        "capacity": event["capacity"],
        "sold_count": event.get("sold_count", 0),
        "sold": sold,
        "checked_in": checked_in,
        "remaining": remaining,
        "by_status": counts,
    }
