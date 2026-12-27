
import re


CITIES = [
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
]

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "peanut": "peanut",
    "groundnuts": "peanut",
    "groundnut": "peanut",
    "tree nuts": "tree_nut",
    "tree nut": "tree_nut",
    "milk": "dairy",
    "dairy": "dairy",
    "gluten": "gluten",
    "soy": "soy",
    "soya": "soy",
    "shellfish": "shellfish",
    "eggs": "egg",
    "egg": "egg",
    "sesame": "sesame",
}


def extract_preferences(message: str):
    text = message.lower().strip()

    if not text:
        raise ValueError("Please enter a food request.")

    result = {
        "city": None,
        "diet": "any",
        "max_price": None,
        "max_prep_minutes": None,
        "min_spice": None,
        "allergens": [],
        "query": None,
        "cuisine": None,
    }

    # Extract city.
    for city in CITIES:
        if re.search(r"\b" + re.escape(city.lower()) + r"\b", text):
            result["city"] = city
            break

    # Extract dietary preference.
    if re.search(r"\bjain\b", text):
        result["diet"] = "jain"

    elif re.search(
        r"\bnon[\s-]?veg\b|\bnon[\s-]?vegetarian\b",
        text
    ):
        result["diet"] = "nonveg"
        
    elif re.search(r"\begg\b", text):
        result["diet"] = "egg"
        
    elif re.search(r"\bvegetarian\b|\bveg\b", text):
        result["diet"] = "veg" 

    # Extract budget.
    budget_match = re.search(
        r"(?:under|below|less than|within|max(?:imum)?|budget(?: of)?)\s*"
        r"(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)"
        r"|₹\s*(\d+(?:\.\d+)?)",
        text
    )

    if budget_match:
        amount = budget_match.group(1) or budget_match.group(2)
        result["max_price"] = float(amount)

    # Extract preparation time.
    time_match = re.search(
        r"(?:under|below|within|less than)\s*(\d+)\s*"
        r"(?:minutes?|mins?)",
        text
    )

    if time_match:
        result["max_prep_minutes"] = int(time_match.group(1))

    # Extract spice preference.
    if re.search(r"\b(extra spicy|very spicy|spicy|hot)\b", text):
        result["min_spice"] = 3
    elif re.search(r"\b(mild|less spicy|not spicy)\b", text):
        result["min_spice"] = 0

    # Extract allergens only when explicitly excluded.
    exclusion_words = [
        "without",
        "avoid",
        "allergic to",
        "allergy to",
        "free from",
        "no ",
    ]

    for phrase in exclusion_words:
        if phrase in text:
            for alias, canonical in ALLERGEN_ALIASES.items():
                if re.search(r"\b" + re.escape(alias) + r"\b", text):
                    result["allergens"].append(canonical)

    result["allergens"] = sorted(set(result["allergens"]))

    # Detect cuisine.
    cuisines = [
        "south indian",
        "north indian",
        "biryani",
        "chinese",
        "italian",
        "healthy",
        "seafood",
    ]

    for cuisine in cuisines:
        if cuisine in text:
            result["cuisine"] = cuisine
            break

    return result
