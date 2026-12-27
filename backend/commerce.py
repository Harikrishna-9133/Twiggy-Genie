from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import User
from backend.order_service import (
    CommerceError,
    add_to_cart_service,
    calculate_cart_summary,
    cancel_order_service,
    list_orders_service,
    place_order_service,
    preview_order_service,
    remove_from_cart_service,
    track_order_service,
    update_cart_item_service,
    view_cart_service,
)

router = APIRouter(prefix="/commerce", tags=["Commerce"])


class AddItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=20)


class PreviewOrderRequest(BaseModel):
    delivery_address: str | None = Field(default=None, max_length=500)
    user_lat: float | None = Field(default=None, ge=-90, le=90)
    user_lng: float | None = Field(default=None, ge=-180, le=180)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=5, max_length=64)
    delivery_address: str | None = Field(default=None, max_length=500)
    confirm_large_order: bool = False
    approved_total: float | None = Field(default=None, ge=0)
    user_lat: float | None = Field(default=None, ge=-90, le=90)
    user_lng: float | None = Field(default=None, ge=-180, le=180)


class CheckoutRequest(BaseModel):
    delivery_address: str = Field(min_length=5, max_length=500)
    confirm_order: bool = False
    confirmation_id: str | None = None
    confirm_large_order: bool = False
    approved_total: float | None = None
    user_lat: float | None = Field(default=None, ge=-90, le=90)
    user_lng: float | None = Field(default=None, ge=-180, le=180)


class CancelOrderRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


def _raise_http(err: CommerceError):
    detail = {"message": err.message, **err.extra} if err.extra else err.message
    raise HTTPException(status_code=err.status_code, detail=detail)


def calculate_cart(db: Session, cart_id: str):
    return calculate_cart_summary(db, cart_id)


@router.post("/cart/{cart_id}/items")
def add_to_cart(
    cart_id: str,
    request: AddItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return add_to_cart_service(
            db=db,
            user=user,
            cart_id=cart_id,
            dish_id=request.dish_id,
            quantity=request.quantity,
        )
    except CommerceError as err:
        _raise_http(err)


@router.patch("/cart/{cart_id}/items/{dish_id}")
def update_cart_item(
    cart_id: str,
    dish_id: str,
    request: UpdateItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return update_cart_item_service(
            db=db,
            user=user,
            cart_id=cart_id,
            dish_id=dish_id,
            quantity=request.quantity,
        )
    except CommerceError as err:
        _raise_http(err)


@router.get("/cart/{cart_id}")
def view_cart(
    cart_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return view_cart_service(db=db, user=user, cart_id=cart_id)
    except CommerceError as err:
        _raise_http(err)


@router.delete("/cart/{cart_id}/items/{dish_id}")
def remove_from_cart(
    cart_id: str,
    dish_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return remove_from_cart_service(db=db, user=user, cart_id=cart_id, dish_id=dish_id)
    except CommerceError as err:
        _raise_http(err)


@router.post("/cart/{cart_id}/preview")
def preview_order(
    cart_id: str,
    request: PreviewOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return preview_order_service(
            db=db,
            user=user,
            cart_id=cart_id,
            delivery_address=request.delivery_address,
            user_lat=request.user_lat,
            user_lng=request.user_lng,
        )
    except CommerceError as err:
        _raise_http(err)


@router.post("/cart/{cart_id}/place")
def place_order(
    cart_id: str,
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return place_order_service(
            db=db,
            user=user,
            cart_id=cart_id,
            confirmation_id=request.confirmation_id,
            delivery_address=request.delivery_address,
            confirm_large_order=request.confirm_large_order,
            approved_total=request.approved_total,
            user_lat=request.user_lat,
            user_lng=request.user_lng,
        )
    except CommerceError as err:
        _raise_http(err)


@router.post("/cart/{cart_id}/checkout")
def checkout(
    cart_id: str,
    request: CheckoutRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Backward-compatible checkout endpoint backed by the secure preview + confirmation flow.
    Always requires explicit confirmation_id to actually place an order.
    """
    try:
        if not request.confirm_order or not request.confirmation_id:
            preview = preview_order_service(
                db=db,
                user=user,
                cart_id=cart_id,
                delivery_address=request.delivery_address,
                user_lat=request.user_lat,
                user_lng=request.user_lng,
            )
            return {
                "status": preview["status"],
                "message": preview["message"],
                "confirmation_id": preview["confirmation_id"],
                "expires_at": preview["expires_at"],
                "order_summary": preview,
            }

        result = place_order_service(
            db=db,
            user=user,
            cart_id=cart_id,
            confirmation_id=request.confirmation_id,
            delivery_address=request.delivery_address,
            confirm_large_order=request.confirm_large_order,
            approved_total=request.approved_total,
            user_lat=request.user_lat,
            user_lng=request.user_lng,
        )
        if result.get("status") == "additional_confirmation_required":
            return result
        return {
            "message": result["message"],
            "order": result,
        }
    except CommerceError as err:
        _raise_http(err)


@router.get("/orders")
def list_orders(
    limit: int = 20,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return list_orders_service(db=db, user=user, limit=limit)


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return track_order_service(db=db, user=user, order_id=order_id)
    except CommerceError as err:
        _raise_http(err)


@router.get("/orders/{order_id}/track")
def track_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return track_order_service(db=db, user=user, order_id=order_id)
    except CommerceError as err:
        _raise_http(err)


@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    request: CancelOrderRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        reason = request.reason if request else None
        return cancel_order_service(db=db, user=user, order_id=order_id, reason=reason)
    except CommerceError as err:
        _raise_http(err)
