
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from uuid import uuid4

from backend.database import get_db
from backend.models import (
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
)

router = APIRouter(prefix="/commerce", tags=["Commerce"])


class AddItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class CheckoutRequest(BaseModel):
    delivery_address: str = Field(min_length=5, max_length=500)
    confirm_order: bool = False
    confirm_large_order: bool = False


def calculate_cart(db: Session, cart_id: str):
    rows = (
        db.query(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(CartItem.cart_id == cart_id)
        .all()
    )

    items = []
    total = 0

    for cart_item, dish, restaurant in rows:
        subtotal = dish.price * cart_item.quantity
        total += subtotal

        items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal
        })

    return {"items": items, "total": total}


@router.post("/cart/{cart_id}/items")
def add_to_cart(
    cart_id: str,
    request: AddItemRequest,
    db: Session = Depends(get_db)
):
    try:
        dish = db.query(Dish).filter(
            Dish.id == request.dish_id
        ).first()

        if dish is None:
            raise HTTPException(404, "Dish not found")

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if restaurant is None or not restaurant.is_open:
            raise HTTPException(
                409,
                "This restaurant is currently closed. Cannot add its dishes."
            )

        cart = db.query(Cart).filter(
            Cart.cart_id == cart_id
        ).first()

        if cart is None:
            cart = Cart(cart_id=cart_id)
            db.add(cart)
            db.flush()

        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart_id,
            CartItem.dish_id == request.dish_id
        ).first()

        new_quantity = request.quantity

        if cart_item:
            new_quantity += cart_item.quantity

            if new_quantity > 20:
                raise HTTPException(
                    400,
                    "Maximum 20 units per dish"
                )

            cart_item.quantity = new_quantity
        else:
            cart_item = CartItem(
                cart_id=cart_id,
                dish_id=request.dish_id,
                quantity=new_quantity
            )
            db.add(cart_item)

        db.commit()

        return {
            "message": "Item added to cart",
            "cart": calculate_cart(db, cart_id)
        }

    except Exception:
        db.rollback()
        raise


@router.get("/cart/{cart_id}")
def view_cart(
    cart_id: str,
    db: Session = Depends(get_db)
):
    return calculate_cart(db, cart_id)


@router.delete("/cart/{cart_id}/items/{dish_id}")
def remove_from_cart(
    cart_id: str,
    dish_id: str,
    db: Session = Depends(get_db)
):
    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart_id,
        CartItem.dish_id == dish_id
    ).first()

    if cart_item is None:
        raise HTTPException(404, "Item not found in cart")

    db.delete(cart_item)
    db.commit()

    return {
        "message": "Item removed",
        "cart": calculate_cart(db, cart_id)
    }


@router.post("/cart/{cart_id}/checkout")
def checkout(
    cart_id: str,
    request: CheckoutRequest,
    db: Session = Depends(get_db)
):
    cart = db.query(Cart).filter(
        Cart.cart_id == cart_id
    ).first()

    if cart is None:
        raise HTTPException(400, "Cart is empty")

    summary = calculate_cart(db, cart_id)

    if not summary["items"]:
        raise HTTPException(400, "Cart is empty")

    if not request.confirm_order:
        return {
            "status": "confirmation_required",
            "message": "Please review and explicitly confirm your order.",
            "order_summary": summary
        }

    if summary["total"] > 2000 and not request.confirm_large_order:
        return {
            "status": "additional_confirmation_required",
            "message": "Your order exceeds Rs. 2000. Please confirm again.",
            "order_summary": summary
        }

    try:
        # Recheck restaurant availability immediately before ordering.
        restaurant_ids = {
            item["restaurant_id"] for item in summary["items"]
        }

        restaurants = db.query(Restaurant).filter(
            Restaurant.id.in_(restaurant_ids)
        ).with_for_update().all()

        restaurant_map = {
            restaurant.id: restaurant
            for restaurant in restaurants
        }

        for item in summary["items"]:
            restaurant = restaurant_map.get(item["restaurant_id"])

            if restaurant is None or not restaurant.is_open:
                name = (
                    restaurant.name if restaurant
                    else item["restaurant_id"]
                )
                raise HTTPException(
                    409,
                    f"{name} is now closed. Order cancelled."
                )

        order_id = "ORD-" + uuid4().hex[:10].upper()

        order = Order(
            order_id=order_id,
            cart_id=cart_id,
            status="confirmed",
            delivery_address=request.delivery_address,
            total=summary["total"]
        )

        db.add(order)
        db.flush()

        for item in summary["items"]:
            db.add(OrderItem(
                order_id=order_id,
                dish_id=item["dish_id"],
                dish_name=item["dish_name"],
                quantity=item["quantity"],
                unit_price=item["unit_price"]
            ))

        # Clear cart items only after order records are prepared.
        db.query(CartItem).filter(
            CartItem.cart_id == cart_id
        ).delete(synchronize_session=False)

        db.commit()

        return {
            "message": "Order confirmed successfully",
            "order": {
                "order_id": order_id,
                "status": "confirmed",
                "delivery_address": request.delivery_address,
                "items": summary["items"],
                "total": summary["total"]
            }
        }

    except Exception:
        db.rollback()
        raise


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.order_id == order_id
    ).first()

    if order is None:
        raise HTTPException(404, "Order not found")

    rows = (
        db.query(OrderItem, Dish, Restaurant)
        .join(Dish, OrderItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(OrderItem.order_id == order_id)
        .all()
    )

    items = []

    for order_item, dish, restaurant in rows:
        items.append({
            "dish_id": order_item.dish_id,
            "dish_name": order_item.dish_name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "quantity": order_item.quantity,
            "unit_price": order_item.unit_price,
            "subtotal": order_item.quantity * order_item.unit_price
        })

    return {
        "order_id": order.order_id,
        "status": order.status,
        "delivery_address": order.delivery_address,
        "items": items,
        "total": order.total
    }
