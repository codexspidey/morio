import json
import math
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from morio import retrieval


@pytest.mark.asyncio
@pytest.mark.parametrize("key", ["gemini-key", None, ""])
async def test_embedding(monkeypatch, key):
    monkeypatch.setenv("MORIO_API_KEY", "chat-key")
    monkeypatch.setenv("MORIO_EMBED_MODEL", "gemini/gemini-embedding-001")
    if key is None:
        monkeypatch.delenv("MORIO_EMBED_API_KEY", raising=False)
    else:
        monkeypatch.setenv("MORIO_EMBED_API_KEY", key)
    provider = AsyncMock(
        return_value=SimpleNamespace(data=[{"embedding": [3, 4] + [0] * 1534}])
    )
    monkeypatch.setattr(retrieval.litellm, "aembedding", provider)
    vector = json.loads(await retrieval.embed("query"))
    provider.assert_awaited_once_with(
        model="gemini/gemini-embedding-001",
        input=["query"],
        api_key="chat-key" if key is None else key,
        dimensions=1536,
        num_retries=0,
    )
    assert len(vector) == 1536
    assert math.hypot(*vector) == pytest.approx(1)
    assert vector[:2] == pytest.approx([0.6, 0.8])


@pytest.mark.asyncio
async def test_wrong_dimensions(monkeypatch):
    provider = AsyncMock(return_value=SimpleNamespace(data=[{"embedding": [1] * 3072}]))
    monkeypatch.setattr(retrieval.litellm, "aembedding", provider)
    with pytest.raises(
        ValueError, match="Expected 1536 embedding dimensions, got 3072"
    ):
        await retrieval.embed("query")
