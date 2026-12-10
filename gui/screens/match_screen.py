import asyncio
import urllib.parse
from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)
from ..media import format_movie_html, load_poster_into_label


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
        self.browser.setHtml(format_movie_html(movie))
        asyncio.ensure_future(load_poster_into_label(self.poster_lbl, movie.get("poster", ""), movie.get("title", "")))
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
