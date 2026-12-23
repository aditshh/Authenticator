"""Application start-up."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QLockFile
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from .vault import Vault, VaultError
from .window import MainWindow


def data_dir() -> Path:
    """Where accounts are stored. AUTHENTICATOR_DATA_DIR overrides it for development."""
    override = os.environ.get("AUTHENTICATOR_DATA_DIR")
    return Path(override) if override else Path(os.environ["LOCALAPPDATA"]) / "Authenticator"


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Authenticator")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.ico"))))

    folder = data_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        QMessageBox.critical(None, "Authenticator", f"The data folder couldn't be made: {error}")
        return 1

    # Two copies running at once would overwrite each other's changes.
    lock = QLockFile(str(folder / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, "Authenticator", "Authenticator is already open.")
        return 0

    try:
        vault = Vault(folder / "accounts.vault")
    except VaultError as error:
        QMessageBox.critical(
            None, "Authenticator", f"{error}\n\nThe file has not been changed:\n{folder}"
        )
        return 1

    window = MainWindow(vault)
    window.show()
    return app.exec()
