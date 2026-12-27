import logging
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.config import GOOGLE_API_KEY, GOOGLE_MODEL

logger = logging.getLogger(__name__)

llm = None
if GOOGLE_API_KEY:
    try:
        llm = ChatGoogleGenerativeAI(
            model=GOOGLE_MODEL,
            google_api_key=GOOGLE_API_KEY,
            temperature=0,
            max_retries=2,
            timeout=30,
        )
    except Exception:
        logger.exception("Failed to initialize Gemini LLM; falling back to rule-based NLU.")
        llm = None
else:
    logger.warning("GOOGLE_API_KEY is missing. Running with rule-based NLU fallback.")
