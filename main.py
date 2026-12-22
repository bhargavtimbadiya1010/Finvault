"""FinVault — Personal Finance Dashboard entry point."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from app.config import APP_NAME
from app.database import Database
from app.repository import FinanceRepository
from app.seed import ensure_demo_user
from app.ui.icons import app_logo_icon
from app.ui.login_window import LoginWindow
from app.ui.main_window import MainWindow
from app.ui.splash_screen import SplashScreen


class FinVaultApp:
    """Manages clean window lifecycle: Splash -> Login -> MainWindow."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.db: Database | None = None
        self.repo: FinanceRepository | None = None
        self.splash: SplashScreen | None = None
        self.login_win: LoginWindow | None = None
        self.main_win: MainWindow | None = None

    def _initialize_backend(self) -> None:
        """Initialize SQLite vault & demo account smoothly during splash animation."""
        self.db = Database()
        self.repo = FinanceRepository(self.db)
        ensure_demo_user(self.repo)

    def start(self) -> None:
        self.splash = SplashScreen(on_init=self._initialize_backend, duration_ms=2300)
        self.splash.finished.connect(self._on_splash_done)
        self.splash.start()

    def _on_splash_done(self) -> None:
        if self.splash is not None:
            self.splash.deleteLater()
            self.splash = None
        if self.repo is None:
            self._initialize_backend()
        self.show_login()

    def show_login(self) -> None:
        assert self.repo is not None
        if self.main_win is not None:
            self.main_win.close()
            self.main_win.deleteLater()
            self.main_win = None
        self.login_win = LoginWindow(self.repo)
        self.login_win.authenticated.connect(self.show_main)
        self.login_win.show()

    def show_main(self, user: dict) -> None:
        assert self.repo is not None
        if self.login_win is not None:
            self.login_win.close()
            self.login_win.deleteLater()
            self.login_win = None
        self.main_win = MainWindow(self.repo, user)
        self.main_win.logout_requested.connect(self.show_login)
        self.main_win.show()


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))
    app.setWindowIcon(app_logo_icon())

    controller = FinVaultApp(app)
    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
