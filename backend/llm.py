from langchain_google_genai import ChatGoogleGenerativeAI
from backend.config import GOOGLE_API_KEY, GOOGLE_MODEL

if not GOOGLE_API_KEY:
    raise ValueError(
        "GOOGLE_API_KEY is missing. Check your .env file."
    )

llm = ChatGoogleGenerativeAI(
    model=GOOGLE_MODEL,
    google_api_key=GOOGLE_API_KEY,
    temperature=0,
    max_retries=2,
    timeout=30,
)