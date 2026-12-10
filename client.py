import asyncio
import json
import ssl
import sys
import urllib.parse
from typing import Awaitable, Callable

import aiohttp
import certifi
import qasync
import websockets
from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

SERVER_URL = "ws://127.0.0.1:8765"

AVAILABLE_GENRES = [
    "Хоррор",
    "Фантастика",
    "Триллер",
    "Детектив",
    "Комедия",
    "Драма",
    "Боевик",
    "Мультфильмы",
]

SCREEN_AUTH = 0
SCREEN_LOBBY = 1
SCREEN_ROOM = 2
SCREEN_SWIPE = 3
SCREEN_MATCH = 4
SCREEN_BLITZ = 5

APP_STYLESHEET = """
QWidget {
    background-color: #141417;
    color: #f0f0f3;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: 14px;
}
QFrame#Card {
    background-color: #1e1e24;
    border: 1px solid #2e2e38;
    border-radius: 14px;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #26262e;
    border: 1px solid #3a3a46;
    border-radius: 8px;
    padding: 8px 12px;
    color: #ffffff;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #d4a33d;
}
QPushButton {
    background-color: #2b2b35;
    border: 1px solid #3e3e4c;
    border-radius: 8px;
    padding: 9px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #363643;
}
QPushButton:disabled {
    background-color: #1d1d22;
    color: #666670;
    border-color: #2a2a32;
}
QPushButton#PrimaryBtn {
    background-color: #d4a33d;
    color: #141417;
    border: none;
}
QPushButton#PrimaryBtn:hover {
    background-color: #e3b44f;
}
QPushButton#LikeBtn {
    background-color: #2e8b57;
    color: #ffffff;
    border: none;
    font-size: 15px;
    padding: 12px;
}
QPushButton#LikeBtn:hover {
    background-color: #37a366;
}
QPushButton#DislikeBtn {
    background-color: #b83b46;
    color: #ffffff;
    border: none;
    font-size: 15px;
    padding: 12px;
}
QPushButton#DislikeBtn:hover {
    background-color: #d14753;
}
QListWidget {
    background-color: #23232b;
    border: 1px solid #343440;
    border-radius: 8px;
    padding: 6px;
}
QTabWidget::pane {
    border: 1px solid #2e2e38;
    border-radius: 8px;
    padding: 8px;
}
QTabBar::tab {
    background: #25252d;
    padding: 8px 16px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    background: #d4a33d;
    color: #141417;
    font-weight: bold;
}
"""

POSTER_CACHE: dict[str, QPixmap] = {}


def _run(coro):
    asyncio.ensure_future(coro)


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


def _format_movie_html(movie: dict) -> str:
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


# ==================== СЕТЕВОЙ КЛИЕНТ ====================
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


# ==================== ЭКРАН 0: АВТОРИЗАЦИЯ ====================
class AuthScreen(QWidget):
    login_requested = pyqtSignal(str, str)
    register_requested = pyqtSignal(str, str, list)

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("Card")
        card.setFixedWidth(450)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)

        title = QLabel("CineSync-Online")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold; color: #d4a33d; background: transparent;")
        lay.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._build_login(), "Вход")
        tabs.addTab(self._build_register(), "Регистрация")
        lay.addWidget(tabs)

        self.status_lbl = QLabel("")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet("color: #e06c75; background: transparent;")
        lay.addWidget(self.status_lbl)

        outer.addWidget(card)

    def _build_login(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)
        self.login_user = QLineEdit(placeholderText="Логин")
        self.login_pass = QLineEdit(placeholderText="Пароль")
        self.login_pass.setEchoMode(QLineEdit.EchoMode.Password)
        btn = QPushButton("Войти")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(lambda: self.login_requested.emit(self.login_user.text(), self.login_pass.text()))
        lay.addWidget(self.login_user)
        lay.addWidget(self.login_pass)
        lay.addWidget(btn)
        lay.addStretch()
        return w

    def _build_register(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)
        self.reg_user = QLineEdit(placeholderText="Придумайте логин (от 2 символов)")
        self.reg_pass = QLineEdit(placeholderText="Придумайте пароль (от 3 символов)")
        self.reg_pass.setEchoMode(QLineEdit.EchoMode.Password)

        lbl = QLabel("Любимые жанры:")
        lbl.setStyleSheet("color: #b5b5bb; background: transparent;")
        grid = QGridLayout()
        self.genre_boxes: list[QCheckBox] = []
        for idx, g in enumerate(AVAILABLE_GENRES):
            cb = QCheckBox(g)
            self.genre_boxes.append(cb)
            grid.addWidget(cb, idx // 2, idx % 2)

        btn = QPushButton("Зарегистрироваться")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(self._on_reg)

        lay.addWidget(self.reg_user)
        lay.addWidget(self.reg_pass)
        lay.addWidget(lbl)
        lay.addLayout(grid)
        lay.addWidget(btn)
        return w

    def _on_reg(self):
        genres = [cb.text() for cb in self.genre_boxes if cb.isChecked()]
        self.register_requested.emit(self.reg_user.text(), self.reg_pass.text(), genres)

    def set_status(self, text: str):
        self.status_lbl.setText(text)


# ==================== ЭКРАН 1: ЛОББИ КОМНАТ ====================
class LobbyScreen(QWidget):
    create_room_requested = pyqtSignal(str, str, int)
    join_room_requested = pyqtSignal(str, str)
    refresh_rooms_requested = pyqtSignal()
    history_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        top = QHBoxLayout()
        self.profile_lbl = QLabel("Профиль")
        self.profile_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #d4a33d;")
        hist_btn = QPushButton("История мэтчей")
        hist_btn.clicked.connect(self.history_requested.emit)
        top.addWidget(self.profile_lbl)
        top.addStretch()
        top.addWidget(hist_btn)
        root.addLayout(top)

        cols = QHBoxLayout()
        cols.setSpacing(16)

        left_card = QFrame()
        left_card.setObjectName("Card")
        left_lay = QVBoxLayout(left_card)
        left_lay.setContentsMargins(16, 16, 16, 16)
        left_lay.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("Активные комнаты"))
        ref_btn = QPushButton("Обновить")
        ref_btn.clicked.connect(self.refresh_rooms_requested.emit)
        hdr.addStretch()
        hdr.addWidget(ref_btn)
        left_lay.addLayout(hdr)

        self.rooms_list = QListWidget()
        self.rooms_list.itemClicked.connect(self._on_room_selected)
        left_lay.addWidget(self.rooms_list)

        self.join_name_input = QLineEdit(placeholderText="Название комнаты")
        self.join_pass_input = QLineEdit(placeholderText="Пароль (если установлен)")
        self.join_pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        join_btn = QPushButton("Войти в комнату")
        join_btn.setObjectName("PrimaryBtn")
        join_btn.clicked.connect(
            lambda: self.join_room_requested.emit(self.join_name_input.text(), self.join_pass_input.text())
        )
        left_lay.addWidget(self.join_name_input)
        left_lay.addWidget(self.join_pass_input)
        left_lay.addWidget(join_btn)

        right_card = QFrame()
        right_card.setObjectName("Card")
        right_lay = QVBoxLayout(right_card)
        right_lay.setContentsMargins(16, 16, 16, 16)
        right_lay.setSpacing(10)

        right_lay.addWidget(QLabel("Создать новую комнату"))
        self.create_name_input = QLineEdit(placeholderText="Название комнаты (от 2 символов)")
        self.create_pass_input = QLineEdit(placeholderText="Пароль (необязательно)")
        self.create_pass_input.setEchoMode(QLineEdit.EchoMode.Password)

        max_row = QHBoxLayout()
        max_row.addWidget(QLabel("Максимум участников (2–8):"))
        self.max_users_spin = QSpinBox()
        self.max_users_spin.setRange(2, 8)
        self.max_users_spin.setValue(4)
        max_row.addWidget(self.max_users_spin)

        create_btn = QPushButton("Создать комнату")
        create_btn.setObjectName("PrimaryBtn")
        create_btn.clicked.connect(
            lambda: self.create_room_requested.emit(
                self.create_name_input.text(),
                self.create_pass_input.text(),
                self.max_users_spin.value(),
            )
        )

        right_lay.addWidget(self.create_name_input)
        right_lay.addWidget(self.create_pass_input)
        right_lay.addLayout(max_row)
        right_lay.addWidget(create_btn)
        right_lay.addStretch()

        cols.addWidget(left_card, 3)
        cols.addWidget(right_card, 2)
        root.addLayout(cols)

    def set_profile(self, username: str, genres: list[str]):
        g_str = ", ".join(genres) if genres else "любые"
        self.profile_lbl.setText(f"Игрок: {username} | Жанры: {g_str}")

    def update_rooms(self, rooms: list[dict]):
        self.rooms_list.clear()
        for r in rooms:
            lock = "🔒 " if r.get("has_password") else "🔓 "
            status = "Ожидание" if r.get("status") == "waiting" else "Идёт игра"
            text = f"{lock}{r['name']} — {r['users_count']}/{r['max_users']} чел. [{status}] (хост: {r['host']})"
            item = QListWidgetItem(text)
            item.setData(256, r["name"])
            self.rooms_list.addItem(item)

    def _on_room_selected(self, item: QListWidgetItem):
        self.join_name_input.setText(item.data(256) or "")


# ==================== ЭКРАН 2: КОМНАТА ОЖИДАНИЯ ====================
class RoomScreen(QWidget):
    toggle_ready_requested = pyqtSignal()
    update_filters_requested = pyqtSignal(list, str, int)
    start_session_requested = pyqtSignal()
    leave_room_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        top = QHBoxLayout()
        self.room_title = QLabel("Комната")
        self.room_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #d4a33d;")
        leave_btn = QPushButton("Выйти из комнаты")
        leave_btn.clicked.connect(self.leave_room_requested.emit)
        top.addWidget(self.room_title)
        top.addStretch()
        top.addWidget(leave_btn)
        root.addLayout(top)

        cols = QHBoxLayout()
        cols.setSpacing(16)

        p_card = QFrame()
        p_card.setObjectName("Card")
        p_lay = QVBoxLayout(p_card)
        p_lay.setContentsMargins(16, 16, 16, 16)
        p_lay.addWidget(QLabel("Участники комнаты:"))
        self.members_list = QListWidget()
        p_lay.addWidget(self.members_list)

        self.ready_btn = QPushButton("Готов / Не готов")
        self.ready_btn.clicked.connect(self.toggle_ready_requested.emit)
        p_lay.addWidget(self.ready_btn)

        f_card = QFrame()
        f_card.setObjectName("Card")
        f_lay = QVBoxLayout(f_card)
        f_lay.setContentsMargins(16, 16, 16, 16)
        f_lay.setSpacing(10)

        f_lay.addWidget(QLabel("Настройки подборки (управляет хост):"))

        grid = QGridLayout()
        self.genre_checks: list[QCheckBox] = []
        for idx, g in enumerate(AVAILABLE_GENRES):
            cb = QCheckBox(g)
            self.genre_checks.append(cb)
            grid.addWidget(cb, idx // 2, idx % 2)
        f_lay.addLayout(grid)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Режим жанров:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["OR", "AND"])
        mode_row.addWidget(self.mode_combo)

        mode_row.addWidget(QLabel("Год от:"))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(0, 2026)
        self.year_spin.setSpecialValueText("Любой")
        mode_row.addWidget(self.year_spin)
        f_lay.addLayout(mode_row)

        self.apply_filters_btn = QPushButton("Применить фильтры для всех")
        self.apply_filters_btn.clicked.connect(self._emit_filters)
        f_lay.addWidget(self.apply_filters_btn)

        self.start_btn = QPushButton("Начать свайпы (когда все готовы)")
        self.start_btn.setObjectName("PrimaryBtn")
        self.start_btn.clicked.connect(self.start_session_requested.emit)
        f_lay.addWidget(self.start_btn)
        f_lay.addStretch()

        cols.addWidget(p_card, 2)
        cols.addWidget(f_card, 3)
        root.addLayout(cols)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #d4a33d;")
        root.addWidget(self.status_lbl)

    def _emit_filters(self):
        genres = [cb.text() for cb in self.genre_checks if cb.isChecked()]
        self.update_filters_requested.emit(genres, self.mode_combo.currentText(), self.year_spin.value())

    def update_state(self, state: dict, current_username: str):
        is_host = state.get("host") == current_username
        self.room_title.setText(
            f"Комната «{state['room_name']}» ({state['total_count']}/{state['max_users']}) — Хост: {state['host']}"
        )

        self.members_list.clear()
        for p in state.get("participants", []):
            crown = "👑 " if p.get("is_host") else ""
            ready_mark = "✅ Готов" if p.get("ready") else "⏳ Ждём"
            self.members_list.addItem(f"{crown}{p['username']} — {ready_mark}")

        selected = set(state.get("selected_genres", []))
        for cb in self.genre_checks:
            cb.setChecked(cb.text() in selected)
            cb.setEnabled(is_host)

        self.mode_combo.setCurrentText(state.get("genre_mode", "OR"))
        self.mode_combo.setEnabled(is_host)
        self.year_spin.setValue(int(state.get("min_year") or 0))
        self.year_spin.setEnabled(is_host)
        self.apply_filters_btn.setEnabled(is_host)
        self.start_btn.setEnabled(is_host and bool(state.get("all_ready")))
        self.status_lbl.setText(f"Готовы: {state['ready_count']} из {state['total_count']}")

    def set_status(self, text: str):
        self.status_lbl.setText(text)


# ==================== ЭКРАН 3: СВАЙПЫ КАРТОЧЕК С ПОСТЕРОМ ====================
class SwipeScreen(QWidget):
    swipe_requested = pyqtSignal(int, bool)
    deck_finished_requested = pyqtSignal()
    leave_room_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._current_movie: dict | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        top = QHBoxLayout()
        self.progress_lbl = QLabel("Карточка 1 / 15")
        self.progress_lbl.setStyleSheet("font-weight: bold; color: #d4a33d;")
        leave_btn = QPushButton("Выйти в лобби")
        leave_btn.clicked.connect(self.leave_room_requested.emit)
        top.addWidget(self.progress_lbl)
        top.addStretch()
        top.addWidget(leave_btn)
        root.addLayout(top)

        card = QFrame()
        card.setObjectName("Card")
        card_hbox = QHBoxLayout(card)
        card_hbox.setContentsMargins(20, 20, 20, 20)
        card_hbox.setSpacing(20)

        # Левая колонка: Постер
        self.poster_lbl = QLabel("Постер")
        self.poster_lbl.setFixedSize(220, 330)
        self.poster_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_lbl.setWordWrap(True)
        self.poster_lbl.setStyleSheet(
            "background-color: #18181d; border: 1px solid #32323c; border-radius: 10px; color: #8c8c96; font-weight: bold;"
        )
        card_hbox.addWidget(self.poster_lbl, 0, Qt.AlignmentFlag.AlignTop)

        # Правая колонка: Информация и отзывы
        right_vbox = QVBoxLayout()
        right_vbox.setSpacing(10)

        self.title_lbl = QLabel("Название фильма")
        self.title_lbl.setStyleSheet("font-size: 22px; font-weight: bold; color: #ffffff; background: transparent;")
        self.title_lbl.setWordWrap(True)

        self.meta_lbl = QLabel("Жанры • Рейтинг")
        self.meta_lbl.setStyleSheet("color: #d4a33d; font-weight: 600; background: transparent;")

        self.info_browser = QTextBrowser()
        self.info_browser.setOpenExternalLinks(True)
        self.info_browser.setStyleSheet("background-color: #18181d; border-radius: 8px; padding: 10px;")

        self.trailer_btn = QPushButton("🎬 Смотреть трейлер на YouTube")
        self.trailer_btn.clicked.connect(self._open_trailer)

        right_vbox.addWidget(self.title_lbl)
        right_vbox.addWidget(self.meta_lbl)
        right_vbox.addWidget(self.info_browser, 1)
        right_vbox.addWidget(self.trailer_btn)

        card_hbox.addLayout(right_vbox, 1)
        root.addWidget(card, 1)

        btns = QHBoxLayout()
        btns.setSpacing(16)
        self.dislike_btn = QPushButton("👎 Пропустить")
        self.dislike_btn.setObjectName("DislikeBtn")
        self.dislike_btn.clicked.connect(lambda: self._vote(False))

        self.like_btn = QPushButton("👍 Хочу смотреть")
        self.like_btn.setObjectName("LikeBtn")
        self.like_btn.clicked.connect(lambda: self._vote(True))

        btns.addWidget(self.dislike_btn)
        btns.addWidget(self.like_btn)
        root.addLayout(btns)

    def show_movie(self, movie: dict, idx: int, total: int):
        self._current_movie = movie
        self.progress_lbl.setText(f"Карточка {idx + 1} из {total}")
        self.title_lbl.setText(f"{movie.get('title', 'Без названия')} ({movie.get('year', '')})")
        genres = ", ".join(movie.get("genres", []))
        self.meta_lbl.setText(f"⭐ Рейтинг КП: {movie.get('rating', 0.0)}   |   Жанры: {genres}")
        self.info_browser.setHtml(_format_movie_html(movie))
        _run(load_poster_into_label(self.poster_lbl, movie.get("poster", ""), movie.get("title", "")))

        self.trailer_btn.setEnabled(True)
        self.like_btn.setEnabled(True)
        self.dislike_btn.setEnabled(True)

    def show_waiting_others(self):
        self._current_movie = None
        self.progress_lbl.setText("Колода пройдена!")
        self.title_lbl.setText("Вы оценили все фильмы")
        self.meta_lbl.setText("Ожидаем, пока остальные участники закончат свайпы...")
        self.poster_lbl.setPixmap(QPixmap())
        self.poster_lbl.setText("⏳\nОжидание")
        self.info_browser.setHtml("<p>Как только все закончат, если не было 100% мэтча, откроется блиц-голосование за топ-3 фильма.</p>")
        self.trailer_btn.setEnabled(False)
        self.like_btn.setEnabled(False)
        self.dislike_btn.setEnabled(False)
        self.deck_finished_requested.emit()

    def _vote(self, liked: bool):
        if self._current_movie:
            self.swipe_requested.emit(int(self._current_movie["kp_id"]), liked)

    def _open_trailer(self):
        if not self._current_movie:
            return
        tid = self._current_movie.get("trailer_id")
        if tid:
            url = f"https://www.youtube.com/watch?v={tid}"
        else:
            q = urllib.parse.quote(f"{self._current_movie.get('title', '')} трейлер")
            url = f"https://www.youtube.com/results?search_query={q}"
        QDesktopServices.openUrl(QUrl(url))


# ==================== ЭКРАН 4: МЭТЧ ====================
class MatchScreen(QWidget):
    continue_swiping_requested = pyqtSignal()
    return_to_room_requested = pyqtSignal()
    leave_room_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._movie: dict | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        banner = QLabel("🎉 ИДЕАЛЬНОЕ СОВПАДЕНИЕ (MATCH)!")
        banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        banner.setStyleSheet("font-size: 24px; font-weight: bold; color: #2e8b57;")
        root.addWidget(banner)

        card = QFrame()
        card.setObjectName("Card")
        hbox = QHBoxLayout(card)
        hbox.setContentsMargins(20, 20, 20, 20)
        hbox.setSpacing(20)

        self.poster_lbl = QLabel("Постер")
        self.poster_lbl.setFixedSize(220, 330)
        self.poster_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_lbl.setWordWrap(True)
        self.poster_lbl.setStyleSheet(
            "background-color: #18181d; border: 1px solid #32323c; border-radius: 10px; color: #8c8c96; font-weight: bold;"
        )
        hbox.addWidget(self.poster_lbl, 0, Qt.AlignmentFlag.AlignTop)

        lay = QVBoxLayout()
        lay.setSpacing(10)

        self.title_lbl = QLabel("")
        self.title_lbl.setStyleSheet("font-size: 22px; font-weight: bold; color: #d4a33d; background: transparent;")
        self.title_lbl.setWordWrap(True)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setStyleSheet("background-color: #18181d; border-radius: 8px; padding: 10px;")

        trailer_btn = QPushButton("🎬 Открыть трейлер на YouTube")
        trailer_btn.clicked.connect(self._open_trailer)

        lay.addWidget(self.title_lbl)
        lay.addWidget(self.browser, 1)
        lay.addWidget(trailer_btn)
        hbox.addLayout(lay, 1)
        root.addWidget(card, 1)

        actions = QHBoxLayout()
        self.cont_btn = QPushButton("Продолжить свайпы")
        self.cont_btn.clicked.connect(self.continue_swiping_requested.emit)

        self.room_btn = QPushButton("Вернуться в комнату (хост)")
        self.room_btn.setObjectName("PrimaryBtn")
        self.room_btn.clicked.connect(self.return_to_room_requested.emit)

        leave_btn = QPushButton("Выйти в лобби")
        leave_btn.clicked.connect(self.leave_room_requested.emit)

        actions.addWidget(self.cont_btn)
        actions.addWidget(self.room_btn)
        actions.addWidget(leave_btn)
        root.addLayout(actions)

    def set_movie(self, movie: dict, is_host: bool, allow_continue: bool = True):
        self._movie = movie
        self.title_lbl.setText(f"{movie.get('title', '')} ({movie.get('year', '')}) — ⭐ {movie.get('rating', 0.0)}")
        self.browser.setHtml(_format_movie_html(movie))
        _run(load_poster_into_label(self.poster_lbl, movie.get("poster", ""), movie.get("title", "")))
        self.cont_btn.setVisible(allow_continue)
        self.room_btn.setEnabled(is_host)

    def _open_trailer(self):
        if not self._movie:
            return
        tid = self._movie.get("trailer_id")
        url = (
            f"https://www.youtube.com/watch?v={tid}"
            if tid
            else f"https://www.youtube.com/results?search_query={urllib.parse.quote(self._movie.get('title', '') + ' трейлер')}"
        )
        QDesktopServices.openUrl(QUrl(url))


# ==================== ЭКРАН 5: БЛИЦ-ГОЛОСОВАНИЕ (ТОП-3) ====================
class BlitzScreen(QWidget):
    start_blitz_requested = pyqtSignal()
    load_more_requested = pyqtSignal()
    blitz_vote_requested = pyqtSignal(int)
    return_to_room_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._candidates: list[dict] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        self.header_lbl = QLabel("Никто не набрал 100% лайков — Топ-3 фильма комнаты")
        self.header_lbl.setStyleSheet("font-size: 20px; font-weight: bold; color: #d4a33d;")
        root.addWidget(self.header_lbl)

        self.candidates_list = QListWidget()
        root.addWidget(self.candidates_list, 1)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #b5b5bb;")
        root.addWidget(self.status_lbl)

        row = QHBoxLayout()
        self.start_blitz_btn = QPushButton("⚡ Запустить блиц-голосование (хост)")
        self.start_blitz_btn.setObjectName("PrimaryBtn")
        self.start_blitz_btn.clicked.connect(self.start_blitz_requested.emit)

        self.vote_btn = QPushButton("Проголосовать за выбранный фильм")
        self.vote_btn.setObjectName("LikeBtn")
        self.vote_btn.clicked.connect(self._emit_vote)

        self.more_btn = QPushButton("Загрузить ещё 15 фильмов (хост)")
        self.more_btn.clicked.connect(self.load_more_requested.emit)

        self.back_room_btn = QPushButton("В комнату (хост)")
        self.back_room_btn.clicked.connect(self.return_to_room_requested.emit)

        row.addWidget(self.start_blitz_btn)
        row.addWidget(self.vote_btn)
        row.addWidget(self.more_btn)
        row.addWidget(self.back_room_btn)
        root.addLayout(row)

    def show_top_results(self, top_movies: list[dict], is_host: bool):
        self._candidates = top_movies
        self.header_lbl.setText("100% мэтча не случилось — Топ-3 фаворита комнаты")
        self.candidates_list.clear()
        for m in top_movies:
            text = f"⭐ {m.get('rating', 0.0)} | {m['title']} ({m['year']}) — лайков: {m.get('likes_count', 0)}/{m.get('total_users', 1)}"
            item = QListWidgetItem(text)
            item.setData(256, int(m["kp_id"]))
            self.candidates_list.addItem(item)
        if self.candidates_list.count() > 0:
            self.candidates_list.setCurrentRow(0)

        self.start_blitz_btn.setVisible(True)
        self.start_blitz_btn.setEnabled(is_host)
        self.more_btn.setVisible(True)
        self.more_btn.setEnabled(is_host)
        self.back_room_btn.setEnabled(is_host)
        self.vote_btn.setVisible(False)
        self.status_lbl.setText("Хост может запустить решающий блиц-раунд или загрузить новую колоду.")

    def show_blitz_voting(self, candidates: list[dict], total_users: int):
        self._candidates = candidates
        self.header_lbl.setText("⚡ БЛИЦ-ФИНАЛ: Выберите 1 фильм из трёх!")
        self.candidates_list.clear()
        for m in candidates:
            text = f"🎬 {m['title']} ({m['year']}) — ⭐ {m.get('rating', 0.0)} [{', '.join(m.get('genres', []))}]"
            item = QListWidgetItem(text)
            item.setData(256, int(m["kp_id"]))
            self.candidates_list.addItem(item)
        if self.candidates_list.count() > 0:
            self.candidates_list.setCurrentRow(0)

        self.start_blitz_btn.setVisible(False)
        self.more_btn.setVisible(False)
        self.vote_btn.setVisible(True)
        self.vote_btn.setEnabled(True)
        self.status_lbl.setText(f"Проголосовало: 0 из {total_users}")

    def update_progress(self, voted: int, total: int):
        self.status_lbl.setText(f"Проголосовало: {voted} из {total}")

    def _emit_vote(self):
        item = self.candidates_list.currentItem()
        if not item:
            return
        movie_id = item.data(256)
        self.vote_btn.setEnabled(False)
        self.status_lbl.setText("Ваш голос учтён! Ждём остальных...")
        self.blitz_vote_requested.emit(int(movie_id))


# ==================== ГЛАВНОЕ ОКНО ====================
class CineSyncApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CineSync-Online")
        self.resize(980, 680)
        self.setStyleSheet(APP_STYLESHEET)

        self.conn = ServerConnection(self.on_server_message)
        self.username = ""
        self.favorite_genres: list[str] = []
        self.is_host = False
        self.deck: list[dict] = []
        self.deck_index = 0

        self.auth_screen = AuthScreen()
        self.lobby_screen = LobbyScreen()
        self.room_screen = RoomScreen()
        self.swipe_screen = SwipeScreen()
        self.match_screen = MatchScreen()
        self.blitz_screen = BlitzScreen()

        self.stack = QStackedWidget()
        for scr in (
            self.auth_screen,
            self.lobby_screen,
            self.room_screen,
            self.swipe_screen,
            self.match_screen,
            self.blitz_screen,
        ):
            self.stack.addWidget(scr)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)
        self.stack.setCurrentIndex(SCREEN_AUTH)

        self._bind_signals()

    def _bind_signals(self):
        self.auth_screen.login_requested.connect(
            lambda u, p: _run(self.send({"action": "login", "username": u, "password": p}))
        )
        self.auth_screen.register_requested.connect(
            lambda u, p, g: _run(self.send({"action": "register", "username": u, "password": p, "favorite_genres": g}))
        )

        self.lobby_screen.refresh_rooms_requested.connect(lambda: _run(self.send({"action": "get_rooms"})))
        self.lobby_screen.history_requested.connect(lambda: _run(self.send({"action": "get_matches"})))
        self.lobby_screen.create_room_requested.connect(
            lambda name, pw, max_u: _run(
                self.send({"action": "create_room", "room_name": name, "password": pw, "max_users": max_u})
            )
        )
        self.lobby_screen.join_room_requested.connect(
            lambda name, pw: _run(self.send({"action": "join_room", "room_name": name, "password": pw}))
        )

        self.room_screen.toggle_ready_requested.connect(lambda: _run(self.send({"action": "toggle_ready"})))
        self.room_screen.update_filters_requested.connect(
            lambda g, mode, yr: _run(
                self.send({"action": "update_room_filters", "genres": g, "genre_mode": mode, "min_year": yr})
            )
        )
        self.room_screen.start_session_requested.connect(lambda: _run(self.send({"action": "start_session"})))
        self.room_screen.leave_room_requested.connect(lambda: _run(self.send({"action": "leave_room"})))

        self.swipe_screen.swipe_requested.connect(self._on_swipe)
        self.swipe_screen.deck_finished_requested.connect(lambda: _run(self.send({"action": "deck_finished"})))
        self.swipe_screen.leave_room_requested.connect(lambda: _run(self.send({"action": "leave_room"})))

        self.match_screen.continue_swiping_requested.connect(self._continue_swiping)
        self.match_screen.return_to_room_requested.connect(lambda: _run(self.send({"action": "return_to_room"})))
        self.match_screen.leave_room_requested.connect(lambda: _run(self.send({"action": "leave_room"})))

        self.blitz_screen.start_blitz_requested.connect(lambda: _run(self.send({"action": "start_blitz"})))
        self.blitz_screen.load_more_requested.connect(lambda: _run(self.send({"action": "load_more_movies"})))
        self.blitz_screen.blitz_vote_requested.connect(
            lambda mid: _run(self.send({"action": "blitz_vote", "movie_id": mid}))
        )
        self.blitz_screen.return_to_room_requested.connect(lambda: _run(self.send({"action": "return_to_room"})))

    async def send(self, payload: dict):
        if not await self.conn.send(payload):
            msg = f"Нет подключения к серверу ({SERVER_URL}): {self.conn.last_error}"
            if self.stack.currentIndex() == SCREEN_AUTH:
                self.auth_screen.set_status(msg)
            else:
                QMessageBox.warning(self, "Ошибка сети", msg)

    def _on_swipe(self, movie_id: int, liked: bool):
        _run(self.send({"action": "swipe", "movie_id": movie_id, "liked": liked}))
        self.deck_index += 1
        self._advance_deck()

    def _continue_swiping(self):
        self.stack.setCurrentIndex(SCREEN_SWIPE)
        self._advance_deck()

    def _advance_deck(self):
        if self.deck_index < len(self.deck):
            self.swipe_screen.show_movie(self.deck[self.deck_index], self.deck_index, len(self.deck))
        else:
            self.swipe_screen.show_waiting_others()

    async def on_server_message(self, data: dict):
        action = data.get("action")

        if action == "error":
            msg = data.get("message", "Ошибка")
            if self.stack.currentIndex() == SCREEN_AUTH:
                self.auth_screen.set_status(msg)
            else:
                QMessageBox.warning(self, "CineSync", msg)

        elif action == "auth_ok":
            self.username = data["username"]
            self.favorite_genres = data.get("favorite_genres", [])
            self.lobby_screen.set_profile(self.username, self.favorite_genres)
            self.stack.setCurrentIndex(SCREEN_LOBBY)

        elif action == "rooms_list":
            self.lobby_screen.update_rooms(data.get("rooms", []))

        elif action == "matches_list":
            matches = data.get("matches", [])
            if not matches:
                QMessageBox.information(self, "История мэтчей", "У вас пока нет сохранённых мэтчей.")
            else:
                lines = [
                    f"• {m['title']} ({m['year']}) — ⭐ {m['rating']} | Комната: {m['room_name']} ({m['matched_at']})"
                    for m in matches
                ]
                QMessageBox.information(self, "История мэтчей", "\n".join(lines))

        elif action == "room_state":
            self.is_host = data.get("host") == self.username
            self.room_screen.update_state(data, self.username)
            if data.get("status") == "waiting":
                self.stack.setCurrentIndex(SCREEN_ROOM)

        elif action == "left_room":
            self.is_host = False
            self.stack.setCurrentIndex(SCREEN_LOBBY)
            await self.send({"action": "get_rooms"})

        elif action == "loading":
            self.room_screen.set_status(data.get("message", "Загрузка..."))

        elif action == "session_started":
            self.deck = data.get("movies", [])
            self.deck_index = 0
            self.stack.setCurrentIndex(SCREEN_SWIPE)
            self._advance_deck()

        elif action == "match_found":
            self.match_screen.set_movie(data["movie"], is_host=self.is_host, allow_continue=True)
            self.stack.setCurrentIndex(SCREEN_MATCH)

        elif action == "no_match_results":
            self.blitz_screen.show_top_results(data.get("top_movies", []), is_host=self.is_host)
            self.stack.setCurrentIndex(SCREEN_BLITZ)

        elif action == "blitz_started":
            self.blitz_screen.show_blitz_voting(data.get("candidates", []), int(data.get("total_users", 1)))
            self.stack.setCurrentIndex(SCREEN_BLITZ)

        elif action == "blitz_progress":
            self.blitz_screen.update_progress(int(data.get("voted_count", 0)), int(data.get("total_users", 1)))

        elif action == "blitz_winner":
            self.match_screen.set_movie(data["movie"], is_host=self.is_host, allow_continue=False)
            self.stack.setCurrentIndex(SCREEN_MATCH)


def main():
    app = QApplication(sys.argv)
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    window = CineSyncApp()
    window.show()

    with loop:
        loop.run_forever()


if __name__ == "__main__":
    main()
