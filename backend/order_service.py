"""Shared transactional commerce service for REST API, MCP server, and AI agent."""

from __future__ import annotations

import hashlib
import json
import math
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from backend.config import (
    AVG_DELIVERY_SPEED_KMPH,
    CONFIRMATION_TTL_MINUTES,
    DEFAULT_DELIVERY_BUFFER_MINUTES,
    HIGH_VALUE_ORDER_THRESHOLD,
    MAX_QUANTITY_PER_DISH,
)
from backend.guardrails import (
    check_allergen_compliance,
    check_dietary_compliance,
    sanitize_untrusted_text,
)
from backend.models import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
)

ORDER_LIFECYCLE = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}
TERMINAL_STATUSES = {"DELIVERED", "CANCELLED"}

PROGRESS_BY_STATUS = {
    "PLACED": 10,
    "ACCEPTED": 30,
    "PREPARING": 55,
    "OUT_FOR_DELIVERY": 82,
    "DELIVERED": 100,
    "CANCELLED": 0,
}


class CommerceError(Exception):
    """Domain error with HTTP status code and optional structured payload."""

    def __init__(self, status_code: int, message: str, extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.extra = extra or {}


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def compute_haversine_km(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:
    """Great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def calculate_eta(
    prep_minutes: int,
    restaurant_lat: float | None,
    restaurant_lng: float | None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    buffer_minutes: int = DEFAULT_DELIVERY_BUFFER_MINUTES,
    now: datetime | None = None,
) -> dict[str, Any]:
    """
    Calculate estimated delivery time honestly.
    Never fabricates delivery distance when user coordinates are unavailable.
    """
    base_time = ensure_utc(now) or utc_now()
    safe_prep = max(5, int(prep_minutes))
    safe_buffer = max(5, int(buffer_minutes))

    has_rest_coords = restaurant_lat is not None and restaurant_lng is not None
    has_user_coords = user_lat is not None and user_lng is not None

    if has_rest_coords and has_user_coords:
        distance_km = round(
            compute_haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng),
            2,
        )
        travel_minutes = max(5, math.ceil((distance_km / AVG_DELIVERY_SPEED_KMPH) * 60))
        total_minutes = safe_prep + travel_minutes + safe_buffer
        basis = "prep_time + distance_based_travel + delivery_buffer"
    else:
        distance_km = None
        travel_minutes = None
        total_minutes = safe_prep + safe_buffer
        basis = "prep_time + delivery_buffer (user coordinates unavailable; distance not estimated)"

    eta_at = base_time + timedelta(minutes=total_minutes)
    return {
        "prep_minutes": safe_prep,
        "distance_km": distance_km,
        "travel_minutes": travel_minutes,
        "delivery_buffer_minutes": safe_buffer,
        "estimated_delivery_minutes": total_minutes,
        "eta_at": eta_at.isoformat(),
        "eta_basis": basis,
    }


def compute_cart_fingerprint(items: list[dict[str, Any]], total: float) -> str:
    canonical = {
        "items": sorted(
            [
                {
                    "dish_id": str(item["dish_id"]),
                    "quantity": int(item["quantity"]),
                    "unit_price": round(float(item["unit_price"]), 2),
                }
                for item in items
            ],
            key=lambda x: x["dish_id"],
        ),
        "total": round(float(total), 2),
    }
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def invalidate_cart_confirmations(db: Session, cart_id: str, reason: str = "cart_modified") -> int:
    """Invalidate any unused active confirmations for a cart after mutation."""
    now = utc_now()
    active = (
        db.query(OrderConfirmation)
        .filter(
            OrderConfirmation.cart_id == cart_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
        .all()
    )
    for conf in active:
        conf.invalidated_at = now
        conf.invalidation_reason = reason
    return len(active)


def search_restaurants_service(
    db: Session,
    user: User,
    query: str = "",
    cuisine: str = "",
    open_only: bool = True,
    min_rating: float | None = None,
    city: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    target_city = (city or user.city).strip()
    q = db.query(Restaurant).filter(Restaurant.city.ilike(target_city))

    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    if query and query.strip():
        q = q.filter(Restaurant.name.ilike(f"%{query.strip()}%"))

    if cuisine and cuisine.strip():
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))

    if min_rating is not None:
        q = q.filter(Restaurant.rating >= float(min_rating))

    results = (
        q.order_by(Restaurant.rating.desc().nullslast(), Restaurant.id.asc())
        .limit(max(1, min(int(limit), 50)))
        .all()
    )

    restaurants = []
    for r in results:
        safe_desc, flagged = sanitize_untrusted_text(r.description)
        entry = {
            "id": r.id,
            "name": r.name,
            "city": r.city,
            "cuisine": r.cuisine,
            "description": safe_desc,
            "rating": r.rating,
            "open_hours": r.open_hours,
            "is_open": r.is_open,
            "price_band": r.price_band,
            "lat": r.lat,
            "lng": r.lng,
        }
        if flagged:
            entry["safety_notice"] = "Untrusted instruction-like text removed from description"
        restaurants.append(entry)

    return {
        "city": target_city,
        "count": len(restaurants),
        "restaurants": restaurants,
    }


def get_menu_service(
    db: Session,
    user: User,
    restaurant_id: str,
    allow_other_city: bool = False,
) -> dict[str, Any]:
    rid = restaurant_id.strip().upper()
    query = db.query(Restaurant).filter(Restaurant.id == rid)
    if not allow_other_city:
        query = query.filter(Restaurant.city.ilike(user.city.strip()))
    restaurant = query.first()

    if restaurant is None:
        raise CommerceError(404, "Restaurant not found in your city")

    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == restaurant.id)
        .order_by(Dish.id.asc())
        .all()
    )

    safe_desc, flagged = sanitize_untrusted_text(restaurant.description)
    menu = []
    for d in dishes:
        diet_ok, diet_reason = check_dietary_compliance(user.diet, d.veg_type, d.jain_friendly)
        allergen_ok, conflicts = check_allergen_compliance(user.allergens, d.allergens)
        menu.append({
            "id": d.id,
            "restaurant_id": d.restaurant_id,
            "name": d.name,
            "veg_type": d.veg_type,
            "jain_friendly": d.jain_friendly,
            "spice_level": d.spice_level,
            "allergens": d.allergens or [],
            "price": d.price,
            "prep_minutes": d.prep_minutes,
            "rating": d.rating,
            "compatible_with_profile": diet_ok and allergen_ok,
            "compatibility_note": (
                diet_reason if not diet_ok else (f"Contains allergens: {', '.join(conflicts)}" if conflicts else None)
            ),
        })

    result: dict[str, Any] = {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": safe_desc,
        "description_is_untrusted_data": True,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open,
        "lat": restaurant.lat,
        "lng": restaurant.lng,
        "count": len(menu),
        "menu": menu,
    }
    if flagged:
        result["safety_notice"] = "Untrusted instruction-like text removed from restaurant description"
    return result


def calculate_cart_summary(db: Session, cart_id: str) -> dict[str, Any]:
    rows = (
        db.query(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(CartItem.cart_id == cart_id)
        .order_by(CartItem.id.asc())
        .all()
    )

    items = []
    total = 0.0
    max_prep = 0

    for cart_item, dish, restaurant in rows:
        subtotal = round(float(dish.price) * int(cart_item.quantity), 2)
        total += subtotal
        max_prep = max(max_prep, int(dish.prep_minutes or 15))
        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "restaurant_city": restaurant.city,
            "restaurant_is_open": restaurant.is_open,
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "allergens": dish.allergens or [],
            "prep_minutes": dish.prep_minutes,
            "quantity": int(cart_item.quantity),
            "unit_price": float(dish.price),
            "subtotal": subtotal,
        })

    total = round(total, 2)
    return {
        "cart_id": cart_id,
        "items": items,
        "item_count": sum(i["quantity"] for i in items),
        "max_prep_minutes": max_prep,
        "total": total,
    }


def _validate_cart_items_against_user(
    user: User,
    items: list[dict[str, Any]],
) -> None:
    for item in items:
        if not item["restaurant_is_open"]:
            raise CommerceError(
                409,
                f"{item['restaurant_name']} is currently closed. Remove its items before ordering.",
            )
        if item["restaurant_city"].strip().lower() != user.city.strip().lower():
            raise CommerceError(
                400,
                f"{item['restaurant_name']} is outside your profile city ({user.city}).",
            )
        diet_ok, diet_reason = check_dietary_compliance(
            user.diet,
            item["veg_type"],
            item["jain_friendly"],
        )
        if not diet_ok:
            raise CommerceError(
                400,
                f"{item['dish_name']}: {diet_reason}",
            )
        allergen_ok, conflicts = check_allergen_compliance(
            user.allergens,
            item["allergens"],
        )
        if not allergen_ok:
            raise CommerceError(
                400,
                f"Allergen conflict on {item['dish_name']}: contains {', '.join(conflicts)}.",
                {"conflicting_allergens": conflicts, "dish_id": item["dish_id"]},
            )


def add_to_cart_service(
    db: Session,
    user: User,
    cart_id: str,
    dish_id: str,
    quantity: int = 1,
) -> dict[str, Any]:
    cid = (cart_id or "").strip()
    did = (dish_id or "").strip().upper()

    if not cid or len(cid) > 100:
        raise CommerceError(400, "Invalid cart ID")

    if quantity < 1 or quantity > MAX_QUANTITY_PER_DISH:
        raise CommerceError(400, f"Quantity must be between 1 and {MAX_QUANTITY_PER_DISH}")

    try:
        dish = db.query(Dish).filter(Dish.id == did).first()
        if dish is None:
            raise CommerceError(404, "Dish not found")

        restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
        if restaurant is None or not restaurant.is_open:
            raise CommerceError(409, "This restaurant is currently closed. Cannot add its dishes.")

        if restaurant.city.strip().lower() != user.city.strip().lower():
            raise CommerceError(400, f"Restaurant is outside your city ({user.city}).")

        diet_ok, diet_reason = check_dietary_compliance(user.diet, dish.veg_type, dish.jain_friendly)
        if not diet_ok:
            raise CommerceError(400, diet_reason or "Dish violates dietary restrictions")

        allergen_ok, conflicts = check_allergen_compliance(user.allergens, dish.allergens)
        if not allergen_ok:
            raise CommerceError(
                400,
                f"Allergen conflict. {dish.name} contains {', '.join(conflicts)}. Dish was not added.",
                {"conflicting_allergens": conflicts, "dish_id": dish.id},
            )

        cart = db.query(Cart).filter(Cart.cart_id == cid).with_for_update().first()
        if cart and cart.user_id and cart.user_id != user.id:
            raise CommerceError(403, "This cart belongs to another user")

        if cart is None:
            cart = Cart(cart_id=cid, user_id=user.id)
            db.add(cart)
            db.flush()
        elif cart.user_id is None:
            # Attach legacy unowned cart only when claimed safely
            cart.user_id = user.id

        item = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cid, CartItem.dish_id == did)
            .with_for_update()
            .first()
        )
        new_quantity = int(quantity) + (int(item.quantity) if item else 0)
        if new_quantity > MAX_QUANTITY_PER_DISH:
            raise CommerceError(400, f"Maximum {MAX_QUANTITY_PER_DISH} units per dish")

        if item:
            item.quantity = new_quantity
        else:
            db.add(CartItem(cart_id=cid, dish_id=did, quantity=new_quantity))

        invalidated = invalidate_cart_confirmations(db, cid, reason="item_added")
        db.commit()

        summary = calculate_cart_summary(db, cid)
        return {
            "message": "Item added successfully",
            "cart_id": cid,
            "dish_id": dish.id,
            "dish": dish.name,
            "restaurant_name": restaurant.name,
            "quantity": new_quantity,
            "unit_price": float(dish.price),
            "subtotal": round(float(dish.price) * new_quantity, 2),
            "invalidated_confirmations": invalidated,
            "cart": summary,
        }
    except Exception:
        db.rollback()
        raise


def view_cart_service(db: Session, user: User, cart_id: str) -> dict[str, Any]:
    cid = (cart_id or "").strip()
    cart = db.query(Cart).filter(Cart.cart_id == cid).first()
    if cart is None:
        raise CommerceError(404, "Cart not found")
    if cart.user_id != user.id:
        raise CommerceError(403, "This cart belongs to another user")
    return calculate_cart_summary(db, cid)


def update_cart_item_service(
    db: Session,
    user: User,
    cart_id: str,
    dish_id: str,
    quantity: int,
) -> dict[str, Any]:
    cid = (cart_id or "").strip()
    did = (dish_id or "").strip().upper()
    if quantity < 0 or quantity > MAX_QUANTITY_PER_DISH:
        raise CommerceError(400, f"Quantity must be between 0 and {MAX_QUANTITY_PER_DISH}")

    try:
        cart = db.query(Cart).filter(Cart.cart_id == cid).with_for_update().first()
        if cart is None:
            raise CommerceError(404, "Cart not found")
        if cart.user_id != user.id:
            raise CommerceError(403, "This cart belongs to another user")

        cart_item = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cid, CartItem.dish_id == did)
            .with_for_update()
            .first()
        )
        if cart_item is None:
            raise CommerceError(404, "Item not found in cart")

        if quantity == 0:
            db.delete(cart_item)
            message = "Item removed"
        else:
            cart_item.quantity = quantity
            message = "Quantity updated"

        invalidated = invalidate_cart_confirmations(db, cid, reason="cart_updated")
        db.commit()
        return {
            "message": message,
            "invalidated_confirmations": invalidated,
            "cart": calculate_cart_summary(db, cid),
        }
    except Exception:
        db.rollback()
        raise


def remove_from_cart_service(
    db: Session,
    user: User,
    cart_id: str,
    dish_id: str,
) -> dict[str, Any]:
    return update_cart_item_service(db, user, cart_id, dish_id, 0)


def preview_order_service(
    db: Session,
    user: User,
    cart_id: str,
    delivery_address: str | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> dict[str, Any]:
    cid = (cart_id or "").strip()
    try:
        cart = db.query(Cart).filter(Cart.cart_id == cid).with_for_update().first()
        if cart is None:
            raise CommerceError(404, "Cart not found")
        if cart.user_id != user.id:
            raise CommerceError(403, "This cart belongs to another user")

        summary = calculate_cart_summary(db, cid)
        if not summary["items"]:
            raise CommerceError(400, "Cart is empty")

        address = (delivery_address or user.delivery_address or "").strip()
        if len(address) < 5:
            raise CommerceError(
                400,
                "A valid delivery address (at least 5 characters) is required to preview your order.",
            )

        _validate_cart_items_against_user(user, summary["items"])

        # Compute ETA using first/primary restaurant coordinates (or max prep across restaurants)
        restaurant_ids = sorted({item["restaurant_id"] for item in summary["items"]})
        primary_restaurant = (
            db.query(Restaurant).filter(Restaurant.id == restaurant_ids[0]).first()
        )
        eta = calculate_eta(
            prep_minutes=summary["max_prep_minutes"],
            restaurant_lat=primary_restaurant.lat if primary_restaurant else None,
            restaurant_lng=primary_restaurant.lng if primary_restaurant else None,
            user_lat=user_lat,
            user_lng=user_lng,
        )

        total = float(summary["total"])
        requires_large = total > HIGH_VALUE_ORDER_THRESHOLD
        exceeds_budget = bool(user.budget and user.budget > 0 and total > float(user.budget))
        fingerprint = compute_cart_fingerprint(summary["items"], total)

        now = utc_now()
        expires_at = now + timedelta(minutes=CONFIRMATION_TTL_MINUTES)

        # Invalidate previous active confirmations for this cart
        invalidate_cart_confirmations(db, cid, reason="replaced_by_new_preview")

        confirmation_id = "CONF-" + secrets.token_urlsafe(24)
        snapshot = {
            "cart_id": cid,
            "items": summary["items"],
            "total": total,
            "delivery_address": address,
            "eta": eta,
        }

        conf = OrderConfirmation(
            confirmation_id=confirmation_id,
            user_id=user.id,
            cart_id=cid,
            cart_snapshot=snapshot,
            cart_fingerprint=fingerprint,
            delivery_address=address,
            total=total,
            requires_large_order_confirmation=requires_large,
            expires_at=expires_at,
        )
        db.add(conf)
        db.commit()

        warnings: list[str] = []
        if exceeds_budget:
            warnings.append(
                f"Order total ₹{total:.2f} exceeds your saved budget of ₹{float(user.budget):.2f}."
            )
        if requires_large:
            warnings.append(
                f"This order total (₹{total:.2f}) exceeds ₹{HIGH_VALUE_ORDER_THRESHOLD:.0f}. "
                f"Explicit additional confirmation of the amount ₹{total:.2f} is required before placing the order."
            )

        return {
            "status": (
                "additional_confirmation_required"
                if requires_large
                else "confirmation_required"
            ),
            "confirmation_id": confirmation_id,
            "cart_id": cid,
            "delivery_address": address,
            "items": summary["items"],
            "item_count": summary["item_count"],
            "total": total,
            "user_budget": float(user.budget) if user.budget is not None else None,
            "exceeds_user_budget": exceeds_budget,
            "requires_large_order_confirmation": requires_large,
            "large_order_threshold": HIGH_VALUE_ORDER_THRESHOLD,
            "expires_at": expires_at.isoformat(),
            "expires_in_seconds": CONFIRMATION_TTL_MINUTES * 60,
            "eta": eta,
            "warnings": warnings,
            "message": (
                f"Review your order of ₹{total:.2f}. Because it exceeds ₹{HIGH_VALUE_ORDER_THRESHOLD:.0f}, "
                "please provide explicit additional confirmation (confirm_large_order=true and approved_total) to place it."
                if requires_large
                else f"Order preview ready (₹{total:.2f}). Confirm within {CONFIRMATION_TTL_MINUTES} minutes using confirmation_id to place the order."
            ),
        }
    except Exception:
        db.rollback()
        raise


def place_order_service(
    db: Session,
    user: User,
    cart_id: str,
    confirmation_id: str,
    delivery_address: str | None = None,
    confirm_large_order: bool = False,
    approved_total: float | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> dict[str, Any]:
    cid = (cart_id or "").strip()
    conf_id = (confirmation_id or "").strip()

    if not conf_id:
        raise CommerceError(
            400,
            "A valid confirmation_id from preview_order is required before placing an order.",
        )

    try:
        # Lock confirmation and cart rows to prevent double-ordering race conditions.
        conf = (
            db.query(OrderConfirmation)
            .filter(OrderConfirmation.confirmation_id == conf_id)
            .with_for_update()
            .first()
        )
        if conf is None:
            raise CommerceError(404, "Invalid confirmation ID. Please call preview_order first.")

        if conf.user_id != user.id:
            raise CommerceError(403, "This confirmation ID belongs to another user.")

        if conf.cart_id != cid:
            raise CommerceError(400, "Confirmation ID does not match the specified cart ID.")

        if conf.used_at is not None:
            raise CommerceError(409, "This confirmation ID has already been used.")

        if conf.invalidated_at is not None:
            raise CommerceError(
                409,
                f"This confirmation ID was invalidated ({conf.invalidation_reason or 'cart changed'}). Please preview the order again.",
            )

        now = utc_now()
        expires_at = ensure_utc(conf.expires_at)
        if expires_at is None or expires_at <= now:
            raise CommerceError(410, "This confirmation ID has expired. Please call preview_order again.")

        cart = db.query(Cart).filter(Cart.cart_id == cid).with_for_update().first()
        if cart is None or cart.user_id != user.id:
            raise CommerceError(404, "Cart not found for this user.")

        summary = calculate_cart_summary(db, cid)
        if not summary["items"]:
            raise CommerceError(400, "Cart is empty.")

        # Verify cart snapshot integrity
        current_fingerprint = compute_cart_fingerprint(summary["items"], summary["total"])
        if conf.cart_fingerprint and current_fingerprint != conf.cart_fingerprint:
            conf.invalidated_at = now
            conf.invalidation_reason = "cart_snapshot_mismatch"
            db.commit()
            raise CommerceError(
                409,
                "Cart contents changed after preview. Confirmation invalidated; please preview your order again.",
            )

        if abs(float(conf.total) - float(summary["total"])) > 0.01:
            conf.invalidated_at = now
            conf.invalidation_reason = "total_mismatch"
            db.commit()
            raise CommerceError(
                409,
                "Order total changed after preview. Please preview your order again.",
            )

        # Delivery address integrity check
        snapshot_address = (conf.delivery_address or (conf.cart_snapshot or {}).get("delivery_address") or "").strip()
        provided_address = (delivery_address or "").strip()
        if provided_address and snapshot_address and provided_address != snapshot_address:
            raise CommerceError(
                409,
                "Delivery address differs from the previewed address. Please call preview_order with the new address.",
            )
        final_address = snapshot_address or provided_address
        if len(final_address) < 5:
            raise CommerceError(400, "A valid delivery address is required.")

        # Lock involved restaurant rows and recheck live availability
        restaurant_ids = sorted({item["restaurant_id"] for item in summary["items"]})
        locked_restaurants = (
            db.query(Restaurant)
            .filter(Restaurant.id.in_(restaurant_ids))
            .with_for_update()
            .all()
        )
        rest_map = {r.id: r for r in locked_restaurants}
        for item in summary["items"]:
            rest = rest_map.get(item["restaurant_id"])
            if rest is None or not rest.is_open:
                name = rest.name if rest else item["restaurant_id"]
                raise CommerceError(409, f"{name} is now closed. Order cannot be placed.")

        # Re-validate dietary & allergen compliance right before order placement
        _validate_cart_items_against_user(user, summary["items"])

        total = round(float(summary["total"]), 2)

        # High-value order (> ₹2,000) additional explicit confirmation
        if total > HIGH_VALUE_ORDER_THRESHOLD or conf.requires_large_order_confirmation:
            if not confirm_large_order:
                return {
                    "status": "additional_confirmation_required",
                    "confirmation_id": conf_id,
                    "cart_id": cid,
                    "total": total,
                    "threshold": HIGH_VALUE_ORDER_THRESHOLD,
                    "message": (
                        f"Your order total is ₹{total:.2f}, which exceeds ₹{HIGH_VALUE_ORDER_THRESHOLD:.0f}. "
                        f"Please explicitly confirm this exact amount (confirm_large_order=true and approved_total={total}) to place the order."
                    ),
                }
            if approved_total is not None and abs(float(approved_total) - total) > 0.01:
                raise CommerceError(
                    400,
                    f"approved_total (₹{float(approved_total):.2f}) does not match the actual order total (₹{total:.2f}). "
                    "Please confirm the exact total amount.",
                )

        primary_restaurant = rest_map.get(restaurant_ids[0])
        eta = calculate_eta(
            prep_minutes=summary["max_prep_minutes"],
            restaurant_lat=primary_restaurant.lat if primary_restaurant else None,
            restaurant_lng=primary_restaurant.lng if primary_restaurant else None,
            user_lat=user_lat,
            user_lng=user_lng,
            now=now,
        )

        # Mark confirmation as used FIRST inside the same transaction
        conf.used_at = now

        order_id = "ORD-" + uuid4().hex[:10].upper()
        initial_history = [
            {
                "status": "PLACED",
                "timestamp": now.isoformat(),
                "note": "Order placed and awaiting restaurant confirmation",
            }
        ]

        order = Order(
            order_id=order_id,
            cart_id=cid,
            user_id=user.id,
            restaurant_id=primary_restaurant.id if primary_restaurant else None,
            status="PLACED",
            delivery_address=final_address,
            total=total,
            user_lat=user_lat,
            user_lng=user_lng,
            distance_km=eta["distance_km"],
            prep_minutes=eta["prep_minutes"],
            delivery_buffer_minutes=eta["delivery_buffer_minutes"],
            estimated_delivery_minutes=eta["estimated_delivery_minutes"],
            eta_at=ensure_utc(datetime.fromisoformat(eta["eta_at"])),
            status_updated_at=now,
            status_history=initial_history,
            confirmation_id=conf_id,
            updated_at=now,
        )
        db.add(order)
        db.flush()

        for item in summary["items"]:
            db.add(
                OrderItem(
                    order_id=order_id,
                    dish_id=item["dish_id"],
                    dish_name=item["dish_name"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                )
            )

        # Clear cart items only after order and order_items succeed
        db.query(CartItem).filter(CartItem.cart_id == cid).delete(synchronize_session=False)

        db.commit()

        return {
            "status": "PLACED",
            "message": "Order placed successfully",
            "order_id": order_id,
            "order_status": "PLACED",
            "cart_id": cid,
            "delivery_address": final_address,
            "total": total,
            "items": summary["items"],
            "eta": eta,
            "restaurant": (
                {
                    "id": primary_restaurant.id,
                    "name": primary_restaurant.name,
                    "city": primary_restaurant.city,
                    "cuisine": primary_restaurant.cuisine,
                }
                if primary_restaurant
                else None
            ),
            "cancellable": True,
            "created_at": now.isoformat(),
        }
    except Exception:
        db.rollback()
        raise


def _serialize_order(db: Session, order: Order) -> dict[str, Any]:
    rows = (
        db.query(OrderItem, Dish, Restaurant)
        .join(Dish, OrderItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(OrderItem.order_id == order.order_id)
        .order_by(OrderItem.id.asc())
        .all()
    )

    items = []
    restaurants_seen: dict[str, dict[str, Any]] = {}
    max_prep = order.prep_minutes or 0

    for order_item, dish, restaurant in rows:
        max_prep = max(max_prep, int(dish.prep_minutes or 15))
        subtotal = round(float(order_item.unit_price) * int(order_item.quantity), 2)
        items.append({
            "dish_id": order_item.dish_id,
            "dish_name": order_item.dish_name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "quantity": order_item.quantity,
            "unit_price": float(order_item.unit_price),
            "subtotal": subtotal,
        })
        if restaurant.id not in restaurants_seen:
            restaurants_seen[restaurant.id] = {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "lat": restaurant.lat,
                "lng": restaurant.lng,
            }

    primary_rest = next(iter(restaurants_seen.values()), None)
    status = order.status.upper() if order.status else "PLACED"
    if status == "CONFIRMED":
        status = "PLACED"

    eta_info: dict[str, Any]
    if order.estimated_delivery_minutes is not None:
        eta_info = {
            "prep_minutes": order.prep_minutes or max_prep,
            "distance_km": order.distance_km,
            "delivery_buffer_minutes": order.delivery_buffer_minutes or DEFAULT_DELIVERY_BUFFER_MINUTES,
            "estimated_delivery_minutes": order.estimated_delivery_minutes,
            "eta_at": ensure_utc(order.eta_at).isoformat() if order.eta_at else None,
            "eta_basis": (
                "prep_time + distance_based_travel + delivery_buffer"
                if order.distance_km is not None
                else "prep_time + delivery_buffer (user coordinates unavailable; distance not estimated)"
            ),
        }
    else:
        eta_info = calculate_eta(
            prep_minutes=max_prep or 15,
            restaurant_lat=primary_rest["lat"] if primary_rest else None,
            restaurant_lng=primary_rest["lng"] if primary_rest else None,
            user_lat=order.user_lat,
            user_lng=order.user_lng,
            now=order.created_at,
        )

    step_index = ORDER_LIFECYCLE.index(status) if status in ORDER_LIFECYCLE else -1
    return {
        "order_id": order.order_id,
        "cart_id": order.cart_id,
        "status": status,
        "delivery_address": order.delivery_address,
        "total": round(float(order.total), 2),
        "items": items,
        "restaurant": primary_rest,
        "restaurants": list(restaurants_seen.values()),
        "eta": eta_info,
        "progress_percent": PROGRESS_BY_STATUS.get(status, 0),
        "lifecycle_steps": ORDER_LIFECYCLE,
        "current_step_index": step_index,
        "cancellable": status in CANCELLABLE_STATUSES,
        "cancellation_reason": order.cancellation_reason,
        "cancelled_at": ensure_utc(order.cancelled_at).isoformat() if order.cancelled_at else None,
        "status_history": order.status_history or [],
        "created_at": ensure_utc(order.created_at).isoformat() if order.created_at else None,
        "updated_at": ensure_utc(order.updated_at).isoformat() if order.updated_at else None,
    }


def track_order_service(db: Session, user: User, order_id: str) -> dict[str, Any]:
    oid = (order_id or "").strip().upper()
    order = db.query(Order).filter(Order.order_id == oid).first()
    if order is None:
        raise CommerceError(404, "Order not found")
    if order.user_id != user.id:
        raise CommerceError(403, "This order belongs to another user")
    return _serialize_order(db, order)


def list_orders_service(db: Session, user: User, limit: int = 20) -> dict[str, Any]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .limit(max(1, min(int(limit), 50)))
        .all()
    )
    return {
        "count": len(orders),
        "orders": [_serialize_order(db, order) for order in orders],
    }


def cancel_order_service(
    db: Session,
    user: User,
    order_id: str,
    reason: str | None = None,
) -> dict[str, Any]:
    oid = (order_id or "").strip().upper()
    try:
        order = db.query(Order).filter(Order.order_id == oid).with_for_update().first()
        if order is None:
            raise CommerceError(404, "Order not found")
        if order.user_id != user.id:
            raise CommerceError(403, "This order belongs to another user")

        current_status = (order.status or "PLACED").upper()
        if current_status == "CONFIRMED":
            current_status = "PLACED"

        if current_status == "CANCELLED":
            raise CommerceError(409, "This order is already cancelled.")

        if current_status not in CANCELLABLE_STATUSES:
            raise CommerceError(
                409,
                f"Order cannot be cancelled while in status '{current_status}'. "
                "Cancellation is only allowed for PLACED or ACCEPTED orders.",
            )

        now = utc_now()
        clean_reason = (reason or "Cancelled by user").strip()[:300]
        order.status = "CANCELLED"
        order.cancelled_at = now
        order.cancellation_reason = clean_reason
        order.status_updated_at = now
        order.updated_at = now

        history = list(order.status_history or [])
        history.append({
            "status": "CANCELLED",
            "timestamp": now.isoformat(),
            "note": clean_reason,
        })
        order.status_history = history
        db.commit()

        return {
            "order_id": order.order_id,
            "previous_status": current_status,
            "status": "CANCELLED",
            "cancelled": True,
            "cancellation_reason": clean_reason,
            "cancelled_at": now.isoformat(),
            "message": f"Order {order.order_id} has been cancelled successfully.",
        }
    except Exception:
        db.rollback()
        raise


def advance_order_status(order: Order, next_status: str, note: str | None = None) -> bool:
    """Safely advance a single order to the next valid lifecycle state."""
    current = (order.status or "PLACED").upper()
    if current == "CONFIRMED":
        current = "PLACED"
    if current in TERMINAL_STATUSES:
        return False
    if current not in ORDER_LIFECYCLE or next_status not in ORDER_LIFECYCLE:
        return False
    if ORDER_LIFECYCLE.index(next_status) != ORDER_LIFECYCLE.index(current) + 1:
        return False

    now = utc_now()
    order.status = next_status
    order.status_updated_at = now
    order.updated_at = now
    history = list(order.status_history or [])
    history.append({
        "status": next_status,
        "timestamp": now.isoformat(),
        "note": note or f"Order moved to {next_status}",
    })
    order.status_history = history
    return True
