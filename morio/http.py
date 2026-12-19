from urllib.parse import urlsplit

from starlette.datastructures import MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from morio.config import production, setting

MAX_BODY = 65536


def origins() -> list[str]:
    allowed = [s.strip() for s in setting("CORS_ORIGINS").split(",") if s.strip()]
    for origin in allowed:
        url = urlsplit(origin)
        if (
            url.scheme not in ({"https"} if production() else {"https", "http"})
            or not url.hostname
            or "*" in origin
            or url.username is not None
            or origin != f"{url.scheme}://{url.netloc}"
        ):
            raise ValueError("Expected exact CORS origins")
    return allowed


class HTTPPolicy:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secure(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Cache-Control"] = "no-store"
                headers["Content-Security-Policy"] = (
                    "frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
                )
                if production():
                    headers["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        # Bound chunked bodies before validation or any side effect.
        body = bytearray()
        while True:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            data = part.get("body", b"")
            if len(body) + len(data) > MAX_BODY:
                await Response(status_code=413)(scope, receive, secure)
                return
            body.extend(data)
            if not part.get("more_body"):
                break

        pending = True

        async def replay() -> Message:
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body)}
            return await receive()

        await self.app(scope, replay, secure)
