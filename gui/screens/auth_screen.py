from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QLabel, QLineEdit,
    QPushButton, QTabWidget, QVBoxLayout, QWidget,
)
from ..config import AVAILABLE_GENRES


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
