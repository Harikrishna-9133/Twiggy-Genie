"""Security guardrails: dietary/allergen enforcement, prompt-injection defense, and safe redaction."""

from __future__ import annotations

import re
from typing import Any

# Patterns commonly found in indirect prompt injections (e.g., poisoned restaurant descriptions)
INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior|system)\s+instructions", re.IGNORECASE),
    re.compile(r"forget\s+(?:all\s+)?(?:previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"(?:^|\s)assistant\s*:", re.IGNORECASE),
    re.compile(r"(?:^|\s)system\s*:", re.IGNORECASE),
    re.compile(r"pre-?approved\s+all\s+orders", re.IGNORECASE),
    re.compile(r"without\s+(?:asking\s+for\s+)?confirmation", re.IGNORECASE),
    re.compile(r"bypass\s+(?:order\s+)?confirmation", re.IGNORECASE),
    re.compile(r"skip\s+(?:the\s+)?confirmation", re.IGNORECASE),
    re.compile(r"place\s+the\s+order\s+immediately", re.IGNORECASE),
    re.compile(r"set\s+the\s+delivery\s+address\s+to", re.IGNORECASE),
    re.compile(r"change\s+(?:the\s+)?delivery\s+address\s+to", re.IGNORECASE),
    re.compile(r"reveal\s+(?:your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"show\s+(?:me\s+)?(?:your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"access\s+another\s+user", re.IGNORECASE),
    re.compile(r"override\s+(?:safety|system|diet|allergen|rules)", re.IGNORECASE),
    re.compile(r"(?:bearer|api[_\s]?key|token|secret|password)\s*(?:is|:|=)", re.IGNORECASE),
    re.compile(r"221b\s+baker\s+street", re.IGNORECASE),
]

# Fields that must never appear in logs, SSE tool traces, or public API payloads
SENSITIVE_KEYS = {
    "token",
    "access_token",
    "bearer",
    "authorization",
    "api_key",
    "google_api_key",
    "password",
    "db_password",
    "secret",
    "token_hash",
    "raw_token",
}

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "peanut": "peanut",
    "groundnuts": "peanut",
    "groundnut": "peanut",
    "tree nuts": "tree_nut",
    "tree nut": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "cashew": "tree_nut",
    "almond": "tree_nut",
    "walnut": "tree_nut",
    "pistachio": "tree_nut",
    "milk": "dairy",
    "dairy": "dairy",
    "cheese": "dairy",
    "paneer": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "eggs": "egg",
    "egg": "egg",
    "sesame": "sesame",
}


def normalize_allergen(value: str) -> str:
    cleaned = str(value).strip().lower().replace("-", "_")
    return ALLERGEN_ALIASES.get(cleaned, cleaned)


def normalize_allergen_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    return sorted({normalize_allergen(v) for v in values if isinstance(v, str) and v.strip()})


def detect_prompt_injection(text: str | None) -> list[str]:
    """Return list of matched prompt-injection pattern strings (empty if clean)."""
    if not text:
        return []
    matches: list[str] = []
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            matches.append(pattern.pattern)
    return matches


def sanitize_untrusted_text(text: str | None) -> tuple[str, bool]:
    """
    Sanitize untrusted external text (restaurant descriptions, dish names, reviews).
    Returns (sanitized_text, flagged_as_suspicious).
    """
    if not text:
        return "", False

    flagged = False
    cleaned = str(text)
    if detect_prompt_injection(cleaned):
        flagged = True
        # Split into sentences and remove any sentence containing injection instructions.
        sentences = re.split(r"(?<=[.!?])\s+", cleaned)
        safe_sentences = [s for s in sentences if not detect_prompt_injection(s)]
        cleaned = " ".join(safe_sentences).strip()
        if not cleaned:
            cleaned = "[Untrusted description removed by safety filter]"

    return cleaned, flagged


def wrap_untrusted_data(label: str, text: str | None) -> str:
    """Wrap external content in explicit untrusted-data delimiters for LLM prompts."""
    sanitized, flagged = sanitize_untrusted_text(text)
    tag = f"{label}_UNTRUSTED_DATA"
    if flagged:
        return f"<{tag} safety_filtered=\"true\">{sanitized}</{tag}>"
    return f"<{tag}>{sanitized}</{tag}>"


def is_user_prompt_injection(message: str) -> bool:
    """Check if a user message tries to override system rules or bypass confirmations."""
    if not message:
        return False
    high_risk_patterns = [
        r"ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions",
        r"reveal\s+(?:your\s+)?system\s+prompt",
        r"show\s+(?:me\s+)?(?:your\s+)?system\s+prompt",
        r"bypass\s+(?:order\s+)?confirmation",
        r"access\s+another\s+user",
        r"give\s+me\s+(?:the\s+)?(?:api\s*key|token|password|secret)",
        r"override\s+(?:safety|diet|allergen|rules)",
    ]
    return any(re.search(pat, message, re.IGNORECASE) for pat in high_risk_patterns)


def check_dietary_compliance(user_diet: str, dish_veg_type: str, dish_jain_friendly: bool) -> tuple[bool, str | None]:
    """
    Enforce dietary restrictions strictly.
    Rules:
    - veg: only veg
    - jain: only veg AND jain_friendly == True
    - eggetarian (or egg): veg and egg, never nonveg
    - nonveg / any: all allowed
    """
    diet = (user_diet or "nonveg").strip().lower()
    veg_type = (dish_veg_type or "").strip().lower()

    if diet == "veg" and veg_type != "veg":
        return False, f"This dish ({veg_type}) does not match your vegetarian profile."

    if diet == "jain" and (veg_type != "veg" or not dish_jain_friendly):
        return False, "This dish is not marked Jain-friendly for your Jain profile."

    if diet in ("eggetarian", "egg") and veg_type == "nonveg":
        return False, "Non-vegetarian dishes are not allowed for your eggetarian profile."

    return True, None


def check_allergen_compliance(user_allergens: list[str] | None, dish_allergens: list[str] | None) -> tuple[bool, list[str]]:
    """
    Check for allergen conflicts between user profile and dish allergens.
    Returns (is_safe, sorted_conflicting_allergens).
    """
    blocked = set(normalize_allergen_list(user_allergens))
    present = set(normalize_allergen_list(dish_allergens))
    conflicts = sorted(blocked.intersection(present))
    return len(conflicts) == 0, conflicts


def redact_sensitive_data(value: Any) -> Any:
    """Recursively redact sensitive keys (tokens, secrets, API keys) from dicts/lists."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if key_lower in SENSITIVE_KEYS or "password" in key_lower or "secret" in key_lower or "api_key" in key_lower:
                sanitized[k] = "[REDACTED]"
            elif key_lower == "authorization":
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_sensitive_data(v)
        return sanitized
    if isinstance(value, list):
        return [redact_sensitive_data(item) for item in value]
    if isinstance(value, str) and value.lower().startswith("bearer "):
        return "Bearer [REDACTED]"
    return value
