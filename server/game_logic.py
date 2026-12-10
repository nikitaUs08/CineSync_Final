import asyncio
from websockets.asyncio.server import ServerConnection
from api.kp_parser import FALLBACK_MOVIES, fetch_movies_from_kp, fetch_reviews_from_kp
from server.state import ONLINE_USERS, ROOMS, Room, db
from server.transport import broadcast_lobby_rooms, broadcast_room


async def ensure_movies_with_reviews(room: Room, limit: int = 15) -> list[dict]:
    genres = room.selected_genres
    if not genres:
        combined = set()
        for g_list in room.user_genres.values():
            combined.update(g_list)
        genres = list(combined)

    movies = await db.get_movies_filtered(
        genres=genres,
        mode=room.genre_mode,
        min_year=room.min_year,
        exclude_ids=room.seen_movie_ids,
        limit=limit,
    )

    if len(movies) < 5:
        fetched = await fetch_movies_from_kp(genres=genres, min_year=room.min_year, limit=25)
        if fetched:
            await db.save_movies_bulk(fetched)
            movies = await db.get_movies_filtered(
                genres=genres,
                mode=room.genre_mode,
                min_year=room.min_year,
                exclude_ids=room.seen_movie_ids,
                limit=limit,
            )

    if not movies:
        movies = await db.get_movies_filtered(
            genres=[],
            mode="OR",
            min_year=0,
            exclude_ids=room.seen_movie_ids,
            limit=limit,
        )
    if not movies:
        await db.save_movies_bulk(FALLBACK_MOVIES)
        movies = [dict(m) for m in FALLBACK_MOVIES if m["kp_id"] not in room.seen_movie_ids][:limit]
        if not movies:
            movies = [dict(m) for m in FALLBACK_MOVIES]

    async def attach_reviews(movie: dict):
        cached = await db.get_reviews(movie["kp_id"])
        if not cached:
            cached = await fetch_reviews_from_kp(movie["kp_id"])
            await db.save_reviews(movie["kp_id"], cached)
        movie["reviews"] = cached

    await asyncio.gather(*(attach_reviews(m) for m in movies))
    return movies


def calculate_top_movies(room: Room, top_n: int = 3) -> list[dict]:
    scored = []
    for m in room.deck:
        mid = m["kp_id"]
        likes = sum(1 for v in room.swipes.get(mid, {}).values() if v)
        scored.append((likes, m["rating"], m))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)

    top_movies = []
    for likes, _, m in scored[:top_n]:
        item = dict(m)
        item["likes_count"] = likes
        item["total_users"] = len(room.users)
        top_movies.append(item)
    return top_movies


async def remove_user_from_room(ws: ServerConnection) -> None:
    info = ONLINE_USERS.get(ws)
    if not info or not info.get("room"):
        return
    room_name = info["room"]
    username = info["username"]
    info["room"] = None

    room = ROOMS.get(room_name)
    if not room:
        return

    room.users.pop(username, None)
    room.user_genres.pop(username, None)
    room.ready_users.discard(username)
    room.finished_users.discard(username)
    room.blitz_votes.pop(username, None)

    if not room.users:
        ROOMS.pop(room_name, None)
    else:
        if room.host == username:
            room.host = next(iter(room.users.keys()))
        await broadcast_room(room, room.to_state_dict())

    await broadcast_lobby_rooms()
