import asyncio
import websockets
from api.kp_parser import FALLBACK_MOVIES
from server.handlers import handle_client
from server.state import db


async def main():
    await db.init_db()
    await db.save_movies_bulk(FALLBACK_MOVIES)
    async with websockets.serve(
        handle_client,
        "0.0.0.0",
        8765,
        ping_interval=20,
        ping_timeout=20,
    ):
        print("[Сервер] CineSync-Online запущен на ws://0.0.0.0:8765")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
