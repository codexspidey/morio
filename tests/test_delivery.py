import json
from uuid import uuid4

import asyncpg
import httpx
import pytest
from fastapi import HTTPException

from morio.auth import User
from morio.config import setting
from morio.tools import approve


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tool,args,status",
    [
        ("apply_leave", "tomorrow", 200),
        ("raise_it_ticket", "keyboard", 201),
        ("send_slack_message", "C123 hello", 200),
        ("send_slack_message", "C123 rejected", 502),
    ],
)
async def test_dispatch_once(monkeypatch, running_db, tool, args, status):
    for k, v in {
        "AUTH_MODE": "oidc",
        "TOOL_MODE": "live",
        "HR_LEAVE_URL": "https://hr.example/leave",
        "HR_TOKEN": "hr",
        "JIRA_URL": "https://jira.example",
        "JIRA_TOKEN": "jira",
        "JIRA_EMAIL": "it@example.org",
        "JIRA_PROJECT": "IT",
        "SLACK_CHANNEL": "C123",
        "SLACK_TOKEN": "bot",
    }.items():
        monkeypatch.setenv("MORIO_" + k, v)
    calls = []
    user = User(str(uuid4()), 1)
    key = uuid4()

    async def provider(self, request, **kwargs):
        calls.append(request)
        assert request.headers["Idempotency-Key"] == str(key)
        payload = json.loads(request.content)
        if tool == "apply_leave":
            assert payload == {"employee_id": user.id, "request": args}
        elif tool == "raise_it_ticket":
            assert payload["fields"]["project"]["key"] == "IT"
        else:
            assert payload["channel"] == "C123"
        return httpx.Response(200, json={"ok": status != 502}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", provider)
    conn = await asyncpg.connect(setting("DATABASE_URL"))
    try:
        await conn.execute(
            "insert into audit(id,owner,level,tool,args,status,backend) values($1,$2,1,$3,$4,'pending','live')",
            key,
            user.id,
            tool,
            args,
        )
        if status == 502:
            for code in (502, 409):
                with pytest.raises(HTTPException) as exc:
                    await approve(key, user)
                assert exc.value.status_code == code
        else:
            assert (
                await approve(key, user)
                == await approve(key, user)
                == {"approved": str(key)}
            )
        assert len(calls) == 1
    finally:
        await conn.execute("delete from audit where id=$1", key)
        await conn.close()
