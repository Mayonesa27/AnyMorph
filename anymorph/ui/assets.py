"""Recursos gráficos generados en tiempo de ejecución."""

from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap

from .icons import morph_path

_ICON_SIZE = 16


def config_directory() -> Path:
    """Carpeta donde AnyMorph guarda sus recursos generados."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        return Path(base) / "AnyMorph"
    return Path.home() / ".anymorph"


def checkmark_icon() -> Path | None:
    """Crea (una sola vez) la marca de las casillas y devuelve su ruta."""
    directory = config_directory() / "ui"
    target = directory / "check-2.0.png"
    if target.is_file() and target.stat().st_size > 0:
        return target

    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None

    pixmap = QPixmap(_ICON_SIZE, _ICON_SIZE)
    if pixmap.isNull():
        return None
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor("#ffffff"))
    pen.setWidthF(2.2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline(
        [QPointF(3.4, 8.4), QPointF(6.3, 11.6), QPointF(12.6, 4.3)]
    )
    painter.end()

    if pixmap.save(str(target), "PNG"):
        return target
    return None


def app_pixmap(size: int = 64) -> QPixmap:
    """Logotipo: cuadro redondeado con degradado jade y la doble flecha."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0.0, QColor("#5bf3cb"))
    gradient.setColorAt(1.0, QColor("#0b8f72"))
    painter.setBrush(QBrush(gradient))
    painter.setPen(Qt.PenStyle.NoPen)
    radius = size * 0.27
    painter.drawRoundedRect(QRectF(0.6, 0.6, size - 1.2, size - 1.2), radius, radius)

    painter.scale(size / 30.0, size / 30.0)
    painter.translate(3.0, 3.0)
    pen = QPen(QColor("#f2fffb"))
    pen.setWidthF(1.55)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(morph_path())
    painter.end()
    return pixmap


def app_icon() -> QIcon:
    """Icono de ventana en varios tamaños."""
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(app_pixmap(size))
    return result
