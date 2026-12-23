"""Dialogs for adding and renaming accounts."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import qr
from .otp import (
    ALGORITHMS,
    MAX_DIGITS,
    MAX_PERIOD,
    MIN_DIGITS,
    MIN_PERIOD,
    Account,
    OtpError,
    parse_uri,
)
from .vault import VaultError

# Time for Windows to repaint what was behind our windows before the screen is captured.
_SCAN_DELAY_MS = 300


class _AccountDialog(QDialog):
    """Service and account fields, an error line, and Save/Cancel buttons."""

    def __init__(self, title: str, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(380)

        self.issuer = QLineEdit(placeholderText="For example, GitHub")
        self.name = QLineEdit(placeholderText="Email or username")
        self.form = QFormLayout()
        self.form.addRow("&Service", self.issuer)
        self.form.addRow("&Account", self.name)

        self.message = QLabel(wordWrap=True, objectName="error")
        self.message.hide()

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self._try_save)
        self.buttons.rejected.connect(self.reject)

        self.body = QVBoxLayout(self)
        self.body.setSpacing(12)
        self.body.addLayout(self.form)
        self.body.addWidget(self.message)
        self.body.addWidget(self.buttons)

    def show_error(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _try_save(self) -> None:
        try:
            self._save()
        except (OtpError, VaultError) as error:
            self.show_error(str(error))
        else:
            self.accept()

    def _save(self) -> None:
        raise NotImplementedError


class AddDialog(_AccountDialog):
    def __init__(self, on_save: Callable[[Account], None], parent: QWidget | None = None) -> None:
        super().__init__("Add account", parent)
        self._on_save = on_save

        self.scan_button = QPushButton("Scan QR code on screen")
        self.scan_button.setAutoDefault(False)
        self.scan_button.clicked.connect(self._start_scan)
        hint = QLabel(
            "Open the QR code in your browser, then scan it. "
            "Or type the setup key the website gives you.",
            wordWrap=True,
        )
        self.body.insertWidget(0, hint)
        self.body.insertWidget(1, self.scan_button)

        self.key = QLineEdit(placeholderText="Setup key or otpauth:// link")
        self.key.textChanged.connect(self._fill_from_link)
        self.form.insertRow(0, "Setup &key", self.key)

        self.algorithm = QComboBox()
        self.algorithm.addItems(ALGORITHMS)
        self.digits = QSpinBox(minimum=MIN_DIGITS, maximum=MAX_DIGITS, value=6)
        self.period = QSpinBox(minimum=MIN_PERIOD, maximum=MAX_PERIOD, value=30, suffix=" seconds")
        advanced = QGroupBox("Advanced (most accounts use the defaults)")
        advanced_form = QFormLayout(advanced)
        advanced_form.addRow("A&lgorithm", self.algorithm)
        advanced_form.addRow("&Digits", self.digits)
        advanced_form.addRow("&Period", self.period)
        self.body.insertWidget(3, advanced)

        self.key.setFocus()

    def _fill_from_link(self, text: str) -> None:
        self.show_error("")
        if not text.strip().lower().startswith("otpauth"):
            return
        try:
            account = parse_uri(text)
        except OtpError as error:
            self.show_error(str(error))
            return
        self.issuer.setText(account.issuer)
        self.name.setText(account.name)
        self.algorithm.setCurrentText(account.algorithm)
        self.digits.setValue(account.digits)
        self.period.setValue(account.period)
        self.key.setText(account.secret)

    def _start_scan(self) -> None:
        self.show_error("")
        self.scan_button.setEnabled(False)
        # Hiding a modal dialog would close it, so make our windows see-through instead.
        self._faded = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
        for window in self._faded:
            window.setWindowOpacity(0)
        QTimer.singleShot(_SCAN_DELAY_MS, self._finish_scan)

    def _finish_scan(self) -> None:
        try:
            links = qr.scan_screens()
        finally:
            for window in self._faded:
                window.setWindowOpacity(1)
            self.scan_button.setEnabled(True)
        if not links:
            self.show_error(
                "No authenticator QR code found. "
                "Make sure the whole code is visible, then try again."
            )
        elif len(links) > 1:
            self.show_error("More than one QR code is visible. Show only the one you want to add.")
        else:
            self.key.setText(links[0])

    def _save(self) -> None:
        self._on_save(
            Account(
                issuer=self.issuer.text(),
                name=self.name.text(),
                secret=self.key.text(),
                algorithm=self.algorithm.currentText(),
                digits=self.digits.value(),
                period=self.period.value(),
            )
        )


class RenameDialog(_AccountDialog):
    def __init__(
        self,
        account: Account,
        on_save: Callable[[str, str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("Rename account", parent)
        self._on_save = on_save
        self.issuer.setText(account.issuer)
        self.name.setText(account.name)

    def _save(self) -> None:
        self._on_save(self.issuer.text(), self.name.text())
