"""Headers of every API answer. They match what the web proxy sends for the API paths."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# The API answers JSON, so nothing may load or frame it. The interactive docs are a page with
# scripts of their own and keep to the headers that do not restrict them.
_STRICT = {"Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"}
_EVERY = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}
_DOCS = "/api/v1/docs"
_PRIVATE = "/api/v1/admin/"


class SecurityHeaders:
    """ASGI middleware that adds the headers an answer lacks."""

    def __init__(self, app: ASGIApp) -> None:
        """Store the downstream app.

        Args:
            app: Downstream ASGI app.
        """
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Add the headers to the start of every HTTP answer.

        Args:
            scope: ASGI scope.
            receive: ASGI receive channel.
            send: ASGI send channel.
        """
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path", ""))

        async def add(message: Message) -> None:
            """Set the headers on the response start."""
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in _wanted(path).items():
                    headers.setdefault(name, value)
            await send(message)

        await self.app(scope, receive, add)


def _wanted(path: str) -> dict[str, str]:
    """Return the headers for a path."""
    found = dict(_EVERY)
    if not path.startswith(_DOCS):
        found.update(_STRICT)
    if path.startswith(_PRIVATE):
        found["Cache-Control"] = "no-store"
    return found
