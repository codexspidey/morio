"""Bounded, read-only chat load probe."""

import argparse
import asyncio
import json
import math
import time
from uuid import uuid4

import httpx

from morio.config import setting


async def run(count: int, workers: int) -> int:
    url = setting("LOAD_URL", "http://127.0.0.1:8000/chat")
    token = setting("LOAD_TOKEN")
    if not token or min(count, workers) < 1 or workers > 100:
        raise SystemExit(
            "Set MORIO_LOAD_TOKEN and positive counts with at most 100 workers"
        )
    question = setting("LOAD_QUESTION", "What is the annual leave?")
    if not question.strip() or question.lstrip().startswith("/"):
        raise SystemExit("Use a read-only policy question")
    durations: list[float] = []
    async with httpx.AsyncClient(
        timeout=90, headers={"Authorization": "Bearer " + token}
    ) as client:

        async def worker(n: int) -> None:
            for _ in range(n, count, workers):
                start = time.monotonic()
                try:
                    response = await client.post(
                        url,
                        json={
                            "question": f"{question} (reference {uuid4().hex})"
                        },
                    )
                    response.raise_for_status()
                    if (
                        "event: done" in response.text
                        and "event: token" in response.text
                        and "event: error" not in response.text
                    ):
                        durations.append(time.monotonic() - start)
                except httpx.HTTPError:
                    continue

        begin = time.monotonic()
        await asyncio.gather(*(worker(i) for i in range(min(count, workers))))
        elapsed = time.monotonic() - begin
    durations.sort()
    print(
        json.dumps(
            {
                "requests": count,
                "workers": workers,
                "errors": count - len(durations),
                "success_per_second": len(durations) / elapsed,
                "p95_seconds": durations[math.ceil(0.95 * len(durations)) - 1]
                if durations
                else None,
            }
        )
    )
    return int(len(durations) != count)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args.requests, args.workers)))
