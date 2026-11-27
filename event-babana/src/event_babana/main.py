import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from event_babana.codes import (
    derive_otp_secret,
    make_payload,
    new_master_key,
    new_seed,
    parse_payload,
    totp_for,
    verify_totp,
    window_payloads,
)
from event_babana.config import CANCEL_HOURS, qr_base
from event_babana.db_client import DbClient

app = FastAPI(title="event-babana", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db = DbClient()


class TicketTypeIn(BaseModel):
    name: str
    price_cents: int = Field(ge=0)
    quantity: int | None = None


class EventCreateIn(BaseModel):
    name: str
    venue: str
    starts_at: datetime
    capacity: int = Field(ge=1)
    org_id: str
    ticket_types: list[TicketTypeIn] = Field(default_factory=list)
    status: Literal["draft", "published"] = "published"


class EventUpdateIn(BaseModel):
    name: str | None = None
    venue: str | None = None
    starts_at: datetime | None = None
    capacity: int | None = None
    status: str | None = None
    ticket_types: list[TicketTypeIn] | None = None


class CheckoutIn(BaseModel):
    event_id: str
    ticket_type_id: str
    quantity: int = Field(ge=1, le=20)
    user_id: str
    user_email: str
    user_name: str | None = None
    return_url: str
    cancel_url: str
    notify_url: str


class IssueTicketsIn(BaseModel):
    m_payment_id: str
    pf_payment_id: str | None = None


class CheckInIn(BaseModel):
    code: str  # either full payload ticket_id:totp or just totp with ticket_id
    ticket_id: str | None = None


class CancelIn(BaseModel):
    ticket_id: str
    user_id: str


class OfflineFlushItem(BaseModel):
    ticket_id: str
    checked_in_at: datetime | None = None
    code: str | None = None


@app.on_event("shutdown")
async def shutdown() -> None:
    await db.aclose()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def _http_err(exc: httpx.HTTPStatusError) -> HTTPException:
    status = exc.response.status_code if exc.response is not None else 502
    detail = str(exc)
    if exc.response is not None:
        try:
            detail = exc.response.json().get("detail", detail)
        except Exception:
            detail = exc.response.text or detail
    return HTTPException(status_code=status, detail=detail)


@app.post("/events")
async def create_event(body: EventCreateIn) -> dict[str, Any]:
    types = [
        {
            "id": str(uuid.uuid4()),
            "name": t.name,
            "price_cents": t.price_cents,
            "quantity": t.quantity,
        }
        for t in body.ticket_types
    ]
    if not types:
        types = [{"id": str(uuid.uuid4()), "name": "General", "price_cents": 0, "quantity": None}]
    try:
        event = await db.create_event(
            {
                "name": body.name,
                "venue": body.venue,
                "starts_at": body.starts_at.isoformat(),
                "capacity": body.capacity,
                "org_id": body.org_id,
                "status": body.status,
                "ticket_types": types,
            }
        )
        # per-event masterkey — never leave the server, attendee only gets seed-derived otp
        await db.create_secret(event["id"], new_master_key())
        return event
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc


@app.get("/events")
async def list_events(upcoming: bool = False, org_id: str | None = None) -> list[dict[str, Any]]:
    try:
        # Public: always published. Organiser (org_id set): all statuses for that org.
        # upcoming only adds the date filter — never controls publish visibility.
        params: dict[str, Any] = {}
        if org_id:
            params["org_id"] = org_id
        else:
            params["status"] = "published"
        if upcoming:
            params["upcoming"] = True
        return await db.list_events(**params)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc


@app.get("/events/{event_id}")
async def get_event(event_id: str) -> dict[str, Any]:
    try:
        return await db.get_event(event_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc


@app.patch("/events/{event_id}")
async def update_event(event_id: str, body: EventUpdateIn) -> dict[str, Any]:
    payload = body.model_dump(exclude_none=True)
    if "ticket_types" in payload:
        payload["ticket_types"] = [
            {
                "id": str(uuid.uuid4()),
                "name": t["name"],
                "price_cents": t["price_cents"],
                "quantity": t.get("quantity"),
            }
            if "id" not in t
            else t
            for t in payload["ticket_types"]
        ]
    if "starts_at" in payload and hasattr(payload["starts_at"], "isoformat"):
        payload["starts_at"] = payload["starts_at"].isoformat()
    try:
        return await db.patch_event(event_id, payload)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc


@app.get("/events/{event_id}/stats")
async def event_stats(event_id: str) -> dict[str, Any]:
    try:
        return await db.stats(event_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc


@app.post("/checkout")
async def checkout(body: CheckoutIn) -> dict[str, Any]:
    """Reserve capacity + stash payment draft; payment-heehee does the PayFast dance."""
    try:
        event = await db.get_event(body.event_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    ttype = next((t for t in event.get("ticket_types", []) if t["id"] == body.ticket_type_id), None)
    if not ttype:
        raise HTTPException(status_code=400, detail="Unknown ticket type")

    amount = int(ttype["price_cents"]) * body.quantity
    try:
        await db.reserve(body.event_id, body.quantity)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    m_payment_id = f"pf_{uuid.uuid4().hex}"
    drafts = [
        {
            "ticket_type_id": ttype["id"],
            "ticket_type_name": ttype["name"],
            "price_cents": ttype["price_cents"],
        }
        for _ in range(body.quantity)
    ]
    try:
        payment = await db.create_payment(
            {
                "m_payment_id": m_payment_id,
                "event_id": body.event_id,
                "user_id": body.user_id,
                "amount_cents": amount,
                "status": "pending",
                "ticket_drafts": drafts,
            }
        )
    except httpx.HTTPStatusError as exc:
        await db.release(body.event_id, body.quantity)
        raise _http_err(exc) from exc

    # free tickets skip PayFast — money wizards hate amount=0.00
    if amount == 0:
        issued = await issue_tickets(
            IssueTicketsIn(m_payment_id=m_payment_id, pf_payment_id="free")
        )
        return {
            "payment_id": payment["id"],
            "m_payment_id": m_payment_id,
            "amount_cents": amount,
            "free": True,
            "issued": issued,
            "payfast": None,
        }

    # hand off to payment-heehee — if this fails we still got a pending payment row, oh well
    from event_babana.config import payment_base

    async with httpx.AsyncClient(timeout=30.0) as client:
        pay_resp = await client.post(
            f"{payment_base()}/payfast/initiate",
            json={
                "m_payment_id": m_payment_id,
                "amount_cents": amount,
                "item_name": f"{event['name']} - {ttype['name']} x{body.quantity}",
                "email_address": body.user_email,
                "name_first": (body.user_name or "SETickets").split(" ")[0],
                "return_url": body.return_url,
                "cancel_url": body.cancel_url,
                "notify_url": body.notify_url,
            },
        )
        if pay_resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"Payment initiate failed: {pay_resp.text}")
        pay_data = pay_resp.json()

    return {
        "payment_id": payment["id"],
        "m_payment_id": m_payment_id,
        "amount_cents": amount,
        "payfast": pay_data,
    }


@app.post("/tickets/issue")
async def issue_tickets(body: IssueTicketsIn) -> dict[str, Any]:
    """Called by payment-heehee after ITN says paid. This is the money->ticket alchemy."""
    try:
        payment = await db.get_payment_by_m(body.m_payment_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    if payment["status"] == "paid" and payment.get("ticket_ids"):
        return {"payment": payment, "tickets": [], "already_issued": True}

    try:
        secret = await db.get_secret_by_event(payment["event_id"])
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    ticket_bodies = []
    for draft in payment.get("ticket_drafts", []):
        ticket_bodies.append(
            {
                "event_id": payment["event_id"],
                "ticket_type_id": draft["ticket_type_id"],
                "ticket_type_name": draft["ticket_type_name"],
                "attendee_id": payment["user_id"],
                "status": "valid",
                "seed": new_seed(),
                "master_key_id": secret["id"],
                "payment_id": payment["id"],
                "price_cents": draft.get("price_cents", 0),
            }
        )

    try:
        tickets = await db.create_tickets(ticket_bodies) if ticket_bodies else []
        payment = await db.patch_payment(
            payment["id"],
            {
                "status": "paid",
                "pf_payment_id": body.pf_payment_id,
                "ticket_ids": [t["id"] for t in tickets],
            },
        )
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    return {"payment": payment, "tickets": tickets, "already_issued": False}


async def _otp_secret_for_ticket(ticket: dict[str, Any]) -> str:
    secret = await db.get_secret(ticket["master_key_id"])
    return derive_otp_secret(secret["master_key"], ticket["seed"])


@app.get("/tickets/mine")
async def my_tickets(user_id: str) -> list[dict[str, Any]]:
    try:
        tickets = await db.list_tickets(attendee_id=user_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc
    # strip seed from attendee-facing list? nah they need otp via /tickets/{id}/live
    safe = []
    for t in tickets:
        safe.append({k: v for k, v in t.items() if k != "seed"})
    return safe


@app.get("/tickets/{ticket_id}")
async def get_ticket(ticket_id: str, user_id: str | None = None) -> dict[str, Any]:
    try:
        ticket = await db.get_ticket(ticket_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc
    if user_id and ticket["attendee_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your ticket")
    out = {k: v for k, v in ticket.items() if k != "seed"}
    return out


@app.get("/tickets/{ticket_id}/live")
async def live_code(ticket_id: str, user_id: str | None = None) -> dict[str, Any]:
    try:
        ticket = await db.get_ticket(ticket_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc
    if user_id and ticket["attendee_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your ticket")
    if ticket["status"] not in ("valid", "checked_in"):
        raise HTTPException(status_code=409, detail="Ticket is not active")
    otp_secret = await _otp_secret_for_ticket(ticket)
    code = make_payload(ticket_id, totp_for(otp_secret))
    return {
        "ticket_id": ticket_id,
        "code": code,
        "period_seconds": 60,
        "status": ticket["status"],
    }


@app.get("/tickets/{ticket_id}/qr.png")
async def ticket_qr_png(ticket_id: str, user_id: str | None = None, download: bool = False) -> Response:
    try:
        ticket = await db.get_ticket(ticket_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc
    if user_id and ticket["attendee_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your ticket")
    if ticket["status"] == "cancelled":
        raise HTTPException(status_code=409, detail="Ticket is cancelled")

    otp_secret = await _otp_secret_for_ticket(ticket)
    payloads = window_payloads(ticket_id, otp_secret, windows=1)
    primary = payloads[len(payloads) // 2]

    # EVERY download writes snapshots — offline door scanners thank us later
    if download:
        await db.create_snapshots(
            [{"ticket_id": ticket_id, "code": p, "purpose": "download"} for p in payloads]
        )

    async with httpx.AsyncClient(timeout=30.0) as client:
        qr_resp = await client.post(f"{qr_base()}/genqr/", json={"data": primary})
        if qr_resp.status_code >= 400:
            raise HTTPException(status_code=502, detail="QR generation failed")
        headers = {}
        if download:
            headers["Content-Disposition"] = f'attachment; filename="ticket-{ticket_id}.png"'
        return Response(content=qr_resp.content, media_type="image/png", headers=headers)


@app.post("/check-in")
async def check_in(body: CheckInIn) -> dict[str, Any]:
    ticket_id = body.ticket_id
    totp_code = body.code.strip()
    parsed = parse_payload(body.code)
    if parsed:
        ticket_id, totp_code = parsed
    if not ticket_id:
        raise HTTPException(status_code=400, detail="ticket_id required")

    try:
        ticket = await db.get_ticket(ticket_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    if ticket["status"] == "checked_in":
        raise HTTPException(status_code=409, detail="Ticket already checked in")
    if ticket["status"] == "cancelled":
        raise HTTPException(status_code=409, detail="Ticket is cancelled")
    if ticket["status"] != "valid":
        raise HTTPException(status_code=409, detail="Ticket is not valid for check-in")

    otp_secret = await _otp_secret_for_ticket(ticket)
    live_ok = verify_totp(otp_secret, totp_code, valid_window=1)

    snapshot_ok = False
    if not live_ok:
        # maybe they downloaded a snapshot earlier and the stadium wifi is crying
        snaps = await db.list_snapshots(ticket_id=ticket_id, code=make_payload(ticket_id, totp_code))
        if not snaps:
            snaps = await db.list_snapshots(code=body.code.strip())
        snapshot_ok = any(s["ticket_id"] == ticket_id for s in snaps)

    if not live_ok and not snapshot_ok:
        raise HTTPException(status_code=401, detail="Invalid ticket code")

    try:
        updated = await db.check_in(ticket_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    return {"ok": True, "ticket": {k: v for k, v in updated.items() if k != "seed"}}


@app.post("/cancel")
async def cancel_ticket(body: CancelIn) -> dict[str, Any]:
    try:
        ticket = await db.get_ticket(body.ticket_id)
        event = await db.get_event(ticket["event_id"])
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    if ticket["attendee_id"] != body.user_id:
        raise HTTPException(status_code=403, detail="Not your ticket")
    if ticket["status"] != "valid":
        raise HTTPException(status_code=409, detail="Only valid tickets can be cancelled")

    starts = event["starts_at"]
    if isinstance(starts, str):
        starts = datetime.fromisoformat(starts.replace("Z", "+00:00"))
    if starts.tzinfo is None:
        starts = starts.replace(tzinfo=timezone.utc)
    if starts - datetime.now(timezone.utc) < timedelta(hours=CANCEL_HOURS):
        raise HTTPException(
            status_code=409,
            detail=f"Cancellation only allowed at least {CANCEL_HOURS} hours before the event",
        )

    try:
        updated = await db.patch_ticket(body.ticket_id, {"status": "cancelled"})
        await db.release(ticket["event_id"], 1)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    return {"ok": True, "ticket": {k: v for k, v in updated.items() if k != "seed"}}


@app.get("/events/{event_id}/sync-pack")
async def sync_pack(event_id: str, org_id: str | None = None) -> dict[str, Any]:
    """Offline door pack: otp secrets + recent snapshots. staff phone only, dont leak to attendees."""
    try:
        event = await db.get_event(event_id)
        if org_id and event["org_id"] != org_id:
            raise HTTPException(status_code=403, detail="Not your event")
        secret = await db.get_secret_by_event(event_id)
        tickets = await db.list_tickets(event_id=event_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc

    pack_tickets = []
    snapshot_rows: list[dict[str, Any]] = []
    for t in tickets:
        if t["status"] in ("cancelled", "pending_payment"):
            continue
        otp_secret = derive_otp_secret(secret["master_key"], t["seed"])
        pack_tickets.append(
            {
                "ticket_id": t["id"],
                "status": t["status"],
                "otp_secret": otp_secret,
                "ticket_type_name": t["ticket_type_name"],
                "attendee_id": t["attendee_id"],
            }
        )
        snaps = await db.list_snapshots(ticket_id=t["id"], limit=12)
        snapshot_rows.extend(snaps)
        # also pre-bake a sync snapshot window so offline has something even without downloads
        payloads = window_payloads(t["id"], otp_secret, windows=1)
        baked = [{"ticket_id": t["id"], "code": p, "purpose": "sync"} for p in payloads]
        await db.create_snapshots(baked)
        snapshot_rows.extend(baked)

    return {
        "event_id": event_id,
        "event_name": event["name"],
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "period_seconds": 60,
        "tickets": pack_tickets,
        "code_snapshots": [
            {"ticket_id": s["ticket_id"], "code": s["code"], "purpose": s.get("purpose", "sync")}
            for s in snapshot_rows
        ],
    }


@app.post("/check-in/flush")
async def flush_offline(items: list[OfflineFlushItem]) -> dict[str, Any]:
    results = []
    for item in items:
        try:
            if item.code:
                await check_in(CheckInIn(code=item.code, ticket_id=item.ticket_id))
            else:
                await db.check_in(item.ticket_id)
            results.append({"ticket_id": item.ticket_id, "ok": True})
        except HTTPException as exc:
            results.append({"ticket_id": item.ticket_id, "ok": False, "detail": exc.detail})
        except httpx.HTTPStatusError as exc:
            err = _http_err(exc)
            results.append({"ticket_id": item.ticket_id, "ok": False, "detail": err.detail})
    return {"results": results}


@app.get("/events/{event_id}/tickets")
async def list_event_tickets(event_id: str) -> list[dict[str, Any]]:
    try:
        tickets = await db.list_tickets(event_id=event_id)
    except httpx.HTTPStatusError as exc:
        raise _http_err(exc) from exc
    return [{k: v for k, v in t.items() if k != "seed"} for t in tickets]
