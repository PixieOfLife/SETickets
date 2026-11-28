from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field

from payment_heehee.config import db_base, event_base
from payment_heehee.payfast import initiate_fields, payment_process_url, verify_itn

app = FastAPI(title="payment-heehee", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class InitiateIn(BaseModel):
    m_payment_id: str
    amount_cents: int = Field(ge=0)
    item_name: str
    email_address: EmailStr
    name_first: str = "Guest"
    return_url: str
    cancel_url: str
    notify_url: str


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/payfast/initiate")
async def initiate(body: InitiateIn) -> dict[str, Any]:
    fields = initiate_fields(
        m_payment_id=body.m_payment_id,
        amount_cents=body.amount_cents,
        item_name=body.item_name,
        email_address=str(body.email_address),
        name_first=body.name_first,
        return_url=body.return_url,
        cancel_url=body.cancel_url,
        notify_url=body.notify_url,
    )
    return {
        "process_url": payment_process_url(),
        "fields": fields,
        "m_payment_id": body.m_payment_id,
    }


@app.post("/payfast/itn")
async def payfast_itn(request: Request) -> dict[str, str]:
    """PayFast Instant Transaction Notification — trust nothing, verify signature, then issue."""
    form = await request.form()
    data = {k: str(v) for k, v in form.items()}

    if not verify_itn(data):
        # sandbox sometimes weird; still refuse forged ITNs in prod energy
        raise HTTPException(status_code=400, detail="Invalid PayFast signature")

    payment_status = data.get("payment_status", "")
    m_payment_id = data.get("m_payment_id", "")
    pf_payment_id = data.get("pf_payment_id")

    if not m_payment_id:
        raise HTTPException(status_code=400, detail="Missing m_payment_id")

    if payment_status != "COMPLETE":
        # mark failed/cancelled if we can, but dont issue tickets for half-baked money
        async with httpx.AsyncClient(timeout=30.0) as client:
            pay = await client.get(f"{db_base()}/payments/by-m-payment-id/{m_payment_id}")
            if pay.status_code == 200:
                payment = pay.json()
                status = "failed" if payment_status == "FAILED" else "cancelled"
                await client.patch(
                    f"{db_base()}/payments/{payment['id']}",
                    json={"status": status, "pf_payment_id": pf_payment_id},
                )
        return {"status": "ignored", "payment_status": payment_status}

    async with httpx.AsyncClient(timeout=60.0) as client:
        issue = await client.post(
            f"{event_base()}/tickets/issue",
            json={"m_payment_id": m_payment_id, "pf_payment_id": pf_payment_id},
        )
        if issue.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"Ticket issue failed: {issue.text}")

    return {"status": "ok"}


@app.post("/payfast/sandbox-complete")
async def sandbox_complete(m_payment_id: str, pf_payment_id: str = "sandbox-pf") -> dict[str, Any]:
    """Dev helper when you dont wanna wait for real ITN tunnel drama."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        issue = await client.post(
            f"{event_base()}/tickets/issue",
            json={"m_payment_id": m_payment_id, "pf_payment_id": pf_payment_id},
        )
        if issue.status_code >= 400:
            raise HTTPException(status_code=502, detail=issue.text)
        return issue.json()
