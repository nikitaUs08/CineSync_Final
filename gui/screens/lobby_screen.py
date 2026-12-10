from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)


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
