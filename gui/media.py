import ssl
import aiohttp
import certifi
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QLabel

POSTER_CACHE: dict[str, QPixmap] = {}


async def load_poster_into_label(label: QLabel, url: str, title: str):
    label.setPixmap(QPixmap())
    if not url:
        label.setText(f"🎬\n{title}")
        return

    if url in POSTER_CACHE:
        label.setPixmap(POSTER_CACHE[url])
        return

    label.setText("Загрузка\nпостера...")
    try:
        ssl_ctx = ssl.create_default_context(cafile=certifi.where())
        connector = aiohttp.TCPConnector(ssl=ssl_ctx)
        async with aiohttp.ClientSession(connector=connector, timeout=aiohttp.ClientTimeout(total=8)) as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    raw = await resp.read()
                    pix = QPixmap()
                    if pix.loadFromData(raw):
                        scaled = pix.scaled(
                            220,
                            330,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                        POSTER_CACHE[url] = scaled
                        label.setPixmap(scaled)
                        return
    except Exception:
        pass
    label.setText(f"🎬\n{title}")


def format_movie_html(movie: dict) -> str:
    desc = movie.get("description") or "Описание отсутствует."
    reviews = movie.get("reviews") or []
    links = movie.get("watch_links") or []

    links_html = ""
    if links:
        anchors = [f'<a href="{l["url"]}" style="color:#d4a33d;">{l["name"]}</a>' for l in links if l.get("url")]
        links_html = "<p style='margin-top:8px;'><b>Где смотреть:</b> " + " &nbsp;|&nbsp; ".join(anchors) + "</p>"

    reviews_html = ""
    if reviews:
        cards = []
        for r in reviews:
            author = r.get("author", "Зритель")
            text = r.get("text", "")
            rtype = (r.get("type") or "POSITIVE").upper()
            if rtype == "NEGATIVE":
                badge = '<span style="color:#e06c75; font-weight:bold;">[− Негативный]</span>'
                border = "#b83b46"
            else:
                badge = '<span style="color:#4ec983; font-weight:bold;">[+ Положительный]</span>'
                border = "#2e8b57"
            cards.append(
                f'<div style="margin:6px 0; padding:6px 10px; border-left:3px solid {border}; background:#222229;">'
                f'{badge} <b>{author}:</b> {text}</div>'
            )
        reviews_html = "<p style='margin-top:10px;'><b>Отзывы зрителей (2 положительных / 1 негативный):</b></p>" + "".join(cards)

    return f"<p style='line-height:1.45;'>{desc}</p>{links_html}{reviews_html}"
