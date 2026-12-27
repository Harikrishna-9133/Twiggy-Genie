import re

from backend.guardrails import ALLERGEN_ALIASES

CITIES = [
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
]

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "madras": "Chennai",
    "pune": "Pune",
}

NUMBER_WORDS = {
    "one": 1,
    "a": 1,
    "an": 1,
    "two": 2,
    "couple": 2,
    "double": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
}

KNOWN_CUISINES = [
    "south indian",
    "north indian",
    "street food",
    "biryani",
    "chinese",
    "italian",
    "healthy",
    "seafood",
    "desserts",
    "dessert",
    "continental",
    "mughlai",
    "fast food",
]

DISH_KEYWORDS = [
    "masala dosa",
    "mysore masala dosa",
    "egg fried rice",
    "chicken biryani",
    "paneer biryani",
    "veg dum biryani",
    "veg biryani",
    "prawn curry",
    "paneer tikka",
    "fried rice",
    "biryani",
    "dosa",
    "idli",
    "vada",
    "prawn",
    "chicken",
    "mutton",
    "fish",
    "paneer",
    "chole",
    "dal",
    "noodles",
    "manchurian",
    "pizza",
    "burger",
    "pasta",
    "chaat",
    "gulab jamun",
    "brownie",
    "cake",
    "dessert",
    "lunch",
    "dinner",
    "breakfast",
    "salad",
    "soup",
    "roti",
    "naan",
    "paratha",
    "thali",
    "rice",
    "curry",
]


def _extract_quantity(text: str) -> int | None:
    # "for two" / "for 2"
    for_match = re.search(r"\bfor\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b", text)
    if for_match:
        val = for_match.group(1)
        return int(val) if val.isdigit() else NUMBER_WORDS.get(val)

    # "make it two" / "add 2" / "order 10"
    qty_match = re.search(
        r"\b(?:add|order|buy|get|want|make\s+it)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty)\b",
        text,
    )
    if qty_match:
        val = qty_match.group(1)
        return int(val) if val.isdigit() else NUMBER_WORDS.get(val)

    # "2 masala dosas" / "two dosas"
    lead_match = re.search(r"\b(\d+)\s+(?!minutes?|mins?|rs|inr|rupees?|people|km)\w+", text)
    if lead_match:
        num = int(lead_match.group(1))
        if 1 <= num <= 50:
            return num

    return None


def detect_intent(message: str) -> str:
    text = message.lower().strip()

    if re.search(r"\bcancel\b.*\border\b|\bcancel\s+ord-[a-z0-9]+|\bcancel\s+(?:my\s+)?last\b", text):
        return "cancel_order"

    if re.search(r"\btrack\b|\border\s+status\b|\bwhere\s+is\s+my\s+order\b|\bstatus\s+of\s+ord-", text):
        return "track_order"

    if re.search(r"\b(?:place|confirm|submit|complete)\s+(?:the\s+|my\s+)?order\b|\byes[,\s]+(?:confirm|place|proceed|go\s+ahead)\b|\bconfirm\s+large\s+order\b", text):
        return "place_order"

    if re.search(r"\bpreview\b.*\border\b|\breview\b.*\border\b|\bcheckout\b|\bcheck\s+out\b", text):
        return "preview_order"

    if re.search(r"\b(?:view|show|open|check|what(?:'s| is)\s+in)\s+(?:my\s+)?cart\b|\bmy\s+cart\b", text):
        return "view_cart"

    if re.search(r"\b(?:remove|delete|clear)\b.*\bcart\b|\bremove\b\s+\w+", text):
        return "remove_from_cart"

    if re.search(r"\b(?:add|put)\b.*\b(?:cart|bag)\b|\badd\s+(?:\d+|one|two|three|four|five|ten|a|an)\b|\badd\s+d\d{4}\b", text):
        return "add_to_cart"

    if re.search(r"\b(?:menu|dishes)\s+(?:at|of|from|for)\b|\bshow\s+(?:me\s+)?(?:the\s+)?menu\b|\bget\s+menu\b|\bmenu\s+r\d{3}\b", text):
        return "get_menu"

    if re.search(r"\b(?:find|show|search|list)\b.*\brestaurants?\b|\brestaurants?\s+(?:in|near|with)\b", text):
        return "search_restaurants"

    if re.search(r"\b(?:my\s+address\s+is|deliver\s+to|save\s+address|set\s+(?:my\s+)?(?:delivery\s+)?address|remember\s+that|i\s+prefer|my\s+budget\s+is)\b", text):
        return "update_preferences"

    if re.search(r"\b(?:order|get\s+me|i\s+want|give\s+me|bring\s+me)\s+(?:\d+|one|two|three|four|five|ten)\b|\bfor\s+the\s+office\b", text):
        return "add_to_cart"

    # Ambiguous / underspecified requests that require clarifying questions
    if text in {
        "something nice",
        "something good",
        "anything",
        "make it two",
        "make it 2",
        "surprise me",
        "help",
        "hi",
        "hello",
        "hey",
        "order food",
        "food",
        "hungry",
    }:
        return "clarification"

    if re.fullmatch(r"make\s+it\s+\w+", text):
        return "clarification"

    return "discover"


def extract_preferences(message: str) -> dict:
    text = message.lower().strip()
    if not text:
        raise ValueError("Please enter a food request.")

    result = {
        "intent": detect_intent(message),
        "city": None,
        "diet": "any",
        "max_price": None,
        "max_prep_minutes": None,
        "min_spice": None,
        "allergens": [],
        "query": None,
        "cuisine": None,
        "restaurant_id": None,
        "restaurant_name": None,
        "dish_id": None,
        "order_id": None,
        "confirmation_id": None,
        "quantity": _extract_quantity(text),
        "delivery_address": None,
        "min_rating": None,
        "confirm_large_order": bool(
            re.search(r"\b(?:confirm\s+large|yes\s+confirm|approve\s+total|i\s+confirm\s+(?:the\s+)?(?:rs\.?|inr|₹)?\s*\d+)\b", text)
        ),
    }

    # Extract explicit IDs
    rest_match = re.search(r"\b(r\d{3})\b", text, re.IGNORECASE)
    if rest_match:
        result["restaurant_id"] = rest_match.group(1).upper()

    dish_match = re.search(r"\b(d\d{4})\b", text, re.IGNORECASE)
    if dish_match:
        result["dish_id"] = dish_match.group(1).upper()

    order_match = re.search(r"\b(ord-[a-z0-9]{6,20})\b", text, re.IGNORECASE)
    if order_match:
        result["order_id"] = order_match.group(1).upper()

    conf_match = re.search(r"\b(conf-[a-zA-Z0-9_-]{10,60})\b", message)
    if conf_match:
        result["confirmation_id"] = conf_match.group(1)

    # Extract city
    for alias, canonical in CITY_ALIASES.items():
        if re.search(r"\b" + re.escape(alias) + r"\b", text):
            result["city"] = canonical
            break

    # Extract dietary preference
    if re.search(r"\bjain\b", text):
        result["diet"] = "jain"
    elif re.search(r"\bnon[\s-]?veg\b|\bnon[\s-]?vegetarian\b", text):
        result["diet"] = "nonveg"
    elif re.search(r"\beggetarian\b", text):
        result["diet"] = "eggetarian"
    elif re.search(r"\begg\b", text) and not re.search(r"\b(?:allergic\s+to|allergy\s+to|no|without|avoid)\s+eggs?\b", text):
        result["diet"] = "egg"
    elif re.search(r"\bvegetarian\b|\bveg\b", text):
        result["diet"] = "veg"

    # Extract budget / max price
    budget_match = re.search(
        r"(?:under|below|less than|within|max(?:imum)?|budget(?: of| is)?)\s*"
        r"(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)"
        r"|₹\s*(\d+(?:\.\d+)?)",
        text,
    )
    if budget_match:
        amount = budget_match.group(1) or budget_match.group(2)
        result["max_price"] = float(amount)

    # Extract prep time
    time_match = re.search(
        r"(?:under|below|within|less than|in|arrives?\s+in)\s*(\d+)\s*"
        r"(?:minutes?|mins?)",
        text,
    )
    if time_match:
        result["max_prep_minutes"] = int(time_match.group(1))

    # Extract min rating
    rating_match = re.search(r"(?:rating|rated)\s*(?:above|over|at least|>=?)\s*(\d(?:\.\d)?)", text)
    if rating_match:
        val = float(rating_match.group(1))
        if 1.0 <= val <= 5.0:
            result["min_rating"] = val

    # Extract spice preference
    if re.search(r"\b(extra spicy|very spicy|spicy|hot)\b", text):
        result["min_spice"] = 3
    elif re.search(r"\b(mild|less spicy|not spicy)\b", text):
        result["min_spice"] = 0

    # Extract allergens only when explicitly excluded
    exclusion_pattern = re.compile(
        r"(?:without|avoid|allergic\s+to|allergy\s+to|free\s+from|no|exclude)\s+([^,.!?]+)",
        re.IGNORECASE,
    )
    allergens = set()
    for seg in exclusion_pattern.findall(text):
        for alias, canonical in ALLERGEN_ALIASES.items():
            if re.search(r"\b" + re.escape(alias) + r"\b", seg):
                allergens.add(canonical)
    # Also catch "<allergen> free" / "<allergen>-free"
    for alias, canonical in ALLERGEN_ALIASES.items():
        if re.search(r"\b" + re.escape(alias) + r"[\s-]+free\b", text):
            allergens.add(canonical)
    result["allergens"] = sorted(allergens)

    # Extract cuisine
    for cuisine in KNOWN_CUISINES:
        if cuisine in text:
            result["cuisine"] = "desserts" if cuisine == "dessert" else cuisine
            break

    # Extract dish / food query
    for kw in DISH_KEYWORDS:
        if re.search(r"\b" + re.escape(kw) + r"s?\b", text):
            if kw in ("lunch", "dinner", "breakfast"):
                continue
            result["query"] = "dessert" if kw == "dessert" else kw
            break

    # Extract restaurant name hints like "at <Name>" / "from <Name>"
    rest_name_match = re.search(
        r"(?:at|from|menu\s+(?:at|of|for))\s+([A-Z][A-Za-z0-9 '&-]{2,40})",
        message,
    )
    if rest_name_match:
        candidate = rest_name_match.group(1).strip().rstrip(".,?!")
        if candidate.lower() not in CITY_ALIASES and candidate.lower() not in ("the", "my", "this", "a", "cart"):
            result["restaurant_name"] = candidate

    # Extract delivery address hints
    addr_match = re.search(
        r"(?:deliver(?:y)?\s+(?:address\s+is|to)|my\s+address\s+is|address\s*[:=])\s*([^.!?\n]{5,200})",
        message,
        re.IGNORECASE,
    )
    if addr_match:
        result["delivery_address"] = addr_match.group(1).strip().rstrip(".,")

    return result
