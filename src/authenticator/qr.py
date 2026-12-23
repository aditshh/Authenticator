"""Find authenticator QR codes in images and on the screen."""

from __future__ import annotations

import zxingcpp
from PyQt6.QtGui import QGuiApplication, QImage


def find_links(image: QImage) -> list[str]:
    """Return the otpauth links of every QR code in the image."""
    if image.isNull():
        return []
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    pixels = gray.constBits().asstring(gray.sizeInBytes())
    # Rows are padded to 4 bytes, so a few extra columns at the right edge are included.
    view = memoryview(pixels).cast("B", shape=[gray.height(), gray.bytesPerLine()])
    results = zxingcpp.read_barcodes(
        view,
        formats=zxingcpp.BarcodeFormat.QRCode,
        text_mode=zxingcpp.TextMode.Plain,
    )
    return [r.text for r in results if r.text.lower().startswith("otpauth")]


def scan_screens() -> list[str]:
    """Return the distinct otpauth links visible on any monitor."""
    links: dict[str, None] = {}
    for screen in QGuiApplication.screens():
        for link in find_links(screen.grabWindow(0).toImage()):
            links[link] = None
    return list(links)
