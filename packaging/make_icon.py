"""Draw src/authenticator/icon.ico. Run again only to change the icon."""

import sys
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen

SIZE = 256
TARGET = Path(__file__).parents[1] / "src" / "authenticator" / "icon.ico"

app = QGuiApplication(sys.argv)
image = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
painter = QPainter(image)
painter.setRenderHint(QPainter.RenderHint.Antialiasing)
painter.setPen(Qt.PenStyle.NoPen)
painter.setBrush(QColor("#1f5fbf"))
painter.drawRoundedRect(QRectF(8, 8, 240, 240), 52, 52)
painter.setBrush(Qt.BrushStyle.NoBrush)
ring = QRectF(60, 60, 136, 136)
painter.setPen(QPen(QColor(255, 255, 255, 80), 20))
painter.drawEllipse(ring)
painter.setPen(QPen(Qt.GlobalColor.white, 20, cap=Qt.PenCapStyle.RoundCap))
painter.drawArc(ring, 90 * 16, -250 * 16)
painter.drawLine(QPointF(128, 128), QPointF(128, 96))
painter.end()
if not image.save(str(TARGET)):
    sys.exit(f"Could not write {TARGET}")
