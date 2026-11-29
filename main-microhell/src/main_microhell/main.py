from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

from main_microhell.auth import (
    TokenUser,
    current_user,
    hash_password,
    make_token,
    require_organiser,
    verify_password,
)
from main_microhell.config import db_base, event_base, payment_base, public_base

app = FastAPI(title="main-microhell", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    role: Literal["organiser", "attendee"] = "attendee"
    name: str | None = None
    org_name: str | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class EventCreateIn(BaseModel):
    name: str
    venue: str
    starts_at: str
    capacity: int = Field(ge=1)
    ticket_types: list[dict[str, Any]] = Field(default_factory=list)


class CheckoutIn(BaseModel):
    event_id: str
    ticket_type_id: str
    quantity: int = Field(ge=1, le=20)


class CheckInIn(BaseModel):
    code: str
    ticket_id: str | None = None


def _err(resp: httpx.Response) -> HTTPException:
    detail: Any = resp.text
    try:
        detail = resp.json().get("detail", detail)
    except Exception:
        pass
    return HTTPException(status_code=resp.status_code, detail=detail)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/auth/register")
async def register(body: RegisterIn) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        existing = await client.get(f"{db_base()}/users/by-email/{body.email}")
        if existing.status_code == 200:
            raise HTTPException(status_code=409, detail="Email already registered")

        org_id = None
        if body.role == "organiser":
            org_name = body.org_name or f"{body.name or body.email}'s Org"
            org_resp = await client.post(f"{db_base()}/orgs", json={"name": org_name})
            if org_resp.status_code >= 400:
                raise _err(org_resp)
            org_id = org_resp.json()["id"]

        user_resp = await client.post(
            f"{db_base()}/users",
            json={
                "email": str(body.email).lower(),
                "password_hash": hash_password(body.password),
                "role": body.role,
                "org_id": org_id,
                "name": body.name,
            },
        )
        if user_resp.status_code >= 400:
            raise _err(user_resp)
        user = user_resp.json()

        if org_id:
            await client.patch(
                f"{db_base()}/orgs/{org_id}",
                json={"owner_user_id": user["id"]},
            )

        token = make_token(user)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "email": user["email"],
                "role": user["role"],
                "org_id": user.get("org_id"),
                "name": user.get("name"),
            },
        }


@app.post("/api/auth/login")
async def login(body: LoginIn) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(f"{db_base()}/users/by-email/{body.email}")
        if resp.status_code == 404:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        if resp.status_code >= 400:
            raise _err(resp)
        user = resp.json()
        if not verify_password(body.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        token = make_token(user)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user["id"],
                "email": user["email"],
                "role": user["role"],
                "org_id": user.get("org_id"),
                "name": user.get("name"),
            },
        }


@app.get("/api/auth/me")
async def me(user: TokenUser = Depends(current_user)) -> dict[str, Any]:
    return user.model_dump()


@app.get("/api/events")
async def list_events(upcoming: bool = False) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(f"{event_base()}/events", params={"upcoming": upcoming})
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/events/{event_id}")
async def get_event(event_id: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(f"{event_base()}/events/{event_id}")
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.post("/api/events")
async def create_event(
    body: EventCreateIn,
    user: TokenUser = Depends(require_organiser),
) -> dict[str, Any]:
    if not user.org_id:
        raise HTTPException(status_code=400, detail="Organiser has no org")
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{event_base()}/events",
            json={
                "name": body.name,
                "venue": body.venue,
                "starts_at": body.starts_at,
                "capacity": body.capacity,
                "org_id": user.org_id,
                "ticket_types": body.ticket_types,
                "status": "published",
            },
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/organiser/events")
async def organiser_events(user: TokenUser = Depends(require_organiser)) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{event_base()}/events",
            params={"upcoming": False, "org_id": user.org_id},
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/events/{event_id}/stats")
async def event_stats(
    event_id: str,
    user: TokenUser = Depends(require_organiser),
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        ev = await client.get(f"{event_base()}/events/{event_id}")
        if ev.status_code >= 400:
            raise _err(ev)
        if ev.json().get("org_id") != user.org_id:
            raise HTTPException(status_code=403, detail="Not your event")
        resp = await client.get(f"{event_base()}/events/{event_id}/stats")
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.post("/api/checkout")
async def checkout(body: CheckoutIn, user: TokenUser = Depends(current_user)) -> dict[str, Any]:
    public = public_base()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{event_base()}/checkout",
            json={
                "event_id": body.event_id,
                "ticket_type_id": body.ticket_type_id,
                "quantity": body.quantity,
                "user_id": user.id,
                "user_email": user.email,
                "user_name": user.name,
                "return_url": f"{public}/payment/return",
                "cancel_url": f"{public}/payment/cancel",
                # notify hits payment service; PUBLIC may need tunnel for real PayFast
                "notify_url": f"{public}/api/payfast/itn",
            },
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.post("/api/payfast/itn")
async def proxy_itn(request: Request) -> Response:
    # bounce ITN to payment-heehee so PayFast only needs one public URL
    body = await request.body()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{payment_base()}/payfast/itn",
            content=body,
            headers={"Content-Type": request.headers.get("content-type", "application/x-www-form-urlencoded")},
        )
        return Response(content=resp.content, status_code=resp.status_code, media_type="application/json")


@app.post("/api/payfast/sandbox-complete")
async def sandbox_complete(
    m_payment_id: str,
    user: TokenUser = Depends(current_user),
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{payment_base()}/payfast/sandbox-complete",
            params={"m_payment_id": m_payment_id},
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/tickets/mine")
async def my_tickets(user: TokenUser = Depends(current_user)) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(f"{event_base()}/tickets/mine", params={"user_id": user.id})
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/tickets/{ticket_id}/live")
async def live_code(ticket_id: str, user: TokenUser = Depends(current_user)) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{event_base()}/tickets/{ticket_id}/live",
            params={"user_id": user.id},
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/tickets/{ticket_id}/qr.png")
async def ticket_qr(
    ticket_id: str,
    download: bool = False,
    user: TokenUser = Depends(current_user),
) -> Response:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{event_base()}/tickets/{ticket_id}/qr.png",
            params={"user_id": user.id, "download": download},
        )
        if resp.status_code >= 400:
            raise _err(resp)
        headers = {}
        if download:
            headers["Content-Disposition"] = f'attachment; filename="ticket-{ticket_id}.png"'
        return Response(content=resp.content, media_type="image/png", headers=headers)


@app.post("/api/tickets/{ticket_id}/cancel")
async def cancel_ticket(ticket_id: str, user: TokenUser = Depends(current_user)) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{event_base()}/cancel",
            json={"ticket_id": ticket_id, "user_id": user.id},
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.post("/api/check-in")
async def check_in(body: CheckInIn, user: TokenUser = Depends(require_organiser)) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{event_base()}/check-in", json=body.model_dump())
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.get("/api/events/{event_id}/sync-pack")
async def sync_pack(event_id: str, user: TokenUser = Depends(require_organiser)) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.get(
            f"{event_base()}/events/{event_id}/sync-pack",
            params={"org_id": user.org_id},
        )
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


@app.post("/api/check-in/flush")
async def flush_checkins(
    items: list[dict[str, Any]],
    user: TokenUser = Depends(require_organiser),
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{event_base()}/check-in/flush", json=items)
        if resp.status_code >= 400:
            raise _err(resp)
        return resp.json()


# Serve React SPA if built — otherwise API-only mode for backend-first chaos
if WEB_DIST.is_dir():
    assets = WEB_DIST / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}")
    async def spa(full_path: str) -> FileResponse:
        candidate = WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(WEB_DIST / "index.html")
