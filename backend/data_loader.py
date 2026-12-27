import json
from backend.config import (
    RESTAURANTS_FILE,
    DISHES_FILE,
    INTENTS_FILE
)


def load_json(file_path):
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_dataset():
    restaurants = load_json(RESTAURANTS_FILE)
    dishes = load_json(DISHES_FILE)
    intents = load_json(INTENTS_FILE)

    if not all(isinstance(data, list) for data in
               [restaurants, dishes, intents]):
        raise ValueError("Dataset files must contain JSON arrays.")

    restaurant_ids = [r["id"] for r in restaurants]
    dish_ids = [d["id"] for d in dishes]

    if len(restaurant_ids) != len(set(restaurant_ids)):
        raise ValueError("Duplicate restaurant IDs detected.")

    if len(dish_ids) != len(set(dish_ids)):
        raise ValueError("Duplicate dish IDs detected.")

    known_restaurant_ids = set(restaurant_ids)

    for dish in dishes:
        if dish["restaurant_id"] not in known_restaurant_ids:
            raise ValueError(
                f"Unknown restaurant ID for dish {dish['id']}"
            )

    return {
        "restaurants": restaurants,
        "dishes": dishes,
        "intents": intents
    }


DATA = load_dataset()

RESTAURANTS = DATA["restaurants"]
DISHES = DATA["dishes"]
INTENTS = DATA["intents"]


def dataset_stats():
    return {
        "restaurants": len(RESTAURANTS),
        "dishes": len(DISHES),
        "intents": len(INTENTS),
        "cities": sorted(set(r["city"] for r in RESTAURANTS))
    }
