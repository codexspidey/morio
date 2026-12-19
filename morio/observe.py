import json
import logging
import time
from contextvars import ContextVar
from functools import lru_cache
from uuid import uuid4

import redis.asyncio as redis
from fastapi import HTTPException
from opentelemetry import trace
from redis.exceptions import RedisError

from morio.config import production, redis_options, setting
from morio.monitor import aggregate

if endpoint := setting("OTLP_ENDPOINT"):
    if production() and not endpoint.startswith("https://"):
        raise ValueError("Use HTTPS for OTLP")
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": "morio"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    trace.set_tracer_provider(provider)

tracer = trace.get_tracer("morio.chat")


@lru_cache(maxsize=1)
def redis_client() -> redis.Redis:
    return redis.from_url(
        **redis_options(),
        decode_responses=True,
        socket_timeout=2,
        socket_connect_timeout=2,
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
    n = await redis_client().eval(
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
            "status": 500,
            "quota_errors": 0,
            "stream_error": False,
            "usd": 0.0,
            "cost_complete": True,
        }

        async def observe_status(message):
            if message["type"] == "http.response.start":
                stats["status"] = message["status"]
            await send(message)

        token = usage.set(stats)
        with tracer.start_as_current_span("morio.request") as span:
            try:
                await self.app(scope, receive, observe_status)
            finally:
                stats["latency_ms"] = 1000 * (time.monotonic() - start)
                span.set_attributes(stats)
                logger.info(json.dumps(stats))
                usage.reset(token)
                if production() and scope["path"] not in {"/health", "/ready"}:
                    try:
                        await aggregate(redis_client(), stats, int(time.time()))
                    except RedisError:
                        logger.error('{"event":"metrics_unavailable"}')
