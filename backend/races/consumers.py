"""The browser's WebSocket (/ws)."""
import asyncio
import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings

from accounts import sessions
from races.engine.manager import RoomManager
from races.engine.ports import User
from races.protocol import BadMessage, parse_message
from races.store import in_thread

log = logging.getLogger("game")


class LoggedInOnly:
    """Refuses the connection before it becomes a WebSocket: 403 for other sites' pages, 401 for
    guests. Puts the player in the scope."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        headers = {name: value.decode("latin-1") for name, value in scope["headers"]}
        if scope["path"] != "/ws":
            return await self.refuse(receive, send, 404, "not found")
        if headers.get(b"origin") not in settings.ALLOWED_ORIGINS:
            return await self.refuse(receive, send, 403, "origin not allowed")
        try:
            session = await in_thread(sessions.find, headers.get(b"cookie", ""))
        except Exception:
            log.exception("could not check a session")
            return await self.refuse(receive, send, 500, "something went wrong")
        if not session:
            return await self.refuse(receive, send, 401, "not logged in")
        await self.app(scope | {"user": User(str(session.user_id), session.user.username)}, receive, send)

    @staticmethod
    async def refuse(receive, send, status: int, reason: str) -> None:
        await receive()  # websocket.connect
        body = json.dumps({"error": reason}).encode()
        headers = [(b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(body)).encode())]
        await send({"type": "websocket.http.response.start", "status": status, "headers": headers})
        await send({"type": "websocket.http.response.body", "body": body})


class PlayerConsumer(AsyncWebsocketConsumer):
    """Passes messages between one browser and the room manager. It is also the manager's Socket:
    rooms never wait for a slow browser, because send() only puts the message in a queue."""

    def __init__(self, *args, manager: RoomManager, **kwargs):
        super().__init__(*args, **kwargs)
        self.manager = manager

    async def dispatch(self, message):
        # Channels would first check database connections in a shared thread. Nothing here uses the
        # database, and Submit times must not depend on a queue.
        await getattr(self, message["type"].replace(".", "_"))(message)

    async def connect(self):
        self.outbox: asyncio.Queue[str | tuple[int, str]] = asyncio.Queue()
        self.is_open = True
        await self.accept()
        self.writer = asyncio.create_task(self.write())
        self.manager.connect(self.scope["user"], self)

    async def receive(self, text_data=None, bytes_data=None):
        at = self.manager.clock.now()
        try:
            message = parse_message(text_data)
        except BadMessage as bad:
            return self.send(json.dumps(bad.reply))
        self.manager.handle(self.scope["user"], message, at)

    async def disconnect(self, code):
        self.is_open = False
        self.manager.disconnect(self.scope["user"], self)
        self.writer.cancel()

    # ------------------------------------------------------------------ the manager's Socket

    def send(self, data: str) -> None:
        if self.is_open:
            self.outbox.put_nowait(data)

    def close(self, code: int, reason: str) -> None:
        """After the messages already in the queue."""
        if self.is_open:
            self.is_open = False
            self.outbox.put_nowait((code, reason))

    async def write(self) -> None:
        try:
            while True:
                item = await self.outbox.get()
                if isinstance(item, tuple):
                    return await self.base_send({"type": "websocket.close", "code": item[0], "reason": item[1]})
                await self.base_send({"type": "websocket.send", "text": item})
        except Exception:
            self.is_open = False  # the browser is gone; the disconnect event follows
