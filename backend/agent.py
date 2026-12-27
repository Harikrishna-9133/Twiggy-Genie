
import json
import logging
import re
import uuid

from typing import TypedDict, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from langgraph.graph import StateGraph, START, END

from backend.database import get_db
from backend.nlu import extract_preferences
from backend.llm import llm
from backend.recommendations import (
    RecommendationRequest,
    recommend_dishes,
)
from backend.conversation_memory import (
    get_previous_preferences,
    save_conversation,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/agent",
    tags=["Twiggy Genie AI Agent"]
)


class AgentState(TypedDict, total=False):
    message: str
    conversation_id: str
    previous_preferences: dict[str, Any]
    preferences: dict[str, Any]
    status: str
    response: dict[str, Any]
    nlu_source: str


def get_response_text(response):
    content = response.content

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        return "\n".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict)
        )

    return str(content)


def understand_with_gemini(message, previous_preferences):
    prompt = f"""
You are the natural language understanding engine
for Twiggy Genie, an Indian food recommendation assistant.

Extract the customer's CURRENT preferences.

Previous preferences:
{json.dumps(previous_preferences)}

Latest customer message:
{json.dumps(message)}

Return ONLY valid JSON with these exact fields:

{{
    "city": null,
    "diet": "any",
    "max_price": null,
    "max_prep_minutes": null,
    "min_spice": null,
    "allergens": [],
    "query": null,
    "cuisine": null
}}

Rules:

1. Retain previous preferences unless the customer
   explicitly changes or removes them.

2. Apply changes from the latest message.

3. Supported cities: Bengaluru, Mumbai, Delhi,
   Hyderabad, Chennai, Pune.

4. diet must be any, veg, egg, nonveg or jain.

5. max_price must be a number in rupees.

6. max_prep_minutes must be an integer.

7. min_spice must be between 0 and 5.

8. allergens must contain only ingredients the
   customer explicitly wants to avoid or is allergic to.

9. Preserve previous allergen restrictions unless
   explicitly removed.

10. Never invent missing preferences.

11. Return null for unspecified optional numeric fields.

12. Return a valid JSON object without Markdown.
"""

    response = llm.invoke(prompt)
    text = get_response_text(response).strip()

    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Gemini did not return valid JSON.")

    return json.loads(text[start:end + 1])


def understand_request(state: AgentState):
    message = state["message"]
    previous = state.get("previous_preferences", {})

    fallback = extract_preferences(message)

    try:
        extracted = understand_with_gemini(message, previous)
        nlu_source = "gemini"

    except Exception:
        logger.exception("Gemini failed. Using fallback NLU.")

        extracted = {
            **previous,
            **{
                key: value
                for key, value in fallback.items()
                if value is not None
            }
        }

        old_allergens = previous.get("allergens", [])
        new_allergens = fallback.get("allergens", [])

        extracted["allergens"] = list(
            set(old_allergens + new_allergens)
        )

        nlu_source = "rule_based_fallback"

    allowed_cities = {
        "bengaluru", "mumbai", "delhi",
        "hyderabad", "chennai", "pune"
    }

    allowed_diets = {"any", "veg", "egg", "nonveg", "jain"}

    city = extracted.get("city")

    if isinstance(city, str):
        city = city.strip().title()
        if city.lower() not in allowed_cities:
            city = None
    else:
        city = None

    diet = extracted.get("diet", "any")

    if diet not in allowed_diets:
        diet = previous.get("diet", "any")

    def safe_number(value, minimum, maximum=None):
        if isinstance(value, bool):
            return None

        try:
            number = int(value)
        except (TypeError, ValueError):
            return None

        if number < minimum:
            return None

        if maximum is not None and number > maximum:
            return None

        return number

    allergens = extracted.get("allergens", [])

    if not isinstance(allergens, list):
        allergens = []

    preferences = {
        "city": city or previous.get("city"),
        "diet": diet,
        "max_price": safe_number(
            extracted.get("max_price"), 1
        ),
        "max_prep_minutes": safe_number(
            extracted.get("max_prep_minutes"), 1
        ),
        "min_spice": safe_number(
            extracted.get("min_spice"), 0, 5
        ),
        "allergens": [
            str(item).strip().lower()
            for item in allergens
            if isinstance(item, str) and item.strip()
        ],
        "query": extracted.get("query"),
        "cuisine": extracted.get("cuisine"),
    }

    return {
        "preferences": preferences,
        "nlu_source": nlu_source,
    }


def validate_request(state: AgentState):
    preferences = state["preferences"]

    if not preferences.get("city"):
        return {
            "status": "clarification_required",
            "response": {
                "status": "clarification_required",
                "message": "Which city should I search in?",
                "conversation_id": state["conversation_id"],
                "extracted_preferences": preferences,
                "recommendations": [],
                "nlu_source": state.get("nlu_source"),
            }
        }

    return {"status": "ready"}


def route_request(state: AgentState):
    if state.get("status") == "clarification_required":
        return "clarification"

    return "discovery"


def discover_food(state: AgentState, db: Session):
    preferences = state["preferences"]

    request = RecommendationRequest(
        **preferences,
        limit=10
    )

    result = recommend_dishes(request, db)

    return {
        "status": "success",
        "response": {
            "status": "success",
            "conversation_id": state["conversation_id"],
            "original_message": state["message"],
            "extracted_preferences": preferences,
            "recommendation_result": result,
            "nlu_source": state.get("nlu_source"),
        }
    }


def ask_for_clarification(state: AgentState):
    return {
        "status": "clarification_required",
        "response": state["response"]
    }


def build_agent(db: Session):
    workflow = StateGraph(AgentState)

    workflow.add_node("understand", understand_request)
    workflow.add_node("validate", validate_request)

    workflow.add_node(
        "discover",
        lambda state: discover_food(state, db)
    )

    workflow.add_node("clarification", ask_for_clarification)

    workflow.add_edge(START, "understand")
    workflow.add_edge("understand", "validate")

    workflow.add_conditional_edges(
        "validate",
        route_request,
        {
            "discovery": "discover",
            "clarification": "clarification"
        }
    )

    workflow.add_edge("discover", END)
    workflow.add_edge("clarification", END)

    return workflow.compile()


class AgentRequest(BaseModel):
    message: str = Field(min_length=3, max_length=1000)

    conversation_id: str | None = Field(
        default=None,
        max_length=100
    )


@router.post("/chat")
def chat_with_agent(
    request: AgentRequest,
    db: Session = Depends(get_db)
):
    conversation_id = request.conversation_id or str(uuid.uuid4())

    previous_preferences = get_previous_preferences(
        db,
        conversation_id
    )

    agent = build_agent(db)

    result = agent.invoke({
        "message": request.message,
        "conversation_id": conversation_id,
        "previous_preferences": previous_preferences,
    })

    response = result["response"]

    save_conversation(
        db=db,
        conversation_id=conversation_id,
        message=request.message,
        preferences=result.get(
            "preferences",
            previous_preferences
        ),
        response=response
    )

    return response
