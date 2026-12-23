"""The main window: a searchable list of accounts with live codes."""

from __future__ import annotations

import html
import time

from PyQt6.QtCore import QMimeData, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QKeySequence, QPainter, QPalette, QPen, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .dialogs import AddDialog, RenameDialog
from .otp import Account
from .vault import Vault, VaultError

_REFRESH_MS = 200
_COPIED_MS = 1500
_CLEAR_CLIPBOARD_MS = 30_000
_EXPIRING_SECONDS = 5
_EXPIRING_COLOR = QColor("#d9483b")

STYLE = """
QFrame#card { background: palette(base); border: 1px solid palette(midlight); border-radius: 10px; }
QLabel#title { font-size: 14px; font-weight: 600; }
QLabel#code { font-family: Consolas; font-size: 30px; font-weight: 600; }
QLabel#empty { font-size: 14px; }
QLabel#error { color: #d9483b; }
QLineEdit { padding: 6px 8px; }
QPushButton { padding: 6px 14px; }
QToolButton { padding: 6px 8px; font-size: 9px; }
QToolButton::menu-indicator { image: none; }
"""


def copy_code(code: str) -> None:
    """Copy a code, keep it out of Windows clipboard history, and clear it after a while."""
    data = QMimeData()
    data.setText(code)
    for name in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory"):
        data.setData(f'application/x-qt-windows-mime;value="{name}"', bytes(4))
    clipboard = QApplication.clipboard()
    clipboard.setMimeData(data)

    def clear() -> None:
        if clipboard.text() == code:
            clipboard.clear()

    QTimer.singleShot(_CLEAR_CLIPBOARD_MS, clear)


class ElidedLabel(QLabel):
    """One line of plain text that shortens with "…" instead of widening the window."""

    def __init__(self, text: str, name: str = "") -> None:
        super().__init__(text, objectName=name, textFormat=Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _event) -> None:
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        self.setToolTip(html.escape(self.text()) if text != self.text() else "")
        painter = QPainter(self)
        painter.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        painter.drawText(self.rect(), self.alignment(), text)


class Countdown(QWidget):
    """A ring that empties as the current code runs out."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(34, 34)
        self._left = 0.0
        self._period = 1

    def set_time(self, left: float, period: int) -> None:
        self._left, self._period = left, period
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        palette = self.palette()
        painter.setPen(QPen(palette.color(QPalette.ColorRole.Midlight), 3))
        painter.drawEllipse(area)
        expiring = self._left <= _EXPIRING_SECONDS
        # The active colour, because the highlight turns grey in windows without focus.
        accent = palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight)
        color = _EXPIRING_COLOR if expiring else accent
        painter.setPen(QPen(color, 3, cap=Qt.PenCapStyle.RoundCap))
        # Qt measures angles in sixteenths of a degree, starting at three o'clock.
        painter.drawArc(area, 90 * 16, round(self._left / self._period * 360 * 16))
        painter.setPen(palette.color(QPalette.ColorRole.Text))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(int(self._left) or 1))


class AccountCard(QFrame):
    def __init__(self, account: Account, window: MainWindow) -> None:
        super().__init__(objectName="card")
        self.account = account
        self._code = ""

        title = ElidedLabel(account.title, "title")
        subtitle = ElidedLabel(account.subtitle)
        subtitle.setVisible(bool(account.subtitle))
        self.code_label = QLabel(objectName="code")
        self.countdown = Countdown()

        self.copy_button = QPushButton("Copy")
        self.copy_button.setAccessibleName(f"Copy code for {account.title} {account.subtitle}")
        self.copy_button.clicked.connect(self.copy)
        self._copied_timer = QTimer(self, singleShot=True, interval=_COPIED_MS)
        self._copied_timer.timeout.connect(lambda: self.copy_button.setText("Copy"))

        menu = QMenu(self)
        menu.addAction("Rename", lambda: window.rename_account(account))
        menu.addAction("Delete", lambda: window.delete_account(account))
        more = QToolButton(text="•••", autoRaise=True)
        more.setAccessibleName(f"More options for {account.title} {account.subtitle}")
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        more.setMenu(menu)

        heading = QHBoxLayout()
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(title)
        names.addWidget(subtitle)
        heading.addLayout(names, 1)
        heading.addWidget(more, 0, Qt.AlignmentFlag.AlignTop)

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.code_label, 1)
        row.addWidget(self.countdown)
        row.addWidget(self.copy_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 12, 12)
        layout.addLayout(heading)
        layout.addLayout(row)

    def refresh(self, now: float) -> None:
        code = self.account.code(now)
        if code != self._code:
            self._code = code
            middle = (len(code) + 1) // 2
            self.code_label.setText(f"{code[:middle]} {code[middle:]}")
        self.countdown.set_time(self.account.seconds_left(now), self.account.period)

    def copy(self) -> None:
        copy_code(self.account.code(time.time()))
        self.copy_button.setText("Copied")
        self._copied_timer.start()

    def matches(self, query: str) -> bool:
        return query in f"{self.account.issuer} {self.account.name}".casefold()


class MainWindow(QMainWindow):
    def __init__(self, vault: Vault) -> None:
        super().__init__()
        self.vault = vault
        self.cards: list[AccountCard] = []
        self.setWindowTitle("Authenticator")
        self._apply_style()
        # Style sheets keep the old colours when Windows switches between light and dark.
        QApplication.styleHints().colorSchemeChanged.connect(
            self._apply_style, Qt.ConnectionType.QueuedConnection
        )
        self.setMinimumSize(360, 360)
        self.resize(420, 620)

        self.search = QLineEdit(placeholderText="Search accounts", clearButtonEnabled=True)
        self.search.textChanged.connect(self._filter)
        self.add_button = QPushButton("Add account")
        self.add_button.clicked.connect(self.add_account)
        toolbar = QHBoxLayout()
        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.add_button)

        self.empty = QLabel(wordWrap=True, objectName="empty")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        content = QWidget()
        self._list = QVBoxLayout(content)
        self._list.setContentsMargins(0, 0, 0, 0)
        self._list.setSpacing(10)
        self._list.addStretch()
        self.scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(content)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.addLayout(toolbar)
        layout.addWidget(self.empty, 1)
        layout.addWidget(self.scroll, 1)
        self.setCentralWidget(central)

        QShortcut(QKeySequence.StandardKey.Find, self, self.search.setFocus)
        QShortcut(QKeySequence.StandardKey.New, self, self.add_account)

        self._timer = QTimer(self, interval=_REFRESH_MS)
        self._timer.timeout.connect(self._refresh_codes)
        self._timer.start()
        self._rebuild()

    def _apply_style(self) -> None:
        self.setStyleSheet("")
        self.setStyleSheet(STYLE)

    def add_account(self) -> None:
        if AddDialog(self.vault.add, self).exec():
            self.search.clear()
            self._rebuild()

    def rename_account(self, account: Account) -> None:
        def save(issuer: str, name: str) -> None:
            self.vault.rename(account.id, issuer, name)

        if RenameDialog(account, save, self).exec():
            self._rebuild()

    def delete_account(self, account: Account) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Delete account")
        box.setTextFormat(Qt.TextFormat.PlainText)
        label = f"{account.title} ({account.subtitle})" if account.subtitle else account.title
        box.setText(f"Delete {label}?")
        box.setInformativeText(
            "You won't be able to get codes for it here again. Two-step sign-in stays on at "
            "the website, so turn it off or move it to another device first."
        )
        delete = box.addButton("Delete", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.exec()
        if box.clickedButton() is not delete:
            return
        try:
            self.vault.remove(account.id)
        except VaultError as error:
            QMessageBox.critical(self, "Authenticator", str(error))
        self._rebuild()

    def _rebuild(self) -> None:
        for card in self.cards:
            self._list.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.cards = [AccountCard(account, self) for account in self.vault.accounts]
        for index, card in enumerate(self.cards):
            self._list.insertWidget(index, card)
        self._refresh_codes()
        self._filter()

    def _refresh_codes(self) -> None:
        now = time.time()
        for card in self.cards:
            card.refresh(now)

    def _filter(self) -> None:
        query = self.search.text().strip().casefold()
        found = False
        for card in self.cards:
            matches = card.matches(query)
            card.setVisible(matches)
            found = found or matches
        self.empty.setText(
            "No accounts match your search."
            if self.cards
            else "No accounts yet.\nSelect “Add account” to set up your first one."
        )
        self.empty.setVisible(not found)
        self.scroll.setVisible(found)
        self.search.setEnabled(bool(self.cards))
