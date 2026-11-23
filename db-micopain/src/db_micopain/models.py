from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


Role = Literal["organiser", "attendee"]
TicketStatus = Literal["pending_payment", "valid", "checked_in", "cancelled"]
PaymentStatus = Literal["pending", "paid", "failed", "cancelled"]
EventStatus = Literal["draft", "published", "cancelled", "completed"]
SnapshotPurpose = Literal["download", "sync"]


class TicketType(BaseModel):
    id: str
    name: str
    price_cents: int = Field(ge=0)
    quantity: int | None = None  # None = unlimited-ish, still gated by event capacity


class UserCreate(BaseModel):
    email: EmailStr
    password_hash: str
    role: Role = "attendee"
    org_id: str | None = None
    name: str | None = None


class UserOut(BaseModel):
    id: str
    email: EmailStr
    password_hash: str
    role: Role
    org_id: str | None = None
    name: str | None = None
    created_at: datetime


class OrgCreate(BaseModel):
    name: str
    owner_user_id: str | None = None


class OrgOut(BaseModel):
    id: str
    name: str
    owner_user_id: str | None = None
    created_at: datetime


class EventCreate(BaseModel):
    name: str
    venue: str
    starts_at: datetime
    capacity: int = Field(ge=1)
    org_id: str
    status: EventStatus = "published"
    ticket_types: list[TicketType] = Field(default_factory=list)


class EventUpdate(BaseModel):
    name: str | None = None
    venue: str | None = None
    starts_at: datetime | None = None
    capacity: int | None = None
    status: EventStatus | None = None
    ticket_types: list[TicketType] | None = None


class EventOut(BaseModel):
    id: str
    name: str
    venue: str
    starts_at: datetime
    capacity: int
    sold_count: int = 0
    org_id: str
    status: EventStatus
    ticket_types: list[TicketType] = Field(default_factory=list)
    created_at: datetime


class TicketCreate(BaseModel):
    event_id: str
    ticket_type_id: str
    ticket_type_name: str
    attendee_id: str
    status: TicketStatus = "pending_payment"
    seed: str
    master_key_id: str
    payment_id: str | None = None
    price_cents: int = 0


class TicketUpdate(BaseModel):
    status: TicketStatus | None = None
    checked_in_at: datetime | None = None
    payment_id: str | None = None


class TicketOut(BaseModel):
    id: str
    event_id: str
    ticket_type_id: str
    ticket_type_name: str
    attendee_id: str
    status: TicketStatus
    seed: str
    master_key_id: str
    payment_id: str | None = None
    price_cents: int = 0
    issued_at: datetime
    checked_in_at: datetime | None = None


class CodeSnapshotCreate(BaseModel):
    ticket_id: str
    code: str
    purpose: SnapshotPurpose = "download"


class CodeSnapshotOut(BaseModel):
    id: str
    ticket_id: str
    code: str
    purpose: SnapshotPurpose
    created_at: datetime


class PaymentCreate(BaseModel):
    m_payment_id: str
    event_id: str
    user_id: str
    amount_cents: int
    status: PaymentStatus = "pending"
    ticket_drafts: list[dict[str, Any]] = Field(default_factory=list)
    pf_payment_id: str | None = None


class PaymentUpdate(BaseModel):
    status: PaymentStatus | None = None
    pf_payment_id: str | None = None
    ticket_ids: list[str] | None = None


class PaymentOut(BaseModel):
    id: str
    m_payment_id: str
    event_id: str
    user_id: str
    amount_cents: int
    status: PaymentStatus
    ticket_drafts: list[dict[str, Any]] = Field(default_factory=list)
    pf_payment_id: str | None = None
    ticket_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class EventSecretCreate(BaseModel):
    event_id: str
    master_key: str  # hex / base64, server only plz


class EventSecretOut(BaseModel):
    id: str
    event_id: str
    master_key: str
    created_at: datetime


class ReserveCapacityRequest(BaseModel):
    quantity: int = Field(ge=1)


class CheckInRequest(BaseModel):
    checked_in_at: datetime | None = None
