import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.agent import router as agent_router
from backend.auth import router as auth_router
from backend.commerce import router as commerce_router
from backend.config import (
    CORS_ORIGINS,
    MCP_ALLOWED_HOSTS,
    SIMULATOR_ENABLED,
    SIMULATOR_INTERVAL_SECONDS,
    SIMULATOR_STEP_SECONDS,
)
from backend.data_loader import INTENTS
from backend.database import get_db
from backend.guardrails import (
    check_allergen_compliance,
    check_dietary_compliance,
    sanitize_untrusted_text,
)
from backend.mcp_server import mcp
from backend.models import Dish, Restaurant
from backend.recommendations import router as recommendation_router
from backend.simulator import order_simulator_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    simulator_task = None
    if SIMULATOR_ENABLED:
        simulator_task = asyncio.create_task(
            order_simulator_loop(
                interval_seconds=SIMULATOR_INTERVAL_SECONDS,
                step_seconds=SIMULATOR_STEP_SECONDS,
            )
        )
    try:
        async with mcp.session_manager.run():
            yield
    finally:
        if simulator_task is not None:
            simulator_task.cancel()
            try:
                await simulator_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food discovery, commerce platform, and authenticated remote MCP server",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running",
        "mcp_endpoint": "/mcp",
        "docs": "/docs",
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "simulator_enabled": SIMULATOR_ENABLED,
            "mcp_endpoint": "/mcp",
        }
    except Exception:
        logger.exception("Database health check failed")
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )


@app.get("/mcp/info")
def mcp_info():
    return {
        "name": "Twiggy Genie",
        "version": "1.0.0",
        "transport": "streamable-http",
        "endpoint": "/mcp",
        "auth": "Bearer token via POST /api/eval/token",
        "tools": [
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        ],
    }


@app.get("/dataset/stats")
def get_dataset_stats(db: Session = Depends(get_db)):
    restaurant_count = db.query(Restaurant).count()
    dish_count = db.query(Dish).count()

    cities = [
        row[0]
        for row in db.query(Restaurant.city)
        .distinct()
        .order_by(Restaurant.city)
        .all()
    ]

    return {
        "restaurants": restaurant_count,
        "dishes": dish_count,
        "intents": len(INTENTS),
        "cities": cities,
    }


@app.get("/restaurants")
def get_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    open_only: bool = True,
    db: Session = Depends(get_db),
):
    q = db.query(Restaurant)

    if city:
        q = q.filter(Restaurant.city.ilike(city.strip()))

    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))

    if query:
        q = q.filter(Restaurant.name.ilike(f"%{query.strip()}%"))

    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)

    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    results = q.order_by(Restaurant.rating.desc().nullslast(), Restaurant.id.asc()).all()

    restaurants = []
    for r in results:
        safe_desc, flagged = sanitize_untrusted_text(r.description)
        item = {
            "id": r.id,
            "name": r.name,
            "city": r.city,
            "cuisine": r.cuisine,
            "description": safe_desc,
            "lat": r.lat,
            "lng": r.lng,
            "rating": r.rating,
            "open_hours": r.open_hours,
            "is_open": r.is_open,
            "price_band": r.price_band,
        }
        if flagged:
            item["safety_notice"] = "Untrusted instruction-like text removed"
        restaurants.append(item)

    return {
        "count": len(restaurants),
        "restaurants": restaurants,
    }


@app.get("/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id.upper()
    ).first()

    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")

    safe_desc, flagged = sanitize_untrusted_text(restaurant.description)
    data = {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": safe_desc,
        "lat": restaurant.lat,
        "lng": restaurant.lng,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open,
        "price_band": restaurant.price_band,
    }
    if flagged:
        data["safety_notice"] = "Untrusted instruction-like text removed"
    return data


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
):
    restaurant_id = restaurant_id.upper()

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")

    menu = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).order_by(Dish.id).all()

    safe_desc, flagged = sanitize_untrusted_text(restaurant.description)
    payload = {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": safe_desc,
        "description_is_untrusted_data": True,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open,
        "count": len(menu),
        "menu": [
            {
                "id": d.id,
                "dish_id": d.id,
                "restaurant_id": d.restaurant_id,
                "restaurant_name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "name": d.name,
                "dish_name": d.name,
                "veg_type": d.veg_type,
                "diet": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens or [],
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating,
                "dish_rating": d.rating,
            }
            for d in menu
        ],
    }
    if flagged:
        payload["safety_notice"] = "Untrusted instruction-like text removed"
    return payload


@app.get("/dishes/search")
def search_dishes(
    city: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    allergens: str | None = None,
    jain_only: bool = False,
    max_price: float | None = Query(default=None, ge=0),
    max_prep_minutes: int | None = Query(default=None, ge=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    if diet and diet.lower() not in ["veg", "nonveg", "jain", "egg", "eggetarian", "any"]:
        raise HTTPException(400, "Unsupported diet value")

    blocked_allergens = [
        item.strip().lower()
        for item in (allergens or "").split(",")
        if item.strip()
    ]

    q = (
        db.query(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Restaurant.is_open.is_(True))
    )
    if city:
        q = q.filter(Restaurant.city.ilike(city.strip()))
    results = q.all()

    matching_dishes = []
    for dish, restaurant in results:
        if query and query.lower() not in dish.name.lower():
            continue

        if diet and diet.lower() != "any":
            diet_ok, _ = check_dietary_compliance(diet.lower(), dish.veg_type, dish.jain_friendly)
            if not diet_ok:
                continue

        allergen_ok, _ = check_allergen_compliance(blocked_allergens, dish.allergens)
        if not allergen_ok:
            continue

        if jain_only and not dish.jain_friendly:
            continue

        if max_price is not None and dish.price > max_price:
            continue

        if max_prep_minutes is not None and dish.prep_minutes > max_prep_minutes:
            continue

        if min_spice is not None and (dish.spice_level is None or dish.spice_level < min_spice):
            continue

        matching_dishes.append({
            "id": dish.id,
            "dish_id": dish.id,
            "restaurant_id": dish.restaurant_id,
            "name": dish.name,
            "dish_name": dish.name,
            "veg_type": dish.veg_type,
            "diet": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "allergens": dish.allergens or [],
            "price": dish.price,
            "prep_minutes": dish.prep_minutes,
            "rating": dish.rating,
            "dish_rating": dish.rating,
            "restaurant_name": restaurant.name,
            "restaurant_rating": restaurant.rating,
            "cuisine": restaurant.cuisine,
            "city": restaurant.city,
        })

    matching_dishes.sort(key=lambda d: (-(d["rating"] or 0), d["price"]))
    total_count = len(matching_dishes)
    return {
        "count": total_count,
        "returned": min(total_count, limit),
        "dishes": matching_dishes[:limit],
    }


@app.get("/intents")
def get_intents():
    return {
        "count": len(INTENTS),
        "intents": INTENTS,
    }


app.include_router(commerce_router)
app.include_router(recommendation_router)
app.include_router(agent_router)
app.include_router(auth_router)

# Mount MCP Streamable HTTP app at root so endpoint is /mcp
_mcp_kwargs = {}
if MCP_ALLOWED_HOSTS:
    from mcp.server.transport_security import TransportSecuritySettings

    _mcp_kwargs["transport_security"] = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=MCP_ALLOWED_HOSTS,
    )
else:
    # Allow remote proxy/cloud hosts when MCP_ALLOWED_HOSTS is not explicitly locked down
    _mcp_kwargs["host"] = "0.0.0.0"

app.mount("/", mcp.streamable_http_app(**_mcp_kwargs))
