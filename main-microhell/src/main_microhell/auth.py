from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr

from main_microhell.config import jwt_algo, jwt_expire_hours, jwt_secret

security = HTTPBearer(auto_error=False)
Role = Literal["organiser", "attendee"]


class TokenUser(BaseModel):
    id: str
    email: EmailStr
    role: Role
    org_id: str | None = None
    name: str | None = None


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def make_token(user: dict[str, Any]) -> str:
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "org_id": user.get("org_id"),
        "name": user.get("name"),
        "exp": datetime.now(timezone.utc) + timedelta(hours=jwt_expire_hours()),
    }
    return jwt.encode(payload, jwt_secret(), algorithm=jwt_algo())


def decode_token(token: str) -> TokenUser:
    try:
        data = jwt.decode(token, jwt_secret(), algorithms=[jwt_algo()])
        return TokenUser(
            id=data["sub"],
            email=data["email"],
            role=data["role"],
            org_id=data.get("org_id"),
            name=data.get("name"),
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc


async def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(security),
) -> TokenUser:
    if not creds:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return decode_token(creds.credentials)


async def optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(security),
) -> TokenUser | None:
    if not creds:
        return None
    return decode_token(creds.credentials)


def require_organiser(user: TokenUser = Depends(current_user)) -> TokenUser:
    if user.role != "organiser":
        raise HTTPException(status_code=403, detail="Organiser role required")
    return user
