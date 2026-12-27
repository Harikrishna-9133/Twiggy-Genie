
from backend.nlu import extract_preferences
from fastapi import APIRouter, Depends
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Dish, Restaurant


router = APIRouter(
    prefix="/recommendations",
    tags=["AI Food Recommendations"]
)


class RecommendationRequest(BaseModel):
    city: str = Field(min_length=2, max_length=100)
    diet: str = Field(
        default="any",
        description="any, veg, egg, nonveg or jain"
    )
    query: str | None = None
    cuisine: str | None = None
    allergens: list[str] = Field(default_factory=list)
    max_price: float | None = Field(default=None, ge=0)
    max_prep_minutes: int | None = Field(default=None, ge=0)
    min_spice: int | None = Field(default=None, ge=0, le=5)
    limit: int = Field(default=10, ge=1, le=50)


@router.post("")
def recommend_dishes(
    request: RecommendationRequest,
    db: Session = Depends(get_db)
):
    # Validate dietary preference.
    allowed_diets = ["any", "veg", "egg", "nonveg", "jain"]

    diet = request.diet.lower().strip()

    if diet not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail=f"Diet must be one of {allowed_diets}"
        )

    # Only consider dishes from open restaurants.
    rows = (
        db.query(Dish, Restaurant)
        .join(
            Restaurant,
            Dish.restaurant_id == Restaurant.id
        )
        .filter(
            Restaurant.is_open.is_(True),
            Restaurant.city.ilike(request.city.strip())
        )
        .all()
    )

    blocked_allergens = {
        item.strip().lower()
        for item in request.allergens
        if item.strip()
    }

    recommendations = []

    for dish, restaurant in rows:

        # Dietary filtering.
        if diet == "veg" and dish.veg_type != "veg":
            continue

        if diet == "egg" and dish.veg_type != "egg":
            continue

        if diet == "nonveg" and dish.veg_type != "nonveg":
            continue

        if diet == "jain":
            if dish.veg_type != "veg" or not dish.jain_friendly:
                continue

        # Dish name filtering.
        if request.query:
            if request.query.lower() not in dish.name.lower():
                continue

        # Cuisine filtering.
        if request.cuisine:
            if request.cuisine.lower() not in restaurant.cuisine.lower():
                continue

        # Allergen exclusion.
        dish_allergens = {
            str(item).strip().lower()
            for item in (dish.allergens or [])
        }

        if blocked_allergens.intersection(dish_allergens):
            continue

        # Budget filtering.
        if (
            request.max_price is not None
            and dish.price > request.max_price
        ):
            continue

        # Preparation-time filtering.
        if (
            request.max_prep_minutes is not None
            and dish.prep_minutes > request.max_prep_minutes
        ):
            continue

        # Spice filtering.
        if (
            request.min_spice is not None
            and (
                dish.spice_level is None
                or dish.spice_level < request.min_spice
            )
        ):
            continue

        # Deterministic ranking score.
        rating = dish.rating if dish.rating is not None else 0

        score = (
            rating * 20
            + (restaurant.rating or 0) * 10
        )

        recommendations.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "diet": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "allergens": dish.allergens or [],
            "price": dish.price,
            "prep_minutes": dish.prep_minutes,
            "dish_rating": dish.rating,
            "restaurant_rating": restaurant.rating,
            "recommendation_score": round(score, 2)
        })

    # Highest-ranked recommendations first.
    recommendations.sort(
        key=lambda item: (
            -item["recommendation_score"],
            item["price"],
            item["prep_minutes"]
        )
    )

    total_matches = len(recommendations)

    return {
        "message": "Food recommendations generated successfully",
        "city": request.city,
        "diet": diet,
        "total_matches": total_matches,
        "returned": min(total_matches, request.limit),
        "recommendations": recommendations[:request.limit]
    }
    
    
class NaturalLanguageRequest(BaseModel):
    message: str = Field(min_length=3, max_length=1000)


@router.post("/natural-language")
def natural_language_recommendations(
    request: NaturalLanguageRequest,
    db: Session = Depends(get_db)
):
    try:
        preferences = extract_preferences(request.message)
    except ValueError as error:
        raise HTTPException(400, str(error))

    if not preferences["city"]:
        return {
            "status": "clarification_required",
            "message": "Which city should I search in?",
            "extracted_preferences": preferences,
            "recommendations": []
        }

    recommendation_request = RecommendationRequest(
        **preferences,
        limit=10
    )

    result = recommend_dishes(recommendation_request, db)

    return {
        "status": "success",
        "original_message": request.message,
        "extracted_preferences": preferences,
        "recommendation_result": result
    }


