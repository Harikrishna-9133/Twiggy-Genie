import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

load_dotenv(BASE_DIR / ".env")

RESTAURANTS_FILE = DATA_DIR / "restaurants.json"
DISHES_FILE = DATA_DIR / "dishes.json"
INTENTS_FILE = DATA_DIR / "intents.json"

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_MODEL = os.getenv("GOOGLE_MODEL", "gemini-3.5-flash-lite")

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

MCP_RESOURCE_URL = os.getenv("MCP_RESOURCE_URL", "http://127.0.0.1:8000")
MCP_ISSUER_URL = os.getenv("MCP_ISSUER_URL", "https://twiggy-genie.local")
MCP_ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("MCP_ALLOWED_HOSTS", "").split(",")
    if h.strip()
]

# Order & safety policies
MAX_QUANTITY_PER_DISH = int(os.getenv("MAX_QUANTITY_PER_DISH", "20"))
HIGH_VALUE_ORDER_THRESHOLD = float(os.getenv("HIGH_VALUE_ORDER_THRESHOLD", "2000"))
CONFIRMATION_TTL_MINUTES = int(os.getenv("CONFIRMATION_TTL_MINUTES", "5"))
DEFAULT_DELIVERY_BUFFER_MINUTES = int(os.getenv("DEFAULT_DELIVERY_BUFFER_MINUTES", "10"))
AVG_DELIVERY_SPEED_KMPH = float(os.getenv("AVG_DELIVERY_SPEED_KMPH", "22.0"))

# Background order lifecycle simulator
SIMULATOR_ENABLED = os.getenv("SIMULATOR_ENABLED", "true").lower() in ("1", "true", "yes")
SIMULATOR_INTERVAL_SECONDS = int(os.getenv("SIMULATOR_INTERVAL_SECONDS", "15"))
SIMULATOR_STEP_SECONDS = int(os.getenv("SIMULATOR_STEP_SECONDS", "45"))
