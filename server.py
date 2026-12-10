import asyncio
import hashlib
import json
import os
import random
import re
import ssl
import urllib.parse
from dataclasses import dataclass, field

import aiohttp
import aiosqlite
import certifi
import websockets
from websockets.asyncio.server import ServerConnection

# ==================== НАСТРОЙКИ ====================
HOST = "0.0.0.0"
PORT = 8765
DB_PATH = os.getenv("CINESYNC_DB_PATH", "cinesync.db")
KP_API_KEY = os.getenv("KP_API_KEY", "68K1EX5-Q8V4JM0-N0DJGAD-YPYRMFN").strip()
KP_BASE_URL = os.getenv("KP_BASE_URL", "https://api.poiskkino.dev/v1.4").rstrip("/")

GENRE_MAP = {
    "Хоррор": "ужасы",
    "Фантастика": "фантастика",
    "Триллер": "триллер",
    "Детектив": "детектив",
    "Комедия": "комедия",
    "Драма": "драма",
    "Боевик": "боевик",
    "Мультфильмы": "мультфильм",
}


def build_watch_links(title: str, kp_id: int | None = None) -> list[dict]:
    q = urllib.parse.quote(title)
    links = []
    if kp_id:
        links.append({"name": "Кинопоиск", "url": f"https://www.kinopoisk.ru/film/{kp_id}/"})
    links.extend([
        {"name": "Иви", "url": f"https://www.ivi.ru/search/?q={q}"},
        {"name": "Okko", "url": f"https://okko.tv/search/{q}"},
        {"name": "Rutube", "url": f"https://rutube.ru/search/?query={q}"},
    ])
    return links


FALLBACK_MOVIES = [
    {
        "kp_id": 590003,
        "title": "Синистер",
        "year": 2012,
        "genres": ["Хоррор", "Детектив", "Триллер"],
        "rating": 6.8,
        "poster": "https://st.kp.yandex.net/images/film_big/590003.jpg",
        "description": "Автор детективов переезжает с семьёй в дом, где год назад произошло загадочное убийство. На чердаке он находит коробку со старыми киноплёнками, которые оказываются ключом к древнему проклятию.",
        "trailer_id": "_kbQAJR9YWQ",
        "watch_links": build_watch_links("Синистер", 590003),
        "reviews": [
            {"author": "Алексей К.", "type": "POSITIVE", "text": "Один из самых жутких саундтреков в истории жанра. Сцены с плёнками держат в напряжении до финальных титров."},
            {"author": "Виктор С.", "type": "POSITIVE", "text": "Итан Хоук отлично передаёт нарастающую паранойю, атмосфера тягучая и по-настоящему пугающая."},
            {"author": "Марина", "type": "NEGATIVE", "text": "Вторая половина фильма скатывается в привычные скримеры, а концовка слишком предсказуема."},
        ],
    },
    {
        "kp_id": 1112542,
        "title": "Реинкарнация",
        "year": 2018,
        "genres": ["Хоррор", "Драма", "Детектив"],
        "rating": 7.3,
        "poster": "https://st.kp.yandex.net/images/film_big/1112542.jpg",
        "description": "После смерти матери в семье Энни начинают происходить необъяснимые и пугающие события. Постепенно наружу выходят мрачные семейные тайны, от которых невозможно сбежать.",
        "trailer_id": "V6wWKNij_1M",
        "watch_links": build_watch_links("Реинкарнация", 1112542),
        "reviews": [
            {"author": "Дмитрий", "type": "POSITIVE", "text": "Гениальная игра Тони Коллетт и давящая атмосфера без дешёвых приёмов."},
            {"author": "Ольга Н.", "type": "POSITIVE", "text": "Очень умный психологический хоррор, где каждая мелкая деталь в кадре работает на сюжет."},
            {"author": "Игорь", "type": "NEGATIVE", "text": "Слишком затянутое вступление — первый час почти ничего не происходит, а финал на любителя мистики."},
        ],
    },
    {
        "kp_id": 258687,
        "title": "Интерстеллар",
        "year": 2014,
        "genres": ["Фантастика", "Драма"],
        "rating": 8.6,
        "poster": "https://st.kp.yandex.net/images/film_big/258687.jpg",
        "description": "Когда засуха и пыльные бури приводят человечество к продовольственному кризису, группа исследователей отправляется сквозь червоточину в космос в поисках новой планеты для жизни.",
        "trailer_id": "zSWdZVtXT7E",
        "watch_links": build_watch_links("Интерстеллар", 258687),
        "reviews": [
            {"author": "Сергей", "type": "POSITIVE", "text": "Музыка Ханса Циммера и визуал чёрной дыры — абсолютный восторг, пересматривается на одном дыхании."},
            {"author": "Екатерина", "type": "POSITIVE", "text": "Мощнейшая драма об отцовской любви на фоне масштабов Вселенной."},
            {"author": "Павел", "type": "NEGATIVE", "text": "Пафосные монологи о любви вместо науки в финале сильно портят впечатление от первых двух часов."},
        ],
    },
    {
        "kp_id": 447301,
        "title": "Начало",
        "year": 2010,
        "genres": ["Фантастика", "Боевик", "Триллер", "Детектив"],
        "rating": 8.7,
        "poster": "https://st.kp.yandex.net/images/film_big/447301.jpg",
        "description": "Кобб — талантливый вор, лучший из лучших в опасном искусстве извлечения: он крадёт ценные секреты из глубин подсознания во время сна.",
        "trailer_id": "YoHD9XEInc0",
        "watch_links": build_watch_links("Начало", 447301),
        "reviews": [
            {"author": "Илья", "type": "POSITIVE", "text": "Многослойный сюжет, который при каждом пересмотре открывает новые детали."},
            {"author": "Денис", "type": "POSITIVE", "text": "Сцена драки в коридоре без гравитации и саундтрек — эталон современного кино."},
            {"author": "Светлана", "type": "NEGATIVE", "text": "Персонажи получились холодными функциями для объяснения правил сна, им сложно сопереживать."},
        ],
    },
    {
        "kp_id": 342,
        "title": "Криминальное чтиво",
        "year": 1994,
        "genres": ["Триллер", "Комедия", "Боевик"],
        "rating": 8.7,
        "poster": "https://st.kp.yandex.net/images/film_big/342.jpg",
        "description": "Двое бандитов Винсент Вега и Джулс Винфилд ведут философские беседы в перерывах между разборками и решением проблем с должниками босса.",
        "trailer_id": "s7EdQ4FqbhY",
        "watch_links": build_watch_links("Криминальное чтиво", 342),
        "reviews": [
            {"author": "Артём", "type": "POSITIVE", "text": "Диалоги Тарантино и саундтрек, которые не стареют даже спустя тридцать лет."},
            {"author": "Николай", "type": "POSITIVE", "text": "Нелинейный монтаж делает из простых криминальных историй настоящий шедевр."},
            {"author": "Татьяна", "type": "NEGATIVE", "text": "Слишком много бессмысленной жестокости и пустой болтовни ни о чём."},
        ],
    },
    {
        "kp_id": 775276,
        "title": "Зверополис",
        "year": 2016,
        "genres": ["Мультфильмы", "Комедия", "Детектив"],
        "rating": 8.3,
        "poster": "https://st.kp.yandex.net/images/film_big/775276.jpg",
        "description": "Добро пожаловать в Зверополис — современный город, населённый самыми разными животными. Офицер Джуди Хоппс и хитрый лис Ник Уайлд расследуют таинственное исчезновение.",
        "trailer_id": "jWM0ct-OLsM",
        "watch_links": build_watch_links("Зверополис", 775276),
        "reviews": [
            {"author": "Анна", "type": "POSITIVE", "text": "Отличный детектив с юмором, который одинаково заходит и взрослым, и детям."},
            {"author": "Роман", "type": "POSITIVE", "text": "Сцена с ленивцами на почте — до слёз! Проработка мира на высшем уровне."},
            {"author": "Кирилл", "type": "NEGATIVE", "text": "Мораль про стереотипы подана слишком в лоб, а главный злодей угадывается заранее."},
        ],
    },
]


# ==================== БАЗА ДАННЫХ ====================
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

    async def get_movies_count(self) -> int:
        async with aiosqlite.connect(self.db_path) as conn:
            cur = await conn.execute("SELECT COUNT(*) FROM movies")
            row = await cur.fetchone()
            return int(row[0]) if row else 0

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


# ==================== API ПАРСЕР (2 ПОЛОЖИТЕЛЬНЫХ + 1 НЕГАТИВНЫЙ) ====================
def _extract_yt_id(url: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|embed/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else ""


async def fetch_movies_from_kp(genres: list[str] | None = None, min_year: int = 0, limit: int = 20) -> list[dict]:
    if not KP_API_KEY:
        return []

    ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    headers = {"X-API-KEY": KP_API_KEY, "Accept": "application/json"}
    params: list[tuple[str, str]] = [
        ("limit", str(limit)),
        ("type", "movie"),
        ("rating.kp", "6.2-10"),
        ("sortField", "votes.kp"),
        ("sortType", "-1"),
        ("notNullFields", "description"),
        ("notNullFields", "poster.url"),
    ]
    if min_year and min_year > 1900:
        params.append(("year", f"{min_year}-2026"))
    for g in (genres or [])[:2]:
        mapped = GENRE_MAP.get(g)
        if mapped:
            params.append(("genres.name", mapped))

    try:
        connector = aiohttp.TCPConnector(ssl=ssl_ctx)
        async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=12)) as session:
            async with session.get(f"{KP_BASE_URL}/movie", headers=headers, params=params) as resp:
                if resp.status != 200:
                    return []
                payload = await resp.json()
                results = []
                for doc in payload.get("docs", []):
                    kp_id = doc.get("id")
                    if not kp_id:
                        continue
                    title = doc.get("name") or doc.get("alternativeName") or "Без названия"
                    year = int(doc.get("year") or 0)
                    m_genres = [g.get("name", "").capitalize() for g in doc.get("genres", []) if g.get("name")]
                    rating_obj = doc.get("rating") or {}
                    rating = round(float(rating_obj.get("kp") or rating_obj.get("imdb") or 7.0), 1)
                    poster_obj = doc.get("poster") or {}
                    poster = poster_obj.get("previewUrl") or poster_obj.get("url") or ""
                    desc = doc.get("description") or doc.get("shortDescription") or "Описание отсутствует."

                    trailer_id = ""
                    for vid in (doc.get("videos") or {}).get("trailers") or []:
                        trailer_id = _extract_yt_id(vid.get("url", ""))
                        if trailer_id:
                            break

                    results.append({
                        "kp_id": int(kp_id),
                        "title": title,
                        "year": year,
                        "genres": m_genres,
                        "rating": rating,
                        "poster": poster,
                        "description": desc,
                        "trailer_id": trailer_id,
                        "watch_links": build_watch_links(title, int(kp_id)),
                    })
                return results
    except Exception as e:
        print(f"[API] Ошибка запроса фильмов: {e}")
        return []


async def fetch_reviews_from_kp(kp_id: int) -> list[dict]:
    """Загружает ровно 2 положительных и 1 негативный отзыв с Кинопоиска."""
    if not KP_API_KEY:
        return [
            {"author": "Зритель КП", "type": "POSITIVE", "text": "Отличная постановка и сильная актёрская игра."},
            {"author": "Киноман", "type": "POSITIVE", "text": "Хороший темп повествования, фильм стоит потраченного вечера."},
            {"author": "Критик", "type": "NEGATIVE", "text": "Местами сюжет провисает, концовка может показаться затянутой."},
        ]

    ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    headers = {"X-API-KEY": KP_API_KEY, "Accept": "application/json"}

    async def _fetch_by_type(session: aiohttp.ClientSession, kp_type: str, norm_type: str, limit: int) -> list[dict]:
        try:
            async with session.get(
                f"{KP_BASE_URL}/review",
                headers=headers,
                params={"movieId": int(kp_id), "type": kp_type, "limit": limit},
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                out = []
                for rev in data.get("docs", []):
                    raw_text = rev.get("review") or rev.get("title") or ""
                    text = re.sub(r"<[^>]+>", "", raw_text).strip()
                    if len(text) > 230:
                        text = text[:230] + "..."
                    if text:
                        out.append({
                            "author": rev.get("author") or "Зритель",
                            "type": norm_type,
                            "text": text,
                        })
                return out
        except Exception:
            return []

    try:
        connector = aiohttp.TCPConnector(ssl=ssl_ctx)
        async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=10)) as session:
            pos_reviews, neg_reviews = await asyncio.gather(
                _fetch_by_type(session, "Позитивный", "POSITIVE", 2),
                _fetch_by_type(session, "Негативный", "NEGATIVE", 1),
            )
            combined = pos_reviews[:2] + neg_reviews[:1]
            if combined:
                return combined
    except Exception:
        pass

    return [
        {"author": "Зритель КП", "type": "POSITIVE", "text": "Отличная постановка и сильная актёрская игра."},
        {"author": "Киноман", "type": "POSITIVE", "text": "Хороший темп повествования, фильм стоит потраченного вечера."},
        {"author": "Критик", "type": "NEGATIVE", "text": "Местами сюжет провисает, концовка может показаться затянутой."},
    ]


# ==================== СОСТОЯНИЕ И ЛОГИКА КОМНАТ ====================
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


# ==================== ОБРАБОТЧИК СООБЩЕНИЙ КЛИЕНТА ====================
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


# ==================== ТОЧКА ВХОДА ====================
async def main():
    await db.init_db()
    await db.save_movies_bulk(FALLBACK_MOVIES)
    async with websockets.serve(
        handle_client,
        HOST,
        PORT,
        ping_interval=20,
        ping_timeout=20,
    ):
        print(f"[Сервер] CineSync-Online запущен на ws://{HOST}:{PORT}")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
