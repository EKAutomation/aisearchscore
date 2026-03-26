import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

PROMPT_TEMPLATES = {
    "recommendation": "What are the best {keyword} in 2025? Please provide specific recommendations with reasons.",
    "comparison": "Compare the top {keyword}. Which ones are best and why?",
    "review": "What do users and experts say about {keyword}? Which ones have the best reputation?",
}

SCORE_WEIGHTS = {
    "citation_frequency": 0.30,
    "mention_frequency": 0.25,
    "sentiment": 0.20,
    "position": 0.15,
    "audit_readiness": 0.10,
}

AI_ENGINES = {
    "chatgpt": {"name": "ChatGPT", "icon": "🟢", "enabled": True},
    "perplexity": {"name": "Perplexity", "icon": "🔵", "enabled": True},
    "claude": {"name": "Claude", "icon": "🟠", "enabled": True},
    "gemini": {"name": "Gemini", "icon": "🔴", "enabled": True},
}
