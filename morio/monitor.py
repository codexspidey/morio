"""Aggregate request counters in a dedicated Redis database. Never send user data."""

import asyncio
import json
import logging
import math
import time
from urllib.parse import urlsplit

import httpx
from redis.asyncio import Redis
from redis.exceptions import RedisError

from morio.config import setting

logger = logging.getLogger("morio.monitor")
logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)


def validate_monitor() -> None:
    url = urlsplit(setting("ALERT_URL"))
    budget = float(setting("DAILY_BUDGET_USD", "0"))
    if (
        url.scheme != "https"
        or not url.hostname
        or not math.isfinite(budget)
        or budget <= 0
    ):
        raise ValueError("Set HTTPS alert destination and positive daily budget")


async def aggregate(cache: Redis, stats: dict, now: int) -> None:
    minute = f"morio:minute:{now // 60}"
    day = f"morio:day:{now // 86400}"
    async with cache.pipeline() as pipe:
        pipe.hincrby(minute, "requests", 1)
        pipe.hincrby(
            minute, "errors", int(stats["status"] >= 500 or stats["stream_error"])
        )
        pipe.hincrby(minute, "slow", int(stats["latency_ms"] > 30000))
        pipe.hincrby(minute, "quota", stats["quota_errors"])
        pipe.expire(minute, 900)
        pipe.hincrbyfloat(day, "usd", stats["usd"])
        pipe.hincrby(day, "incomplete", int(not stats["cost_complete"]))
        pipe.expire(day, 172800)
        await pipe.execute()


async def snapshot(cache: Redis, now: int) -> dict:
    async with cache.pipeline(transaction=False) as pipe:
        for offset in range(5):
            pipe.hgetall(f"morio:minute:{now // 60 - offset}")
        pipe.hgetall(f"morio:day:{now // 86400}")
        *minutes, day = await pipe.execute()
    return {
        **{
            k: sum(int(m.get(k, 0)) for m in minutes)
            for k in ("requests", "errors", "slow", "quota")
        },
        "daily_usd": float(day.get("usd", 0)),
        "incomplete": int(day.get("incomplete", 0)),
    }


def incidents(data: dict, budget: float) -> list[str]:
    flags = []
    for key in ("errors", "slow"):
        if data[key] > data["requests"] * 0.05:
            flags.append(key)
    if data["quota"] >= 2:
        flags.append("quota")
    if data["daily_usd"] >= budget * 0.8:
        flags.append("daily_cost")
    return flags


async def notify(flags: list[str], data: dict) -> None:
    async with httpx.AsyncClient(timeout=5) as client:
        response = await client.post(
            setting("ALERT_URL"),
            json={"service": "morio", "alerts": flags, "metrics": data},
        )
        response.raise_for_status()


async def monitor(cache: Redis) -> None:
    budget = float(setting("DAILY_BUDGET_USD"))
    sent: dict[str, float] = {}
    while True:
        try:
            data = await snapshot(cache, int(time.time()))
            logger.info(json.dumps(data))
            flags = incidents(data, budget)
        except RedisError:
            data, flags = {}, ["metrics_unavailable"]
        due = [flag for flag in flags if time.monotonic() >= sent.get(flag, 0)]
        if due:
            try:
                async with asyncio.timeout(10):
                    await notify(due, data)
                sent.update(dict.fromkeys(due, time.monotonic() + 900))
            except (httpx.HTTPError, TimeoutError, httpx.InvalidURL):
                logger.error('{"event":"alert_delivery_failed"}')
        await asyncio.sleep(60)
