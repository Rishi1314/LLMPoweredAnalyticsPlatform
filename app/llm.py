"""
app/llm.py
Thin async wrapper around the Anthropic Claude API.

We call the raw httpx endpoint rather than the anthropic SDK so there are
zero additional SDK dependencies, and so the API call is completely
transparent to interviewers reading the code.
"""
import logging

import httpx

from app.config import ANTHROPIC_API_KEY, CLAUDE_MODEL

logger = logging.getLogger(__name__)

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = """You are an expert data analyst embedded in an analytics platform.
You have access to the following quarterly metrics: revenue, active users, churn rate,
average order value, conversion rate, page views, and support tickets across Q1–Q4 2024.

Answer complex analytical questions with depth and clarity.
Keep responses concise but insightful — aim for 2–4 paragraphs.
Always ground your reasoning in data when specific figures are mentioned."""


async def ask_claude(query: str) -> str:
    """
    Sends a query to Claude and returns the text response.
    Raises httpx.HTTPStatusError on non-2xx responses.
    """
    headers = {
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": CLAUDE_MODEL,
        "max_tokens": 1024,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": query}],
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(ANTHROPIC_URL, headers=headers, json=payload)
        response.raise_for_status()

    data = response.json()
    # Claude returns content as a list of typed blocks; we want the first text block.
    text_blocks = [b["text"] for b in data["content"] if b["type"] == "text"]
    return "\n".join(text_blocks)
