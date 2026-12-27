"""Persistent user-isolated conversation and preference memory."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Session

from backend.database import Base, engine
from backend.guardrails import redact_sensitive_data
from backend.models import User, UserPreference


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(String(100), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    message = Column(Text, nullable=False)
    preferences = Column(JSON, nullable=False)
    response = Column(JSON, nullable=True)
    tool_events = Column(JSON, nullable=True, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


def initialize_conversation_memory() -> None:
    Base.metadata.create_all(
        bind=engine,
        tables=[ConversationMessage.__table__, UserPreference.__table__],
    )


def get_previous_preferences(
    db: Session,
    conversation_id: str,
    user_id: str | None = None,
) -> dict[str, Any]:
    query = db.query(ConversationMessage).filter(
        ConversationMessage.conversation_id == conversation_id
    )
    if user_id is not None:
        query = query.filter(ConversationMessage.user_id == user_id)
    else:
        query = query.filter(ConversationMessage.user_id.is_(None))

    previous = query.order_by(ConversationMessage.id.desc()).first()
    if previous and isinstance(previous.preferences, dict):
        return dict(previous.preferences)
    return {}


def get_recent_messages(
    db: Session,
    conversation_id: str,
    user_id: str | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    query = db.query(ConversationMessage).filter(
        ConversationMessage.conversation_id == conversation_id
    )
    if user_id is not None:
        query = query.filter(ConversationMessage.user_id == user_id)
    else:
        query = query.filter(ConversationMessage.user_id.is_(None))

    rows = (
        query.order_by(ConversationMessage.id.desc())
        .limit(max(1, min(limit, 30)))
        .all()
    )
    rows.reverse()
    return [
        {
            "id": r.id,
            "message": r.message,
            "preferences": r.preferences,
            "response": r.response,
            "tool_events": r.tool_events or [],
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


def save_conversation(
    db: Session,
    conversation_id: str,
    message: str,
    preferences: dict[str, Any],
    response: dict[str, Any] | None,
    user_id: str | None = None,
    tool_events: list[dict[str, Any]] | None = None,
) -> ConversationMessage:
    safe_response = redact_sensitive_data(response) if response is not None else None
    safe_events = redact_sensitive_data(tool_events or [])
    record = ConversationMessage(
        conversation_id=conversation_id,
        user_id=user_id,
        message=message,
        preferences=preferences or {},
        response=safe_response,
        tool_events=safe_events,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_user_memory(db: Session, user: User) -> dict[str, Any]:
    """Return user-scoped preference memory combined with read-only safety profile."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if pref is None:
        return {
            "user_id": user.id,
            "diet": user.diet,
            "allergens": user.allergens or [],
            "city": user.city,
            "budget": user.budget,
            "delivery_address": user.delivery_address,
            "favourite_cuisines": [],
            "preferred_restaurants": [],
            "spice_preference": None,
            "min_spice": None,
            "preferred_budget": user.budget,
            "default_delivery_address": user.delivery_address,
            "recent_orders_summary": [],
            "notes": {},
        }

    return {
        "user_id": user.id,
        "diet": user.diet,
        "allergens": user.allergens or [],
        "city": user.city,
        "budget": user.budget,
        "delivery_address": pref.default_delivery_address or user.delivery_address,
        "favourite_cuisines": pref.favourite_cuisines or [],
        "preferred_restaurants": pref.preferred_restaurants or [],
        "spice_preference": pref.spice_preference,
        "min_spice": pref.min_spice,
        "preferred_budget": pref.preferred_budget if pref.preferred_budget is not None else user.budget,
        "default_delivery_address": pref.default_delivery_address or user.delivery_address,
        "recent_orders_summary": pref.recent_orders_summary or [],
        "notes": pref.notes or {},
        "updated_at": pref.updated_at.isoformat() if pref.updated_at else None,
    }


def update_user_memory(
    db: Session,
    user: User,
    *,
    favourite_cuisines: list[str] | None = None,
    preferred_restaurants: list[str] | None = None,
    spice_preference: str | None = None,
    min_spice: int | None = None,
    preferred_budget: float | None = None,
    default_delivery_address: str | None = None,
    add_recent_order: dict[str, Any] | None = None,
    notes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Persist non-safety preference memory for an authenticated user.
    Never modifies user.diet or user.allergens automatically!
    """
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if pref is None:
        pref = UserPreference(
            user_id=user.id,
            favourite_cuisines=[],
            preferred_restaurants=[],
            recent_orders_summary=[],
            notes={},
        )
        db.add(pref)
        db.flush()

    if favourite_cuisines is not None:
        existing = list(pref.favourite_cuisines or [])
        merged = []
        for item in favourite_cuisines + existing:
            clean = str(item).strip().title()
            if clean and clean not in merged:
                merged.append(clean)
        pref.favourite_cuisines = merged[:10]

    if preferred_restaurants is not None:
        existing = list(pref.preferred_restaurants or [])
        merged = []
        for item in preferred_restaurants + existing:
            clean = str(item).strip()
            if clean and clean not in merged:
                merged.append(clean)
        pref.preferred_restaurants = merged[:10]

    if spice_preference is not None:
        pref.spice_preference = str(spice_preference).strip().lower()[:30]

    if min_spice is not None and 0 <= int(min_spice) <= 5:
        pref.min_spice = int(min_spice)

    if preferred_budget is not None and float(preferred_budget) > 0:
        pref.preferred_budget = float(preferred_budget)

    if default_delivery_address is not None and len(default_delivery_address.strip()) >= 5:
        pref.default_delivery_address = default_delivery_address.strip()[:500]
        user.delivery_address = default_delivery_address.strip()[:500]

    if add_recent_order:
        recent = list(pref.recent_orders_summary or [])
        recent.insert(0, add_recent_order)
        pref.recent_orders_summary = recent[:10]

    if notes is not None:
        merged_notes = dict(pref.notes or {})
        merged_notes.update(notes)
        pref.notes = merged_notes

    pref.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(pref)
    return get_user_memory(db, user)
