"""Diálogos de AnyMorph 2.0."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import icon
from .widgets import divider

_MONO = "font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 11px;"


def _title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("PageTitle")
    return label


def _card() -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("Card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    return card, layout


class FormatsDialog(QDialog):
    """Conversiones detectadas en este equipo, agrupadas por familia."""

    def __init__(self, version: str, report: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Conversiones disponibles")
        self.resize(760, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        layout.addWidget(_title("Conversiones disponibles"))
        subtitle = QLabel(
            f"AnyMorph {version} · detectadas en este equipo. Las que dependen de paquetes "
            "opcionales aparecen explicadas si no están instaladas."
        )
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        card, card_layout = _card()
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(report)
        text.setStyleSheet(_MONO)
        card_layout.addWidget(text)
        layout.addWidget(card, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Cerrar")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class SummaryDialog(QDialog):
    """Resultado de una conversión, con acceso a la carpeta de salida."""

    def __init__(
        self,
        ok: int,
        failed: int,
        cancelled: bool,
        errors: list[str],
        destination: Path | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Conversión finalizada")
        self.setMinimumWidth(520)
        self._destination = destination
        self.wants_open = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(12)
        state = "alert" if failed else "check"
        color = "#ff6b6b" if failed else "#2ee0b4"
        mark = QLabel()
        mark.setPixmap(icon(state, color, 34).pixmap(34, 34))
        mark.setFixedSize(38, 38)
        header.addWidget(mark, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel(
            "Conversión cancelada"
            if cancelled and not (ok or failed)
            else ("Terminada con incidencias" if failed else "Conversión completada")
        )
        title.setObjectName("PageTitle")
        detail = QLabel(
            "La operación se detuvo antes de terminar."
            if cancelled
            else "Los archivos convertidos están en la carpeta de destino."
        )
        detail.setObjectName("PageSubtitle")
        detail.setWordWrap(True)
        texts.addWidget(title)
        texts.addWidget(detail)
        header.addLayout(texts, 1)
        layout.addLayout(header)

        stats = QHBoxLayout()
        stats.setSpacing(8)
        ok_chip = QLabel(f"{ok} convertidos")
        ok_chip.setObjectName("ChipAccent")
        stats.addWidget(ok_chip)
        if failed:
            failed_chip = QLabel(f"{failed} con error")
            failed_chip.setObjectName("Chip")
            stats.addWidget(failed_chip)
        if cancelled:
            cancelled_chip = QLabel("Cancelado")
            cancelled_chip.setObjectName("Chip")
            stats.addWidget(cancelled_chip)
        stats.addStretch(1)
        layout.addLayout(stats)

        if errors:
            card, card_layout = _card()
            caption = QLabel("DETALLE DE LOS ERRORES")
            caption.setObjectName("Section")
            card_layout.addWidget(caption)
            text = QPlainTextEdit()
            text.setReadOnly(True)
            text.setPlainText("\n".join(errors[:20]))
            text.setMaximumHeight(170)
            text.setStyleSheet(_MONO)
            card_layout.addWidget(text)
            layout.addWidget(card)

        if destination is not None:
            path_row = QHBoxLayout()
            tag = QLabel("Destino")
            tag.setObjectName("Section")
            path_value = QLabel(str(destination))
            path_value.setObjectName("Path")
            path_value.setWordWrap(True)
            path_row.addWidget(tag, 0, Qt.AlignmentFlag.AlignTop)
            path_row.addWidget(path_value, 1)
            layout.addLayout(path_row)

        layout.addWidget(divider())
        buttons = QHBoxLayout()
        close_button = QPushButton("Cerrar")
        close_button.setObjectName("Ghost")
        close_button.clicked.connect(self.reject)
        buttons.addWidget(close_button)
        buttons.addStretch(1)
        if destination is not None:
            open_button = QPushButton("Abrir carpeta")
            open_button.setObjectName("Primary")
            open_button.setIcon(icon("folder", "#032019", 15))
            open_button.clicked.connect(self._open)
            buttons.addWidget(open_button)
        layout.addLayout(buttons)

    def _open(self) -> None:
        self.wants_open = True
        self.accept()
