import hashlib
import json
import os
import aiosqlite

DB_PATH = os.getenv("CINESYNC_DB_PATH", "cinesync.db")


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000).hex()


class Database:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    favorite_genres TEXT DEFAULT '[]',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS movies (
                    kp_id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    year INTEGER DEFAULT 0,
                    genres TEXT DEFAULT '[]',
                    rating REAL DEFAULT 0.0,
                    poster TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    trailer_id TEXT DEFAULT '',
                    watch_links TEXT DEFAULT '[]'
                )
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kp_id INTEGER NOT NULL,
                    author TEXT DEFAULT '',
                    type TEXT DEFAULT 'POSITIVE',
                    text TEXT NOT NULL
                )
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS swipes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    room_name TEXT NOT NULL,
                    username TEXT NOT NULL,
                    movie_id INTEGER NOT NULL,
                    liked INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS matches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    room_name TEXT NOT NULL,
                    movie_id INTEGER NOT NULL,
                    users TEXT DEFAULT '[]',
                    matched_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await conn.commit()
        print("[БД] SQLite база данных инициализирована.")

    async def register_user(self, username: str, password: str, favorite_genres: list[str]) -> tuple[bool, str]:
        username = username.strip()
        if len(username) < 2:
            return False, "Логин должен содержать минимум 2 символа."
        if len(password) < 3:
            return False, "Пароль должен содержать минимум 3 символа."

        salt = os.urandom(16)
        pw_hash = _hash_password(password, salt)
        try:
            async with aiosqlite.connect(self.db_path) as conn:
                await conn.execute(
                    "INSERT INTO users (username, password_hash, salt, favorite_genres) VALUES (?, ?, ?, ?)",
                    (username, pw_hash, salt.hex(), json.dumps(favorite_genres, ensure_ascii=False)),
                )
                await conn.commit()
            return True, "OK"
        except aiosqlite.IntegrityError:
            return False, "Пользователь с таким логином уже существует."

    async def authenticate_user(self, username: str, password: str) -> tuple[bool, dict | str]:
        username = username.strip()
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute(
                "SELECT username, password_hash, salt, favorite_genres FROM users WHERE username = ?",
                (username,),
            )
            row = await cur.fetchone()
        if not row:
            return False, "Неверный логин или пароль."

        db_user, db_hash, salt_hex, genres_json = row
        if _hash_password(password, bytes.fromhex(salt_hex)) != db_hash:
            return False, "Неверный логин или пароль."

        return True, {
            "username": db_user,
            "favorite_genres": json.loads(genres_json or "[]"),
        }

    async def save_movies_bulk(self, movies: list[dict]) -> None:
        async with aiosqlite.connect(self.db_path) as conn:
            for m in movies:
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO movies
                    (kp_id, title, year, genres, rating, poster, description, trailer_id, watch_links)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(m["kp_id"]),
                        m.get("title", "Без названия"),
                        int(m.get("year") or 0),
                        json.dumps(m.get("genres", []), ensure_ascii=False),
                        float(m.get("rating") or 0.0),
                        m.get("poster", ""),
                        m.get("description", ""),
                        m.get("trailer_id", ""),
                        json.dumps(m.get("watch_links", []), ensure_ascii=False),
                    ),
                )
                if m.get("reviews"):
                    await conn.execute("DELETE FROM reviews WHERE kp_id = ?", (int(m["kp_id"]),))
                    for rev in m["reviews"]:
                        await conn.execute(
                            "INSERT INTO reviews (kp_id, author, type, text) VALUES (?, ?, ?, ?)",
                            (int(m["kp_id"]), rev.get("author", "Зритель"), rev.get("type", "POSITIVE"), rev.get("text", "")),
                        )
            await conn.commit()

    async def get_movies_filtered(
        self,
        genres: list[str],
        mode: str = "OR",
        min_year: int = 0,
        exclude_ids: set[int] | None = None,
        limit: int = 15,
    ) -> list[dict]:
        exclude_ids = exclude_ids or set()
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute(
                "SELECT kp_id, title, year, genres, rating, poster, description, trailer_id, watch_links FROM movies ORDER BY rating DESC"
            )
            rows = await cur.fetchall()

        target = {g.lower() for g in genres if g}
        result = []
        for row in rows:
            kp_id, title, year, genres_json, rating, poster, desc, trailer_id, links_json = row
            if kp_id in exclude_ids:
                continue
            if min_year and int(year or 0) < min_year:
                continue

            m_genres = json.loads(genres_json or "[]")
            m_genres_low = {g.lower() for g in m_genres}
            if target:
                if mode == "AND" and not target.issubset(m_genres_low):
                    continue
                if mode != "AND" and not (target & m_genres_low):
                    continue

            result.append({
                "kp_id": kp_id,
                "title": title,
                "year": year,
                "genres": m_genres,
                "rating": rating,
                "poster": poster,
                "description": desc,
                "trailer_id": trailer_id,
                "watch_links": json.loads(links_json or "[]"),
            })
            if len(result) >= limit:
                break
        return result

    async def get_reviews(self, kp_id: int) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute(
                "SELECT author, type, text FROM reviews WHERE kp_id = ? LIMIT 3",
                (int(kp_id),),
            )
            rows = await cur.fetchall()
        return [{"author": r[0], "type": r[1], "text": r[2]} for r in rows]

    async def save_reviews(self, kp_id: int, reviews: list[dict]) -> None:
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute("DELETE FROM reviews WHERE kp_id = ?", (int(kp_id),))
            for r in reviews:
                await conn.execute(
                    "INSERT INTO reviews (kp_id, author, type, text) VALUES (?, ?, ?, ?)",
                    (int(kp_id), r.get("author", "Зритель"), r.get("type", "POSITIVE"), r.get("text", "")),
                )
            await conn.commit()

    async def save_swipe(self, room_name: str, username: str, movie_id: int, liked: bool) -> None:
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "INSERT INTO swipes (room_name, username, movie_id, liked) VALUES (?, ?, ?, ?)",
                (room_name, username, int(movie_id), 1 if liked else 0),
            )
            await conn.commit()

    async def save_match(self, room_name: str, movie_id: int, users: list[str]) -> None:
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "INSERT INTO matches (room_name, movie_id, users) VALUES (?, ?, ?)",
                (room_name, int(movie_id), json.dumps(users, ensure_ascii=False)),
            )
            await conn.commit()

    async def get_user_matches(self, username: str) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute("""
                SELECT m.room_name, m.matched_at, m.users, mv.title, mv.year, mv.rating
                FROM matches m
                LEFT JOIN movies mv ON m.movie_id = mv.kp_id
                ORDER BY m.id DESC
                LIMIT 30
            """)
            rows = await cur.fetchall()

        history = []
        for room_name, matched_at, users_json, title, year, rating in rows:
            users_list = json.loads(users_json or "[]")
            if username in users_list or not username:
                history.append({
                    "room_name": room_name,
                    "title": title or "Фильм",
                    "year": year or 0,
                    "rating": rating or 0.0,
                    "users": users_list,
                    "matched_at": matched_at,
                })
        return history
