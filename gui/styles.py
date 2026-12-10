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
