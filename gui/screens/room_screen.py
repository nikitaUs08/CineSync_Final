from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QListWidget, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)
from ..config import AVAILABLE_GENRES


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
