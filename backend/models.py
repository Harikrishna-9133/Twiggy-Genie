from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Text,
    JSON,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    func,
)
from sqlalchemy.orm import relationship

from backend.database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(10), primary_key=True)
    name = Column(String(200), nullable=False)
    city = Column(String(100), nullable=False, index=True)
    cuisine = Column(String(200), nullable=False)
    description = Column(Text)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String(200))
    is_open = Column(Boolean, nullable=False, default=True)
    price_band = Column(String(50))

    dishes = relationship("Dish", back_populates="restaurant")


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(10), primary_key=True)
    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True,
    )
    name = Column(String(200), nullable=False)
    veg_type = Column(String(20), nullable=False)
    jain_friendly = Column(Boolean, nullable=False, default=False)
    spice_level = Column(Integer)
    allergens = Column(JSON, nullable=False, default=list)
    price = Column(Float, nullable=False)
    prep_minutes = Column(Integer, nullable=False)
    rating = Column(Float)

    restaurant = relationship("Restaurant", back_populates="dishes")


class Cart(Base):
    __tablename__ = "carts"

    cart_id = Column(String(100), primary_key=True)
    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    items = relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan",
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cart_id = Column(
        String(100),
        ForeignKey("carts.cart_id", ondelete="CASCADE"),
        nullable=False,
    )
    dish_id = Column(
        String(10),
        ForeignKey("dishes.id"),
        nullable=False,
    )
    quantity = Column(Integer, nullable=False, default=1)

    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id", name="uq_cart_dish"),
        CheckConstraint("quantity >= 1 AND quantity <= 20"),
    )

    cart = relationship("Cart", back_populates="items")
    dish = relationship("Dish")


class Order(Base):
    __tablename__ = "orders"

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )
    order_id = Column(String(30), primary_key=True)
    cart_id = Column(String(100), nullable=False)
    restaurant_id = Column(String(10), nullable=True)
    status = Column(String(30), nullable=False, default="PLACED")
    delivery_address = Column(String(500), nullable=False)
    total = Column(Float, nullable=False)
    user_lat = Column(Float, nullable=True)
    user_lng = Column(Float, nullable=True)
    distance_km = Column(Float, nullable=True)
    prep_minutes = Column(Integer, nullable=True)
    delivery_buffer_minutes = Column(Integer, nullable=True)
    estimated_delivery_minutes = Column(Integer, nullable=True)
    eta_at = Column(DateTime(timezone=True), nullable=True)
    status_updated_at = Column(DateTime(timezone=True), server_default=func.now())
    status_history = Column(JSON, nullable=True, default=list)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    cancellation_reason = Column(String(300), nullable=True)
    confirmation_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    items = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(
        String(30),
        ForeignKey("orders.order_id", ondelete="CASCADE"),
        nullable=False,
    )
    dish_id = Column(String(10), ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String(200), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)

    order = relationship("Order", back_populates="items")
    dish = relationship("Dish")
class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    diet = Column(String(20), nullable=False)
    allergens = Column(JSON, nullable=False, default=list)
    city = Column(String(100), nullable=False)
    budget = Column(Float, nullable=False, default=500)
    delivery_address = Column(String(500), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class EvalToken(Base):
    __tablename__ = "eval_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    confirmation_id = Column(String(64), primary_key=True)
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cart_id = Column(
        String(100),
        ForeignKey("carts.cart_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cart_snapshot = Column(JSON, nullable=False)
    total = Column(Float, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    
class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    favourite_cuisines = Column(JSON, nullable=False, default=list)
    preferred_restaurants = Column(JSON, nullable=False, default=list)
    spice_preference = Column(String(30), nullable=True)
    min_spice = Column(Integer, nullable=True)
    preferred_budget = Column(Float, nullable=True)
    default_delivery_address = Column(String(500), nullable=True)
    recent_orders_summary = Column(JSON, nullable=False, default=list)
    notes = Column(JSON, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())