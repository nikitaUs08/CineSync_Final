import asyncio
import urllib.parse
from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)
from ..media import format_movie_html, load_poster_into_label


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

        self.poster_lbl = QLabel("Постер")
        self.poster_lbl.setFixedSize(220, 330)
        self.poster_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster_lbl.setWordWrap(True)
        self.poster_lbl.setStyleSheet(
            "background-color: #18181d; border: 1px solid #32323c; border-radius: 10px; color: #8c8c96; font-weight: bold;"
        )
        card_hbox.addWidget(self.poster_lbl, 0, Qt.AlignmentFlag.AlignTop)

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
        self.info_browser.setHtml(format_movie_html(movie))
        asyncio.ensure_future(load_poster_into_label(self.poster_lbl, movie.get("poster", ""), movie.get("title", "")))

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
