from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.guardrails import normalize_allergen_list
from backend.models import EvalToken, User

router = APIRouter(tags=["Authentication"])
bearer = HTTPBearer(auto_error=False)


class EvalProfileRequest(BaseModel):
    diet: str = Field(pattern="^(veg|jain|eggetarian|nonveg)$")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=100)
    budget: float = Field(default=500, ge=0, le=200000)
    delivery_address: str | None = Field(default=None, max_length=500)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):
        return normalize_allergen_list(values)

    @field_validator("city")
    @classmethod
    def normalize_city(cls, value):
        return value.strip()


class ProfileUpdateRequest(BaseModel):
    diet: str | None = Field(default=None, pattern="^(veg|jain|eggetarian|nonveg)$")
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=2, max_length=100)
    budget: float | None = Field(default=None, ge=0, le=200000)
    delivery_address: str | None = Field(default=None, max_length=500)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):
        if values is None:
            return None
        return normalize_allergen_list(values)


def hash_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def serialize_user(user: User) -> dict:
    return {
        "user_id": user.id,
        "diet": user.diet,
        "allergens": user.allergens or [],
        "city": user.city,
        "budget": user.budget,
        "delivery_address": user.delivery_address,
    }


@router.post("/api/eval/token", status_code=201)
def create_eval_token(
    profile: EvalProfileRequest,
    db: Session = Depends(get_db),
):
    user_id = str(uuid4())
    raw_token = token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

    user = User(
        id=user_id,
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.budget,
        delivery_address=profile.delivery_address.strip() if profile.delivery_address else None,
    )

    token = EvalToken(
        token_hash=hash_token(raw_token),
        user_id=user_id,
        expires_at=expires_at,
    )
    db.add(user)
    db.flush()

    db.add(token)
    db.commit()

    return {
        "token": raw_token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "user_id": user_id,
        "profile": serialize_user(user),
    }


def _resolve_user_from_raw_token(raw_token: str, db: Session) -> User:
    token = (
        db.query(EvalToken)
        .filter(EvalToken.token_hash == hash_token(raw_token))
        .first()
    )

    if token is None:
        raise HTTPException(401, "Invalid token")

    expires_at = token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(401, "Token expired")

    user = db.query(User).filter(User.id == token.user_id).first()
    if user is None:
        raise HTTPException(401, "User not found")

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(401, "Bearer token required")
    return _resolve_user_from_raw_token(credentials.credentials, db)


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve authenticated user if bearer token is present; raise 401 if invalid."""
    if credentials is None:
        return None
    return _resolve_user_from_raw_token(credentials.credentials, db)


@router.get("/api/me")
def get_profile(user: User = Depends(get_current_user)):
    return serialize_user(user)


@router.patch("/api/me")
@router.put("/api/me")
def update_profile(
    updates: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explicitly update authenticated user profile (diet/allergens require explicit request)."""
    if updates.diet is not None:
        user.diet = updates.diet
    if updates.allergens is not None:
        user.allergens = updates.allergens
    if updates.city is not None:
        user.city = updates.city.strip()
    if updates.budget is not None:
        user.budget = updates.budget
    if updates.delivery_address is not None:
        user.delivery_address = updates.delivery_address.strip() or None

    db.commit()
    db.refresh(user)
    return {
        "message": "Profile updated",
        **serialize_user(user),
    }
