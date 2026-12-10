import asyncio
import sys
import qasync
from PyQt6.QtWidgets import QApplication, QMessageBox, QStackedWidget, QVBoxLayout, QWidget
from gui.config import (
    SCREEN_AUTH, SCREEN_BLITZ, SCREEN_LOBBY, SCREEN_MATCH, SCREEN_ROOM, SCREEN_SWIPE, SERVER_URL,
)
from gui.network import ServerConnection
from gui.screens.auth_screen import AuthScreen
from gui.screens.blitz_screen import BlitzScreen
from gui.screens.lobby_screen import LobbyScreen
from gui.screens.match_screen import MatchScreen
from gui.screens.room_screen import RoomScreen
from gui.screens.swipe_screen import SwipeScreen
from gui.styles import APP_STYLESHEET


def _run(coro):
    asyncio.ensure_future(coro)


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
