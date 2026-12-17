import json
import logging
import time
from contextvars import ContextVar
from uuid import uuid4

import redis.asyncio as redis
from fastapi import HTTPException
from opentelemetry import trace

from morio.config import setting

tracer = trace.get_tracer("morio.chat")
cache = redis.from_url(
    setting("REDIS_URL", "redis://localhost"), decode_responses=True, socket_timeout=2
)
logger = logging.getLogger("morio.requests")
logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)
usage: ContextVar[dict] = ContextVar("usage")


def record(response: object) -> None:
    stats = usage.get(None)
    if stats is not None:
        stats["tokens"] += response.usage.total_tokens
        cost = response._hidden_params.get("response_cost")
        if cost is None:
            stats["cost_complete"] = False
        else:
            stats["usd"] += float(cost)


async def limit(owner: str) -> None:
    n = await cache.eval(
        "local n=redis.call('incr',KEYS[1]); if n==1 then redis.call('expire',KEYS[1],60) end; return n",
        1,
        "limit:" + owner,
    )
    if n > 60:
        raise HTTPException(429)


class Observe:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start = time.monotonic()
        stats = {
            "request_id": str(uuid4()),
            "tokens": 0,
            "usd": 0.0,
            "cost_complete": True,
        }
        token = usage.set(stats)
        with tracer.start_as_current_span("morio.request") as span:
            try:
                await self.app(scope, receive, send)
            finally:
                stats["latency_ms"] = 1000 * (time.monotonic() - start)
                span.set_attributes(stats)
                logger.info(json.dumps(stats))
                usage.reset(token)
