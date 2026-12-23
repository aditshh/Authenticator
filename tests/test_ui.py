import time

import pytest
import zxingcpp
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication, QDialogButtonBox

from authenticator import dialogs
from authenticator.dialogs import AddDialog, RenameDialog
from authenticator.otp import Account
from authenticator.qr import find_links
from authenticator.vault import Vault, VaultError
from authenticator.window import MainWindow

SECRET = "JBSWY3DPEHPK3PXP"
LINK = f"otpauth://totp/GitHub:jo?secret={SECRET}&issuer=GitHub&algorithm=SHA256&digits=8&period=60"


def qr_image(text):
    barcode = zxingcpp.create_barcode(text, zxingcpp.BarcodeFormat.QRCode)
    view = memoryview(barcode.to_image(scale=5))
    height, width = view.shape[:2]
    return QImage(view.tobytes(), width, height, width, QImage.Format.Format_Grayscale8).copy()


@pytest.fixture
def window(app, tmp_path):
    vault = Vault(tmp_path / "accounts.vault")
    vault.add(Account("GitHub", "jo", SECRET))
    vault.add(Account("Amazon", "sam", SECRET, digits=8))
    window = MainWindow(vault)
    window.show()
    yield window
    window.close()


def press_save(dialog):
    dialog.buttons.button(QDialogButtonBox.StandardButton.Save).click()


def test_each_account_shows_its_own_code(window):
    for card in window.cards:
        card.refresh(1_000_000)
        assert card.code_label.text().replace(" ", "") == card.account.code(1_000_000)
    assert [c.account.issuer for c in window.cards] == ["Amazon", "GitHub"]


def test_copy_puts_the_current_code_on_the_clipboard(window):
    card = window.cards[0]
    before = card.account.code(time.time())
    card.copy_button.click()
    after = card.account.code(time.time())
    assert QApplication.clipboard().text() in (before, after)
    assert card.copy_button.text() == "Copied"


def test_search_filters_and_reports_no_matches(window):
    window.search.setText("SAM")
    assert [c.isVisible() for c in window.cards] == [True, False]
    window.search.setText("nothing")
    assert window.empty.isVisible() and not window.scroll.isVisible()


def test_empty_state(app, tmp_path):
    window = MainWindow(Vault(tmp_path / "accounts.vault"))
    window.show()
    assert "No accounts yet" in window.empty.text() and window.empty.isVisible()
    window.close()


def test_pasting_a_link_fills_the_form_and_saves(app):
    saved = []
    dialog = AddDialog(saved.append)
    dialog.key.setText(LINK)
    assert dialog.key.text() == SECRET
    press_save(dialog)
    [account] = saved
    assert (account.issuer, account.name, account.algorithm, account.digits, account.period) == (
        "GitHub",
        "jo",
        "SHA256",
        8,
        60,
    )


def test_invalid_key_and_failed_save_keep_the_dialog_open(app):
    def fail(_):
        raise VaultError("disk full")

    dialog = AddDialog(fail)
    dialog.show()
    dialog.issuer.setText("GitHub")
    dialog.key.setText("not a key 1")
    press_save(dialog)
    assert dialog.isVisible() and "setup key" in dialog.message.text()
    dialog.key.setText(SECRET)
    press_save(dialog)
    assert dialog.isVisible() and dialog.message.text() == "disk full"
    dialog.close()


@pytest.mark.parametrize(
    ("links", "key", "error"),
    [([LINK], SECRET, ""), ([], "", "No authenticator QR"), ([LINK, "otpauth://x"], "", "More")],
)
def test_scan_results(app, monkeypatch, links, key, error):
    monkeypatch.setattr(dialogs.qr, "scan_screens", lambda: links)
    monkeypatch.setattr(dialogs, "_SCAN_DELAY_MS", 0)
    dialog = AddDialog(lambda _: None)
    dialog.show()
    dialog.scan_button.click()
    app.processEvents()
    assert dialog.key.text() == key
    assert dialog.message.text().startswith(error)
    assert dialog.scan_button.isEnabled() and dialog.windowOpacity() == 1
    dialog.close()


def test_rename_dialog(app):
    saved = []
    dialog = RenameDialog(
        Account("GitHub", "jo", SECRET), lambda issuer, name: saved.append((issuer, name))
    )
    dialog.name.setText("work")
    press_save(dialog)
    assert saved == [("GitHub", "work")]


def test_qr_codes_are_read_and_unrelated_ones_ignored(app):
    assert find_links(qr_image(LINK)) == [LINK]
    assert find_links(qr_image("https://example.com")) == []
    assert find_links(QImage()) == []
