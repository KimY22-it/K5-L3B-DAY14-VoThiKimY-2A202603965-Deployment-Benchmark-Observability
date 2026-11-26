"""Track the shared daily LLM budget in Redis."""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from .config import settings
from .redis_client import r

# Reference prices in USD per 1,000 tokens.
PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _daily_budget_key(now: datetime) -> str:
    return f"agent:cost:{now.date().isoformat()}"


def check_budget() -> None:
    key = _daily_budget_key(datetime.now(timezone.utc))
    spent = float(r.get(key) or 0)
    if spent >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exhausted")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    cost = (input_tokens * PRICE_INPUT_PER_1K + output_tokens * PRICE_OUTPUT_PER_1K) / 1000
    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    key = _daily_budget_key(now)
    with r.pipeline() as pipe:
        pipe.incrbyfloat(key, cost)
        pipe.expireat(key, midnight)
        pipe.execute()
    return cost
