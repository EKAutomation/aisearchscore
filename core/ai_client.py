"""AI Engine API clients for querying ChatGPT, Perplexity, Claude, and Gemini."""

import httpx
import asyncio
from dataclasses import dataclass
from config import OPENAI_API_KEY, PERPLEXITY_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY


@dataclass
class AIResponse:
    engine: str
    prompt: str
    response_text: str
    success: bool
    error: str | None = None


async def query_chatgpt(prompt: str) -> AIResponse:
    """Send prompt to OpenAI ChatGPT API."""
    if not OPENAI_API_KEY:
        return AIResponse("chatgpt", prompt, "", False, "API key not configured")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.7,
                    "max_tokens": 1500,
                },
            )
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"]
            return AIResponse("chatgpt", prompt, text, True)
    except Exception as e:
        return AIResponse("chatgpt", prompt, "", False, str(e))


async def query_perplexity(prompt: str) -> AIResponse:
    """Send prompt to Perplexity API."""
    if not PERPLEXITY_API_KEY:
        return AIResponse("perplexity", prompt, "", False, "API key not configured")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.perplexity.ai/chat/completions",
                headers={
                    "Authorization": f"Bearer {PERPLEXITY_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "sonar",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 1500,
                },
            )
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"]
            return AIResponse("perplexity", prompt, text, True)
    except Exception as e:
        return AIResponse("perplexity", prompt, "", False, str(e))


async def query_claude(prompt: str) -> AIResponse:
    """Send prompt to Anthropic Claude API."""
    if not ANTHROPIC_API_KEY:
        return AIResponse("claude", prompt, "", False, "API key not configured")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "claude-haiku-4-20250414",
                    "max_tokens": 1500,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
            data = response.json()
            text = data["content"][0]["text"]
            return AIResponse("claude", prompt, text, True)
    except Exception as e:
        return AIResponse("claude", prompt, "", False, str(e))


async def query_gemini(prompt: str) -> AIResponse:
    """Send prompt to Google Gemini API."""
    if not GEMINI_API_KEY:
        return AIResponse("gemini", prompt, "", False, "API key not configured")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}",
                headers={"Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1500},
                },
            )
            response.raise_for_status()
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return AIResponse("gemini", prompt, text, True)
    except Exception as e:
        return AIResponse("gemini", prompt, "", False, str(e))


ENGINE_MAP = {
    "chatgpt": query_chatgpt,
    "perplexity": query_perplexity,
    "claude": query_claude,
    "gemini": query_gemini,
}


async def query_all_engines(prompt: str, engines: list[str] | None = None) -> list[AIResponse]:
    """Query multiple AI engines concurrently."""
    if engines is None:
        engines = list(ENGINE_MAP.keys())

    tasks = [ENGINE_MAP[engine](prompt) for engine in engines if engine in ENGINE_MAP]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    processed = []
    for r in results:
        if isinstance(r, Exception):
            processed.append(AIResponse("unknown", prompt, "", False, str(r)))
        else:
            processed.append(r)

    return processed
