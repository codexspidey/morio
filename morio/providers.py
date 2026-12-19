import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import litellm

from morio.config import setting
from morio.observe import record, usage


async def attempt[T](
    call: Callable[[str, str], Awaitable[T]], model: str, key: str, *, chat: bool
) -> T:
    fallback = setting("FALLBACK_MODEL") if chat else ""
    timeout = float(setting("PROVIDER_TIMEOUT", "25"))
    if not 0 < timeout <= 120:
        raise ValueError("Invalid provider timeout")
    for index in range(2):
        try:
            async with asyncio.timeout(timeout):
                return await call(model, key)
        except (
            TimeoutError,
            litellm.Timeout,
            litellm.RateLimitError,
            litellm.APIConnectionError,
            litellm.ServiceUnavailableError,
            litellm.InternalServerError,
        ) as exc:
            stats = usage.get(None)
            if stats is not None:
                stats["quota_errors"] += int(isinstance(exc, litellm.RateLimitError))
                stats["cost_complete"] = False
            if index:
                raise
            if fallback:
                model, key = fallback, setting("FALLBACK_API_KEY", key)
            await asyncio.sleep(0.25)
    raise RuntimeError("Provider attempts exhausted")


async def complete(model: str, messages: list[dict], *, stream: bool = False) -> str:
    async def call(name: str, key: str) -> str:
        options: dict[str, Any] = {}
        if stream:
            options.update(
                stream=True,
                stream_options={"include_usage": True},
                max_tokens=800,
                temperature=0,
            )
        response = await litellm.acompletion(
            model=name, api_key=key, messages=messages, num_retries=0, **options
        )
        if not stream:
            record(response)
            return response.choices[0].message.content
        # Buffer each attempt separately so a failed prefix cannot enter the answer.
        parts = []
        async for chunk in response:
            if getattr(chunk, "usage", None):
                record(chunk)
            if chunk.choices:
                parts.append(chunk.choices[0].delta.content or "")
        return "".join(parts)

    return await attempt(call, model, setting("API_KEY"), chat=True)
