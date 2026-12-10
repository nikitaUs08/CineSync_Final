import json
import websockets
from websockets.asyncio.server import ServerConnection
from server.state import ONLINE_USERS, ROOMS, Room


async def safe_send(ws: ServerConnection, payload: dict) -> None:
    try:
        await ws.send(json.dumps(payload, ensure_ascii=False))
    except (websockets.exceptions.ConnectionClosed, Exception):
        pass


async def broadcast_room(room: Room, payload: dict) -> None:
    for ws in list(room.users.values()):
        await safe_send(ws, payload)


async def broadcast_lobby_rooms() -> None:
    rooms_payload = {
        "action": "rooms_list",
        "rooms": [r.to_lobby_dict() for r in ROOMS.values()],
    }
    for ws, info in list(ONLINE_USERS.items()):
        if info.get("username") and not info.get("room"):
            await safe_send(ws, rooms_payload)
