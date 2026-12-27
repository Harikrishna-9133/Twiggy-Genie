
from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Restaurant, Dish
from backend.data_loader import INTENTS
from backend.commerce import router as commerce_router
from backend.recommendations import router as recommendation_router 
from backend.agent import router as agent_router


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food discovery and commerce platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running"
    }


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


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
        "cities": cities
    }


@app.get("/restaurants")
def get_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    open_only: bool = True,
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant)

    if city:
        query = query.filter(Restaurant.city.ilike(city))

    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    if open_only:
        query = query.filter(Restaurant.is_open.is_(True))

    results = query.order_by(Restaurant.id).all()

    return {
        "count": len(results),
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "description": r.description,
                "lat": r.lat,
                "lng": r.lng,
                "rating": r.rating,
                "open_hours": r.open_hours,
                "is_open": r.is_open,
                "price_band": r.price_band
            }
            for r in results
        ]
    }


@app.get("/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id.upper()
    ).first()

    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")

    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": restaurant.description,
        "lat": restaurant.lat,
        "lng": restaurant.lng,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open,
        "price_band": restaurant.price_band
    }


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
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

    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant.name,
        "is_open": restaurant.is_open,
        "count": len(menu),
        "menu": [
            {
                "id": d.id,
                "restaurant_id": d.restaurant_id,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating
            }
            for d in menu
        ]
    }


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
    db: Session = Depends(get_db)
):
    if diet and diet.lower() not in ["veg", "nonveg", "jain"]:
        raise HTTPException(400, "Unsupported diet value")

    blocked_allergens = {
        item.strip().lower()
        for item in (allergens or "").split(",")
        if item.strip()
    }

    results = (
        db.query(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Restaurant.is_open.is_(True))
        .all()
    )

    matching_dishes = []

    for dish, restaurant in results:

        if city and restaurant.city.lower() != city.lower():
            continue

        if query and query.lower() not in dish.name.lower():
            continue

        if diet:
            diet_value = diet.lower()

            if diet_value == "veg" and dish.veg_type != "veg":
                continue

            if diet_value == "nonveg" and dish.veg_type == "veg":
                continue

            if diet_value == "jain" and not dish.jain_friendly:
                continue

        dish_allergens = {
            str(a).lower() for a in (dish.allergens or [])
        }

        if blocked_allergens.intersection(dish_allergens):
            continue

        if jain_only and not dish.jain_friendly:
            continue

        if max_price is not None and dish.price > max_price:
            continue

        if (
            max_prep_minutes is not None
            and dish.prep_minutes > max_prep_minutes
        ):
            continue

        if (
            min_spice is not None
            and dish.spice_level < min_spice
        ):
            continue

        matching_dishes.append({
            "id": dish.id,
            "restaurant_id": dish.restaurant_id,
            "name": dish.name,
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "allergens": dish.allergens,
            "price": dish.price,
            "prep_minutes": dish.prep_minutes,
            "rating": dish.rating,
            "restaurant_name": restaurant.name,
            "city": restaurant.city
        })

    return {
        "count": len(matching_dishes),
        "dishes": matching_dishes
    }


@app.get("/intents")
def get_intents():
    return {
        "count": len(INTENTS),
        "intents": INTENTS
    }


app.include_router(commerce_router)
app.include_router(recommendation_router)
app.include_router(agent_router)