import json
import random
import websockets
from websockets.asyncio.server import ServerConnection
from server.game_logic import (
    calculate_top_movies,
    ensure_movies_with_reviews,
    remove_user_from_room,
)
from server.state import ONLINE_USERS, ROOMS, Room, db
from server.transport import broadcast_lobby_rooms, broadcast_room, safe_send


async def handle_client(ws: ServerConnection):
    ONLINE_USERS[ws] = {"username": None, "favorite_genres": [], "room": None}
    try:
        async for raw_msg in ws:
            try:
                data = json.loads(raw_msg)
            except json.JSONDecodeError:
                continue

            action = data.get("action")
            info = ONLINE_USERS[ws]

            if action == "register":
                ok, msg = await db.register_user(
                    data.get("username", ""),
                    data.get("password", ""),
                    data.get("favorite_genres", []),
                )
                if not ok:
                    await safe_send(ws, {"action": "error", "message": msg})
                else:
                    info["username"] = data["username"].strip()
                    info["favorite_genres"] = data.get("favorite_genres", [])
                    await safe_send(ws, {
                        "action": "auth_ok",
                        "username": info["username"],
                        "favorite_genres": info["favorite_genres"],
                    })
                    await safe_send(ws, {
                        "action": "rooms_list",
                        "rooms": [r.to_lobby_dict() for r in ROOMS.values()],
                    })

            elif action == "login":
                ok, res = await db.authenticate_user(
                    data.get("username", ""),
                    data.get("password", ""),
                )
                if not ok:
                    await safe_send(ws, {"action": "error", "message": res})
                else:
                    info["username"] = res["username"]
                    info["favorite_genres"] = res["favorite_genres"]
                    await safe_send(ws, {
                        "action": "auth_ok",
                        "username": info["username"],
                        "favorite_genres": info["favorite_genres"],
                    })
                    await safe_send(ws, {
                        "action": "rooms_list",
                        "rooms": [r.to_lobby_dict() for r in ROOMS.values()],
                    })

            elif action == "get_rooms":
                await safe_send(ws, {
                    "action": "rooms_list",
                    "rooms": [r.to_lobby_dict() for r in ROOMS.values()],
                })

            elif action == "get_matches":
                if info["username"]:
                    matches = await db.get_user_matches(info["username"])
                    await safe_send(ws, {"action": "matches_list", "matches": matches})

            elif action == "create_room":
                if not info["username"]:
                    continue
                room_name = (data.get("room_name") or "").strip()
                password = (data.get("password") or "").strip()
                max_users = max(2, min(8, int(data.get("max_users") or 6)))

                if len(room_name) < 2:
                    await safe_send(ws, {"action": "error", "message": "Название комнаты — от 2 символов."})
                    continue
                if room_name in ROOMS:
                    await safe_send(ws, {"action": "error", "message": "Комната с таким названием уже есть."})
                    continue

                await remove_user_from_room(ws)
                room = Room(
                    name=room_name,
                    password=password,
                    host=info["username"],
                    max_users=max_users,
                    selected_genres=list(info["favorite_genres"]),
                )
                room.users[info["username"]] = ws
                room.user_genres[info["username"]] = list(info["favorite_genres"])
                ROOMS[room_name] = room
                info["room"] = room_name

                await broadcast_room(room, room.to_state_dict())
                await broadcast_lobby_rooms()

            elif action == "join_room":
                if not info["username"]:
                    continue
                room_name = (data.get("room_name") or "").strip()
                password = (data.get("password") or "").strip()
                room = ROOMS.get(room_name)

                if not room:
                    await safe_send(ws, {"action": "error", "message": "Комната не найдена."})
                    continue
                if room.status != "waiting":
                    await safe_send(ws, {"action": "error", "message": "В этой комнате уже идёт подбор фильмов."})
                    continue
                if len(room.users) >= room.max_users:
                    await safe_send(ws, {"action": "error", "message": "Комната заполнена."})
                    continue
                if room.password and room.password != password:
                    await safe_send(ws, {"action": "error", "message": "Неверный пароль от комнаты."})
                    continue

                await remove_user_from_room(ws)
                room.users[info["username"]] = ws
                room.user_genres[info["username"]] = list(info["favorite_genres"])
                info["room"] = room_name

                await broadcast_room(room, room.to_state_dict())
                await broadcast_lobby_rooms()

            elif action == "leave_room":
                await remove_user_from_room(ws)
                await safe_send(ws, {"action": "left_room"})

            elif action == "update_room_filters":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.host != info["username"] or room.status != "waiting":
                    continue
                room.selected_genres = data.get("genres", [])
                room.genre_mode = data.get("genre_mode", "OR")
                room.min_year = int(data.get("min_year") or 0)
                await broadcast_room(room, room.to_state_dict())

            elif action == "toggle_ready":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.status != "waiting":
                    continue
                uname = info["username"]
                if uname in room.ready_users:
                    room.ready_users.remove(uname)
                else:
                    room.ready_users.add(uname)
                await broadcast_room(room, room.to_state_dict())

            elif action in ("start_session", "load_more_movies"):
                room = ROOMS.get(info.get("room") or "")
                if not room or room.host != info["username"]:
                    continue
                if action == "start_session":
                    if len(room.ready_users) != len(room.users):
                        await safe_send(ws, {"action": "error", "message": "Не все участники нажали «Готов»."})
                        continue
                    room.seen_movie_ids.clear()
                    room.swipes.clear()
                    room.matched_movies.clear()

                await broadcast_room(room, {"action": "loading", "message": "Подбираем фильмы и отзывы..."})
                movies = await ensure_movies_with_reviews(room, limit=15)
                room.deck = movies
                room.finished_users.clear()
                room.blitz_candidates.clear()
                room.blitz_votes.clear()
                room.status = "playing"
                for m in movies:
                    room.seen_movie_ids.add(m["kp_id"])

                await broadcast_room(room, {"action": "session_started", "movies": movies})
                await broadcast_lobby_rooms()

            elif action == "swipe":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.status != "playing":
                    continue
                movie_id = int(data["movie_id"])
                liked = bool(data["liked"])
                uname = info["username"]

                await db.save_swipe(room.name, uname, movie_id, liked)
                room.swipes.setdefault(movie_id, {})[uname] = liked

                if liked and movie_id not in room.matched_movies:
                    votes = room.swipes[movie_id]
                    if all(votes.get(u, False) for u in room.users):
                        room.matched_movies.add(movie_id)
                        movie_obj = next((m for m in room.deck if m["kp_id"] == movie_id), None)
                        if movie_obj:
                            await db.save_match(room.name, movie_id, list(room.users.keys()))
                            await broadcast_room(room, {
                                "action": "match_found",
                                "movie": movie_obj,
                            })

            elif action == "deck_finished":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.status != "playing":
                    continue
                room.finished_users.add(info["username"])

                if len(room.finished_users) >= len(room.users):
                    top_movies = calculate_top_movies(room, top_n=3)
                    room.blitz_candidates = top_movies
                    await broadcast_room(room, {
                        "action": "no_match_results",
                        "top_movies": top_movies,
                        "is_host_name": room.host,
                    })

            elif action == "start_blitz":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.host != info["username"] or not room.blitz_candidates:
                    continue
                room.status = "blitz"
                room.blitz_votes.clear()
                await broadcast_room(room, {
                    "action": "blitz_started",
                    "candidates": room.blitz_candidates,
                    "total_users": len(room.users),
                })

            elif action == "blitz_vote":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.status != "blitz":
                    continue
                movie_id = int(data["movie_id"])
                room.blitz_votes[info["username"]] = movie_id

                await broadcast_room(room, {
                    "action": "blitz_progress",
                    "voted_count": len(room.blitz_votes),
                    "total_users": len(room.users),
                })

                if len(room.blitz_votes) >= len(room.users):
                    tally: dict[int, int] = {}
                    for mid in room.blitz_votes.values():
                        tally[mid] = tally.get(mid, 0) + 1
                    max_votes = max(tally.values())
                    leaders = [mid for mid, cnt in tally.items() if cnt == max_votes]
                    winner_id = random.choice(leaders)
                    winner_movie = next(
                        (m for m in room.blitz_candidates if m["kp_id"] == winner_id),
                        room.blitz_candidates[0],
                    )
                    await db.save_match(room.name, winner_id, list(room.users.keys()))
                    await broadcast_room(room, {
                        "action": "blitz_winner",
                        "movie": winner_movie,
                        "votes": max_votes,
                        "total_users": len(room.users),
                    })

            elif action == "return_to_room":
                room = ROOMS.get(info.get("room") or "")
                if not room or room.host != info["username"]:
                    continue
                room.status = "waiting"
                room.ready_users.clear()
                room.finished_users.clear()
                room.blitz_votes.clear()
                await broadcast_room(room, room.to_state_dict())
                await broadcast_lobby_rooms()

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        await remove_user_from_room(ws)
        ONLINE_USERS.pop(ws, None)
