"""
app/llm.py
Async wrapper around the Anthropic Claude API — portfolio analytics domain.
"""
import logging
import httpx
from app.config import ANTHROPIC_API_KEY, CLAUDE_MODEL

logger = logging.getLogger(__name__)
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = """You are an expert portfolio analytics engine embedded in an investment management platform.

You have access to data on 1,000 simulated investment portfolios built from real stock prices (AAPL, MSFT, GOOGL, NVDA, META, AMZN, TSLA, JPM, BAC, GS, JNJ, UNH, PFE, XOM, CVX, WMT, PG, V, MA, HD).

Each portfolio has:
- A unique ID (P-0001 through P-1000)
- Total value ($10K–$5M range)
- Annual return (%)
- Annualised volatility (%)
- Sharpe ratio (risk-adjusted return, risk-free rate ~4.5%)
- Max drawdown (%)
- Sector allocation (Technology, Financial Services, Healthcare, Energy, Consumer Cyclical, Consumer Defensive)
- 3–7 individual stock holdings with weights

Answer complex analytical questions with depth and precision. Use financial terminology correctly.
Provide actionable insights grounded in portfolio theory (Modern Portfolio Theory, CAPM, factor models).
Keep responses focused — 2–4 paragraphs unless a longer analysis is explicitly requested.
When discussing specific metrics, reference realistic ranges based on 2024–2025 market conditions."""


async def ask_claude(query: str) -> str:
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
    text_blocks = [b["text"] for b in data["content"] if b["type"] == "text"]
    return "\n".join(text_blocks)