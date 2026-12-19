import asyncio
from uuid import UUID

import httpx

from morio.config import setting


async def deliver(key: UUID, owner: str, name: str, args: str) -> None:
    auth = None
    if name == "apply_leave":
        url = setting("HR_LEAVE_URL")
        token = setting("HR_TOKEN")
        payload = {"employee_id": owner, "request": args}
    elif name == "raise_it_ticket":
        url = setting("JIRA_URL").rstrip("/") + "/rest/api/3/issue"
        token = setting("JIRA_TOKEN")
        auth = httpx.BasicAuth(setting("JIRA_EMAIL"), token)
        payload = {
            "fields": {
                "project": {"key": setting("JIRA_PROJECT")},
                "issuetype": {"name": "Task"},
                "summary": args[:200],
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": f"{owner}: {args}"}],
                        }
                    ],
                },
            }
        }
    elif name == "send_slack_message":
        channel, _, message = args.partition(" ")
        if channel != setting("SLACK_CHANNEL") or not channel or not message.strip():
            raise ValueError
        url = "https://slack.com/api/chat.postMessage"
        token = setting("SLACK_TOKEN")
        payload = {
            "channel": channel,
            "text": message,
            "mrkdwn": False,
            "unfurl_links": False,
            "unfurl_media": False,
        }
    else:
        raise ValueError
    if not url.startswith("https://") or not token:
        raise ValueError
    headers = {"Idempotency-Key": str(key)}
    if auth is None:
        headers["Authorization"] = "Bearer " + token
    async with asyncio.timeout(12), httpx.AsyncClient(timeout=10) as client:
        response = await client.post(url, headers=headers, auth=auth, json=payload)
        response.raise_for_status()
        if name == "send_slack_message" and response.json().get("ok") is not True:
            raise ValueError
