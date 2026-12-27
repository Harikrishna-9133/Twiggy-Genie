"""Background order lifecycle simulator advancing eligible orders safely."""

from __future__ import annotations

import asyncio
import logging

from backend.config import SIMULATOR_INTERVAL_SECONDS, SIMULATOR_STEP_SECONDS
from backend.database import SessionLocal
from backend.models import Order
from backend.order_service import (
    ORDER_LIFECYCLE,
    TERMINAL_STATUSES,
    advance_order_status,
    ensure_utc,
    utc_now,
)

logger = logging.getLogger(__name__)

STATUS_NOTES = {
    "ACCEPTED": "Restaurant accepted your order",
    "PREPARING": "Kitchen started preparing your food",
    "OUT_FOR_DELIVERY": "Delivery partner picked up your order",
    "DELIVERED": "Order delivered. Enjoy your meal!",
}


def run_simulator_tick(step_seconds: int = SIMULATOR_STEP_SECONDS) -> int:
    """
    Advance any active (non-cancelled, non-delivered) orders whose time in the
    current state exceeds `step_seconds`. Returns count of updated orders.
    Uses row-level locking with skip_locked to avoid races with cancellation.
    """
    db = SessionLocal()
    updated_count = 0
    try:
        now = utc_now()
        active_orders = (
            db.query(Order)
            .filter(Order.status.notin_(list(TERMINAL_STATUSES)))
            .with_for_update(skip_locked=True)
            .all()
        )

        for order in active_orders:
            current = (order.status or "PLACED").upper()
            if current == "CONFIRMED":
                current = "PLACED"
                order.status = "PLACED"

            if current in TERMINAL_STATUSES or current not in ORDER_LIFECYCLE:
                continue

            idx = ORDER_LIFECYCLE.index(current)
            if idx >= len(ORDER_LIFECYCLE) - 1:
                continue

            last_update = ensure_utc(order.status_updated_at or order.created_at) or now
            elapsed = (now - last_update).total_seconds()
            if elapsed >= step_seconds:
                next_status = ORDER_LIFECYCLE[idx + 1]
                if advance_order_status(order, next_status, STATUS_NOTES.get(next_status)):
                    updated_count += 1
                    logger.info("Simulator advanced order %s: %s -> %s", order.order_id, current, next_status)

        if updated_count > 0:
            db.commit()
        else:
            db.rollback()
    except Exception:
        db.rollback()
        logger.exception("Error during order simulator tick")
    finally:
        db.close()

    return updated_count


async def order_simulator_loop(
    interval_seconds: int = SIMULATOR_INTERVAL_SECONDS,
    step_seconds: int = SIMULATOR_STEP_SECONDS,
) -> None:
    logger.info(
        "Order lifecycle simulator started (interval=%ss, step=%ss)",
        interval_seconds,
        step_seconds,
    )
    try:
        while True:
            await asyncio.to_thread(run_simulator_tick, step_seconds)
            await asyncio.sleep(interval_seconds)
    except asyncio.CancelledError:
        logger.info("Order lifecycle simulator stopped")
        raise
