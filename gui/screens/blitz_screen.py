from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)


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
