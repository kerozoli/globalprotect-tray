#!/usr/bin/env python3
"""Generate the bundled per-state tray icons.

Run from the repository root::

    QT_QPA_PLATFORM=offscreen python3 tools/generate_icons.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

ROOT = Path(__file__).resolve().parent.parent
OUT_DIRS = [
    ROOT / "globalprotect_tray" / "assets",
    ROOT / "plasmoid" / "contents" / "icons",
]
SIZE = 64

COLORS = {
    "connected": "#27ae60",
    "disconnected": "#8e9499",
    "connecting": "#f39c12",
    "ondemand": "#3498db",
    "error": "#e74c3c",
}

GLYPHS = {
    "connected": [(22, 33), (29, 40), (43, 25)],
    "disconnected": [((23, 25), (41, 43)), ((41, 25), (23, 43))],
}


def shield_path() -> QPainterPath:
    path = QPainterPath()
    path.moveTo(32, 10)
    path.lineTo(50, 17)
    path.lineTo(50, 33)
    path.cubicTo(50, 44, 42, 52, 32, 56)
    path.cubicTo(22, 52, 14, 44, 14, 33)
    path.lineTo(14, 17)
    path.closeSubpath()
    return path


def draw_icon(state: str) -> QImage:
    image = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    painter.setBrush(QColor(COLORS[state]))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QRectF(2, 2, SIZE - 4, SIZE - 4))

    painter.setBrush(QColor("white"))
    painter.drawPath(shield_path())

    color = QColor(COLORS[state])
    if state == "connected":
        pen = QPen(color, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        points = GLYPHS["connected"]
        for start, end in zip(points, points[1:]):
            painter.drawLine(QPointF(*start), QPointF(*end))
    elif state == "disconnected":
        pen = QPen(color, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for start, end in GLYPHS["disconnected"]:
            painter.drawLine(QPointF(*start), QPointF(*end))
    elif state == "connecting":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        for x in (22, 32, 42):
            painter.drawEllipse(QPointF(x, 37), 4, 4)
    elif state == "ondemand":
        pen = QPen(color, 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(26, 24), QPointF(26, 41))
        painter.drawLine(QPointF(38, 24), QPointF(38, 41))
    else:  # error
        pen = QPen(color, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(32, 22), QPointF(32, 37))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(32, 45), 3.2, 3.2)

    painter.end()
    return image


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    for out_dir in OUT_DIRS:
        out_dir.mkdir(parents=True, exist_ok=True)
        for state in COLORS:
            path = out_dir / f"gp-{state}.png"
            if not draw_icon(state).save(str(path), "PNG"):
                print(f"failed to write {path}", file=sys.stderr)
                return 1
            print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
