import asyncio
import os
import re
import ssl
import urllib.parse
import aiohttp
import certifi

KP_API_KEY = os.getenv("KP_API_KEY", "").strip()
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
