from dataclasses import dataclass, field
from websockets.asyncio.server import ServerConnection
from database.db import Database


@dataclass
class Room:
    name: str
    password: str
    host: str
    max_users: int = 6
    status: str = "waiting"
    users: dict[str, ServerConnection] = field(default_factory=dict)
    user_genres: dict[str, list[str]] = field(default_factory=dict)
    ready_users: set[str] = field(default_factory=set)
    selected_genres: list[str] = field(default_factory=list)
    genre_mode: str = "OR"
    min_year: int = 0
    deck: list[dict] = field(default_factory=list)
    seen_movie_ids: set[int] = field(default_factory=set)
    swipes: dict[int, dict[str, bool]] = field(default_factory=dict)
    finished_users: set[str] = field(default_factory=set)
    matched_movies: set[int] = field(default_factory=set)
    blitz_candidates: list[dict] = field(default_factory=list)
    blitz_votes: dict[str, int] = field(default_factory=dict)

    def to_lobby_dict(self) -> dict:
        return {
            "name": self.name,
            "has_password": bool(self.password),
            "users_count": len(self.users),
            "max_users": self.max_users,
            "status": self.status,
            "host": self.host,
        }

    def to_state_dict(self) -> dict:
        participants = [
            {
                "username": u,
                "ready": u in self.ready_users,
                "is_host": u == self.host,
            }
            for u in self.users
        ]
        all_ready = len(self.ready_users) == len(self.users) >= 1
        return {
            "action": "room_state",
            "room_name": self.name,
            "host": self.host,
            "max_users": self.max_users,
            "status": self.status,
            "participants": participants,
            "ready_count": len(self.ready_users),
            "total_count": len(self.users),
            "all_ready": all_ready,
            "selected_genres": self.selected_genres,
            "genre_mode": self.genre_mode,
            "min_year": self.min_year,
        }


db = Database()
ROOMS: dict[str, Room] = {}
ONLINE_USERS: dict[ServerConnection, dict] = {}
