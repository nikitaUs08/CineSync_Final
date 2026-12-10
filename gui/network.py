import asyncio
import json
from typing import Awaitable, Callable
import websockets
from .config import SERVER_URL

MessageHandler = Callable[[dict], Awaitable[None]]


class ServerConnection:
    def __init__(self, on_message: MessageHandler):
        self._on_message = on_message
        self._ws = None
        self._listen_task = None
        self.last_error = ""

    async def ensure_connected(self) -> bool:
        if self._ws is not None:
            return True
        try:
            self._ws = await websockets.connect(SERVER_URL)
            self._listen_task = asyncio.create_task(self._listen())
            return True
        except Exception as e:
            self.last_error = str(e)
            return False

    async def send(self, payload: dict) -> bool:
        if not await self.ensure_connected():
            return False
        try:
            await self._ws.send(json.dumps(payload, ensure_ascii=False))
            return True
        except Exception as e:
            self.last_error = str(e)
            self._ws = None
            return False

    async def _listen(self):
        try:
            async for raw in self._ws:
                await self._on_message(json.loads(raw))
        except Exception:
            self._ws = None
