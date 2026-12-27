"""Widgets propios del rediseño de AnyMorph 2.0."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QDragEnterEvent, QDropEvent, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..paths import extension_of
from .assets import app_pixmap
from .icons import icon

FAMILY_COLORS = {
    "Imagen": "#60a5fa",
    "Documento": "#a78bfa",
    "Texto": "#34d399",
    "Código": "#f472b6",
    "Comprimido": "#fbbf24",
    "Base de datos": "#22d3ee",
    "Audio": "#f59e0b",
    "Video": "#f43f5e",
}
FALLBACK_COLOR = "#7f938d"


def family_color(family: str | None) -> str:
    return FAMILY_COLORS.get(family or "", FALLBACK_COLOR)


def _tint(color: str, alpha: float) -> str:
    value = QColor(color)
    return f"rgba({value.red()}, {value.green()}, {value.blue()}, {int(alpha * 255)})"


def badge_text(path: Path) -> str:
    extension = extension_of(path).lstrip(".").upper()
    if not extension:
        return "FILE"
    return extension if len(extension) <= 6 else extension[:6]


def divider() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFixedHeight(1)
    return line


class LogoMark(QWidget):
    """Logotipo pintado (degradado jade + doble flecha)."""

    def __init__(self, size: int = 32, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._pixmap = app_pixmap(size)

    def paintEvent(self, _event) -> None:  # noqa: N802 - API de Qt
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.drawPixmap(0, 0, self._pixmap)
        painter.end()


class FileRow(QWidget):
    """Fila de la lista: tipo, nombre, detalle, estado y quitar."""

    remove_requested = pyqtSignal(str)
    _state_colors = {
        "idle": "#7f938d",
        "ok": "#4ade80",
        "error": "#ff6b6b",
        "warn": "#f5c451",
        "busy": "#2ee0b4",
    }

    @classmethod
    def configure(cls, success: str, danger: str, muted: str, accent: str, warning: str) -> None:
        cls._state_colors = {
            "idle": muted,
            "ok": success,
            "error": danger,
            "warn": warning,
            "busy": accent,
        }

    def __init__(self, path: Path, family: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.path = str(path)
        self.family = family or ""
        self._name = path.name
        self._detail = ""
        self._state = "idle"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 7, 8, 7)
        layout.setSpacing(10)

        color = family_color(self.family)
        self.badge = QLabel(badge_text(path), self)
        self.badge.setObjectName("Badge")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedSize(42, 42)
        self.badge.setStyleSheet(
            f"background-color: {_tint(color, 0.16)}; color: {color};"
            "border-radius: 9px; font-size: 8px; font-weight: 800;"
        )
        self.badge.setToolTip(self.family or "Tipo desconocido")

        self.name_label = QLabel(self._name, self)
        self.name_label.setObjectName("RowName")
        self.name_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.detail_label = QLabel("", self)
        self.detail_label.setObjectName("RowDetail")
        self.detail_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        texts = QVBoxLayout()
        texts.setContentsMargins(0, 0, 0, 0)
        texts.setSpacing(2)
        texts.addWidget(self.name_label)
        texts.addWidget(self.detail_label)

        self.indicator = QLabel(self)
        self.indicator.setFixedSize(6, 6)

        self.remove_button = QPushButton(self)
        self.remove_button.setObjectName("IconButton")
        self.remove_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_button.setFixedSize(26, 26)
        self.remove_button.setIcon(icon("close", "#7f938d", 14))
        self.remove_button.setIconSize(QSize(14, 14))
        self.remove_button.setToolTip("Quitar de la lista")
        self.remove_button.clicked.connect(lambda: self.remove_requested.emit(self.path))

        layout.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(texts, 1)
        layout.addWidget(self.indicator, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.set_state("idle", "")

    def set_state(self, state: str, detail: str = "") -> None:
        self._state = state
        self._detail = detail
        color = self._state_colors.get(state, self._state_colors["idle"])
        self.detail_label.setText(detail)
        self.detail_label.setVisible(bool(detail))

        if state == "idle":
            self.indicator.setPixmap(icon("clock", color, 14).pixmap(14, 14))
            self.indicator.setFixedSize(16, 16)
            self.indicator.setStyleSheet("")
            self.indicator.setToolTip("")
        else:
            name = {
                "ok": "check",
                "error": "close",
                "warn": "alert",
                "busy": "bolt",
            }.get(state, "clock")
            self.indicator.setPixmap(icon(name, color, 16).pixmap(16, 16))
            self.indicator.setFixedSize(16, 16)
            self.indicator.setStyleSheet("")
            self.indicator.setToolTip(
                {
                    "ok": "Convertido",
                    "error": "Con error",
                    "warn": "No compatible con el formato elegido",
                    "busy": "Convirtiendo",
                }.get(state, "")
            )
        self.setToolTip(f"{self.path}\n{detail}".strip())
        self._apply_elision()

    def resizeEvent(self, event) -> None:  # noqa: N802 - API de Qt
        super().resizeEvent(event)
        self._apply_elision()

    def _apply_elision(self) -> None:
        available = max(180, self.width() - 130)
        name_width = int(available * 0.55)
        detail_width = max(80, available - name_width)
        self.name_label.setFixedWidth(name_width)
        self.name_label.setText(
            self.name_label.fontMetrics().elidedText(
                self._name, Qt.TextElideMode.ElideMiddle, name_width
            )
        )
        if self._detail:
            self.detail_label.setText(
                self.detail_label.fontMetrics().elidedText(
                    self._detail, Qt.TextElideMode.ElideRight, detail_width
                )
            )


class FileList(QListWidget):
    """Lista de archivos que acepta arrastrar y soltar y dibuja un estado vacío."""

    dropped = pyqtSignal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDropMode.DropOnly)
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.setObjectName("FilesList")
        self._border = QColor("#263632")
        self._muted = QColor("#647a73")
        self._accent = QColor("#2ee0b4")
        self.setMouseTracking(True)

    def configure(self, border: str, muted: str, accent: str) -> None:
        self._border = QColor(border)
        self._muted = QColor(muted)
        self._accent = QColor(accent)
        self.viewport().update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if not event.mimeData().hasUrls():
            super().dropEvent(event)
            return
        paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.isLocalFile() and url.toLocalFile()
        ]
        event.acceptProposedAction()
        if paths:
            self.dropped.emit(paths)

    def paintEvent(self, event) -> None:  # noqa: N802 - API de Qt
        super().paintEvent(event)
        if self.count() > 0:
            return

        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.viewport().rect()
        frame = QRectF(rect).adjusted(8, 8, -8, -8)

        pen = QPen(self._border)
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setWidth(1)
        pen.setDashPattern([5, 5])
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(frame, 12, 12)

        pixmap = icon("file", self._muted.name(), 36).pixmap(36, 36)
        center = rect.center()
        painter.drawPixmap(center.x() - 18, center.y() - 58, pixmap)

        title_font = QFont(self.font())
        title_font.setPointSizeF(11.5)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(self._muted)
        painter.drawText(
            QRectF(rect.left(), center.y() - 14, rect.width(), 24),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            "Arrastra tus archivos aquí",
        )

        hint_font = QFont(self.font())
        hint_font.setPointSizeF(9.5)
        painter.setFont(hint_font)
        painter.drawText(
            QRectF(rect.left(), center.y() + 12, rect.width(), 22),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            "o pulsa «Añadir archivos» · imágenes, audio, vídeo, documentos, texto, comprimidos y bases de datos",
        )
        painter.end()


class FormatCombo(QComboBox):
    """Desplegable con un chevron dibujado y color adaptable al tema."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.arrow_label = QLabel(self)
        self.arrow_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.arrow_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.arrow_label.setFixedSize(22, 22)
        self._arrow_color = "#7f938d"
        self._refresh_arrow()

    def configure(self, arrow_color: str) -> None:
        self._arrow_color = arrow_color
        self._refresh_arrow()

    def _refresh_arrow(self) -> None:
        self.arrow_label.setPixmap(
            icon("chevron", self._arrow_color, 14).pixmap(14, 14)
        )

    def resizeEvent(self, event) -> None:  # noqa: N802 - API de Qt
        super().resizeEvent(event)
        size = self.arrow_label.width()
        self.arrow_label.move(self.width() - size - 8, (self.height() - size) // 2)


class ToggleSwitch(QAbstractButton):
    """Conmutador pintado, con animación corta al cambiar de estado."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(42, 24)
        self._position = 0.0
        self._hover = False
        self._accent = QColor("#2ee0b4")
        self._track = QColor("#263632")
        self._knob = QColor("#0a100f")
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(140)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._animate)
        self.toggled.connect(self._start)

    def configure(self, accent: str, track: str, knob: str) -> None:
        self._accent = QColor(accent)
        self._track = QColor(track)
        self._knob = QColor(knob)
        self.update()

    def _animate(self, value) -> None:
        self._position = float(value)
        self.update()

    def _start(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._position)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    def enterEvent(self, event) -> None:  # noqa: N802 - API de Qt
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - API de Qt
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802 - API de Qt
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = 42.0
        height = 24.0
        track = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

        track_color = QColor(self._accent if self.isChecked() else self._track)
        if self._hover:
            track_color = track_color.lighter(112 if self.isChecked() else 118)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, height / 2, height / 2)

        diameter = 18.0
        x = track.left() + 3.0 + self._position * (width - diameter - 6.0)
        knob = QRectF(x, track.top() + 3.0, diameter, diameter)
        painter.setBrush(self._knob if self.isChecked() else QColor("#e9f5f1"))
        painter.drawEllipse(knob)
        painter.end()
