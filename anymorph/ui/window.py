"""Ventana principal de AnyMorph 2.0."""

from __future__ import annotations

import threading
from pathlib import Path

from PyQt6.QtCore import QSettings, QSize, Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__, catalog, compat, converters, engine, sniff
from ..paths import extension_of
from .assets import app_icon, checkmark_icon
from .dialogs import FormatsDialog, SummaryDialog
from .icons import icon
from .theme import palette_for, stylesheet
from .widgets import (
    FileList,
    FileRow,
    FormatCombo,
    LogoMark,
    ToggleSwitch,
    divider,
)


def _human_size(size: int) -> str:
    """Tamaño legible con coma decimal."""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}".replace(".", ",")
        value /= 1024
    return f"{value:.1f} TB"


class ConversionWorker(QThread):
    """Ejecuta el motor de conversión fuera del hilo de la interfaz."""

    progress = pyqtSignal(int, int, str)
    file_done = pyqtSignal(object)
    all_done = pyqtSignal(object, bool)

    def __init__(self, plans: list[engine.Plan], output_dir: Path | None, overwrite: bool) -> None:
        super().__init__()
        self._plans = plans
        self._output_dir = output_dir
        self._overwrite = overwrite
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:  # noqa: D401 - método de QThread
        outcomes = engine.run(
            self._plans,
            self._output_dir,
            self._overwrite,
            on_start=lambda index, total, plan: self.progress.emit(
                index, total, plan.source.name
            ),
            on_done=self.file_done.emit,
            should_cancel=self._cancel.is_set,
        )
        self.all_done.emit(outcomes, self._cancel.is_set())


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        self.settings = settings or QSettings("AnyMorph", "AnyMorph")
        self.files: list[Path] = []
        self.target = ""
        self.output_dir: Path | None = None
        self.overwrite = False
        self._worker: ConversionWorker | None = None
        self._results: dict[str, engine.Outcome] = {}
        self._last_output_dir: Path | None = None
        self._theme_name = str(self.settings.value("theme", "dark") or "dark")
        self._palette = palette_for(self._theme_name)

        self.setWindowTitle(f"{APP_NAME} · conversor de archivos")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(1000, 680)
        self.resize(1180, 790)

        self._build_ui()
        self.apply_theme()
        self._restore_settings()
        self._refresh_targets()

    # ------------------------------------------------------------------ #
    # Construcción de la interfaz
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ------------------------------------------------------ barra superior
        topbar = QFrame()
        topbar.setObjectName("TopBar")
        bar = QHBoxLayout(topbar)
        bar.setContentsMargins(22, 11, 18, 11)
        bar.setSpacing(10)
        bar.addWidget(LogoMark(30))

        brand = QVBoxLayout()
        brand.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setObjectName("Brand")
        tag = QLabel("CONVERSOR DE ARCHIVOS")
        tag.setObjectName("BrandSub")
        brand.addWidget(name)
        brand.addWidget(tag)
        bar.addLayout(brand)
        bar.addStretch(1)

        self.theme_button = QPushButton()
        self.theme_button.setObjectName("IconButton")
        self.theme_button.setFixedSize(32, 32)
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.setToolTip("Cambiar entre tema oscuro y claro")
        self.theme_button.clicked.connect(self._toggle_theme)
        bar.addWidget(self.theme_button)

        self.formats_button = QPushButton("Formatos compatibles")
        self.formats_button.setObjectName("Ghost")
        self.formats_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.formats_button.clicked.connect(self._show_formats)
        bar.addWidget(self.formats_button)
        root.addWidget(topbar)

        # ------------------------------------------------------------ cuerpo
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(22, 18, 22, 18)
        body_layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Convierte cualquier archivo")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Arrastra archivos, elige la salida y convierte. Solo se ofrecen conversiones "
            "que funcionan en este equipo."
        )
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.files_chip = QLabel("0 archivos")
        self.files_chip.setObjectName("Chip")
        self.ready_chip = QLabel("0 listos")
        self.ready_chip.setObjectName("ChipAccent")
        self.size_chip = QLabel("0 B")
        self.size_chip.setObjectName("Chip")
        for chip in (self.files_chip, self.ready_chip, self.size_chip):
            chips.addWidget(chip)
        header.addLayout(chips)
        body_layout.addLayout(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(12)
        splitter.addWidget(self._build_files_card())
        splitter.addWidget(self._build_output_card())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([760, 356])
        body_layout.addWidget(splitter, 1)
        root.addWidget(body)

        QShortcut(QKeySequence.StandardKey.Open, self, activated=self._choose_files)
        QShortcut(QKeySequence.StandardKey.Delete, self, activated=self._remove_selected)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._start_conversion)

    def _build_files_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("ARCHIVOS")
        title.setObjectName("Section")
        head.addWidget(title)
        head.addStretch(1)

        filter_label = QLabel("Filtro")
        filter_label.setObjectName("Muted")
        self.filter_combo = FormatCombo()
        self.filter_combo.addItems(list(catalog.CATEGORIES))
        self.filter_combo.setFixedWidth(124)
        self.filter_combo.setToolTip("Qué tipos aparecen al pulsar «Añadir archivos».")
        self.filter_combo.currentTextChanged.connect(self._on_filter_changed)
        head.addWidget(filter_label)
        head.addWidget(self.filter_combo)

        self.clear_button = QPushButton()
        self.clear_button.setObjectName("IconButton")
        self.clear_button.setFixedSize(32, 32)
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.setToolTip("Vaciar la lista")
        self.clear_button.clicked.connect(self._clear_files)
        head.addWidget(self.clear_button)

        self.add_button = QPushButton(" Añadir archivos")
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_button.clicked.connect(self._choose_files)
        head.addWidget(self.add_button)
        layout.addLayout(head)

        self.list_widget = FileList(self)
        self.list_widget.setMinimumHeight(280)
        self.list_widget.dropped.connect(self._add_files)
        layout.addWidget(self.list_widget, 1)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.hint = QLabel("Ningún archivo todavía")
        self.hint.setObjectName("Muted")
        foot.addWidget(self.hint)
        foot.addStretch(1)
        self.remove_button = QPushButton("Quitar seleccionados")
        self.remove_button.setObjectName("Ghost")
        self.remove_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_button.clicked.connect(self._remove_selected)
        foot.addWidget(self.remove_button)
        layout.addLayout(foot)
        return card

    def _build_output_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setMinimumWidth(330)
        card.setMaximumWidth(420)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        section = QLabel("SALIDA")
        section.setObjectName("Section")
        layout.addWidget(section)

        target_caption = QLabel("Formato de destino")
        target_caption.setObjectName("Muted")
        layout.addWidget(target_caption)

        self.target_combo = FormatCombo()
        self.target_combo.setObjectName("Target")
        self.target_combo.setMinimumHeight(44)
        self.target_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.target_combo.currentIndexChanged.connect(self._on_target_changed)
        layout.addWidget(self.target_combo)

        self.target_hint = QLabel("Selecciona archivos para ver los formatos posibles.")
        self.target_hint.setObjectName("Muted")
        self.target_hint.setWordWrap(True)
        layout.addWidget(self.target_hint)

        layout.addWidget(divider())

        destination_caption = QLabel("CARPETA DE DESTINO")
        destination_caption.setObjectName("Section")
        layout.addWidget(destination_caption)

        self.destination_value = QLabel("Junto al archivo original")
        self.destination_value.setObjectName("Path")
        self.destination_value.setMinimumHeight(34)
        layout.addWidget(self.destination_value)

        destination_row = QHBoxLayout()
        destination_row.setSpacing(6)
        self.output_button = QPushButton("Elegir carpeta…")
        self.output_button.setObjectName("Ghost")
        self.output_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.output_button.clicked.connect(self._choose_output_dir)
        self.reset_output_button = QPushButton("Usar la original")
        self.reset_output_button.setObjectName("Ghost")
        self.reset_output_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_output_button.clicked.connect(self._reset_output_dir)
        destination_row.addWidget(self.output_button)
        destination_row.addWidget(self.reset_output_button)
        destination_row.addStretch(1)
        layout.addLayout(destination_row)

        toggle_row = QHBoxLayout()
        toggle_row.setSpacing(8)
        overwrite_label = QLabel("Sobrescribir archivos existentes")
        overwrite_label.setObjectName("Muted")
        self.overwrite_check = ToggleSwitch()
        self.overwrite_check.setToolTip(
            "Si está desactivado, los nombres repetidos reciben « (1)», « (2)»…"
        )
        self.overwrite_check.toggled.connect(self._on_overwrite_changed)
        toggle_row.addWidget(overwrite_label, 1)
        toggle_row.addWidget(self.overwrite_check, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(toggle_row)

        layout.addWidget(divider())

        self.ready_label = QLabel("0 archivos listos")
        self.ready_label.setStyleSheet("font-size: 17px; font-weight: 700; letter-spacing: -0.3px;")
        layout.addWidget(self.ready_label)
        self.ready_hint = QLabel("Añade archivos para empezar.")
        self.ready_hint.setObjectName("Muted")
        self.ready_hint.setWordWrap(True)
        layout.addWidget(self.ready_hint)

        layout.addStretch(1)

        self.status = QLabel("Añade archivos para empezar.")
        self.status.setObjectName("Subtle")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setObjectName("Ghost")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(self._cancel_conversion)
        layout.addWidget(self.cancel_button)

        self.convert_button = QPushButton("Convertir")
        self.convert_button.setObjectName("Convert")
        self.convert_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.convert_button.setMinimumHeight(46)
        self.convert_button.clicked.connect(self._start_conversion)
        layout.addWidget(self.convert_button)
        return card

    # ------------------------------------------------------------------ #
    # Tema
    # ------------------------------------------------------------------ #

    def apply_theme(self) -> None:
        palette = palette_for(self._theme_name)
        self._palette = palette
        icon_path = checkmark_icon()
        application = QApplication.instance()
        if application is not None:
            application.setStyleSheet(
                stylesheet(palette, icon_path.as_posix() if icon_path else "")
            )

        FileRow.configure(
            palette.success, palette.danger, palette.muted, palette.accent, palette.warning
        )
        self.list_widget.configure(palette.border, palette.muted, palette.accent)
        self.filter_combo.configure(palette.muted)
        self.target_combo.configure(palette.text)
        self.overwrite_check.configure(palette.accent, palette.track, palette.surface)

        self.add_button.setIcon(icon("plus", palette.text, 15))
        self.add_button.setIconSize(QSize(15, 15))
        self.clear_button.setIcon(icon("trash", palette.text_secondary, 15))
        self.clear_button.setIconSize(QSize(15, 15))
        self.output_button.setIcon(icon("folder", palette.text_secondary, 14))
        self.output_button.setIconSize(QSize(14, 14))
        self.formats_button.setIcon(icon("info", palette.text_secondary, 14))
        self.formats_button.setIconSize(QSize(14, 14))
        self.convert_button.setIcon(icon("play", palette.accent_text, 16))
        self.convert_button.setIconSize(QSize(16, 16))
        self.theme_button.setIcon(
            icon("sun" if palette.name == "dark" else "moon", palette.text_secondary, 16)
        )
        self.theme_button.setIconSize(QSize(16, 16))
        self._refresh_states()

    def _toggle_theme(self) -> None:
        self._theme_name = "light" if self._theme_name == "dark" else "dark"
        self.settings.setValue("theme", self._theme_name)
        self.apply_theme()

    # ------------------------------------------------------------------ #
    # Preferencias
    # ------------------------------------------------------------------ #

    def _restore_settings(self) -> None:
        geometry = self.settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        saved_filter = str(self.settings.value("filter", catalog.TODOS))
        index = self.filter_combo.findText(saved_filter)
        self.filter_combo.setCurrentIndex(index if index >= 0 else 0)
        self.overwrite_check.setChecked(
            bool(self.settings.value("overwrite", False, type=bool))
        )
        self.overwrite = self.overwrite_check.isChecked()
        saved_output = str(self.settings.value("output_dir", "") or "")
        if saved_output and Path(saved_output).is_dir():
            self.output_dir = Path(saved_output)
        self._update_destination_label()

    def closeEvent(self, event) -> None:  # noqa: N802 - API de Qt
        if self._worker is not None:
            self._worker.cancel()
            self._worker.wait(3000)
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("filter", self.filter_combo.currentText())
        self.settings.setValue("overwrite", self.overwrite_check.isChecked())
        self.settings.setValue("output_dir", str(self.output_dir) if self.output_dir else "")
        self.settings.setValue("theme", self._theme_name)
        super().closeEvent(event)

    # ------------------------------------------------------------------ #
    # Archivos
    # ------------------------------------------------------------------ #

    def _choose_files(self) -> None:
        if self._worker is not None:
            return
        start = str(Path.home())
        last_dir = str(self.settings.value("last_dir", "") or "")
        if last_dir and Path(last_dir).is_dir():
            start = last_dir
        filter_text = catalog.file_dialog_filter(self.filter_combo.currentText())
        selected, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar archivos", start, filter_text
        )
        if selected:
            self._add_files(selected)

    def _add_files(self, paths: list[str]) -> None:
        added = 0
        folders = 0
        for raw in paths:
            path = Path(raw)
            if path.is_dir():
                folders += 1
                continue
            if not path.is_file():
                continue
            if any(existing == path for existing in self.files):
                continue
            self.files.append(path)
            added += 1

        if added:
            self._results.clear()
            self.settings.setValue("last_dir", str(Path(paths[0]).parent))
            self._rebuild_list()
            self._refresh_targets()
            self.status.setText(f"{added} archivo(s) añadidos.")
        if folders:
            self.status.setText(
                f"{folders} carpeta(s) ignorada(s): arrastra los archivos que quieras convertir."
            )

    def _rebuild_list(self) -> None:
        self.list_widget.clear()
        for path in self.files:
            item = QListWidgetItem()
            widget = FileRow(path, catalog.family_of(path))
            widget.remove_requested.connect(self._remove_path)
            item.setSizeHint(QSize(0, 58))
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, widget)
        self._refresh_states()

    def _remove_path(self, raw: str) -> None:
        if self._worker is not None:
            return
        self.files = [path for path in self.files if str(path) != raw]
        self._results.pop(raw, None)
        self._rebuild_list()
        self._refresh_targets()

    def _remove_selected(self) -> None:
        if self._worker is not None:
            return
        selected = [
            str(item.data(Qt.ItemDataRole.UserRole))
            for item in self.list_widget.selectedItems()
        ]
        if not selected:
            return
        self.files = [path for path in self.files if str(path) not in selected]
        for key in selected:
            self._results.pop(key, None)
        self._rebuild_list()
        self._refresh_targets()

    def _clear_files(self) -> None:
        if self._worker is not None or not self.files:
            return
        self.files.clear()
        self._results.clear()
        self._rebuild_list()
        self._refresh_targets()
        self.status.setText("Lista vacía.")
        self.hint.setText("Ningún archivo todavía")

    # ------------------------------------------------------------------ #
    # Estado y validación
    # ------------------------------------------------------------------ #

    def _best_target(self, targets: list[str]) -> str:
        """Destino que admite más archivos de la lista (desempate: orden del catálogo)."""
        best = targets[0] if targets else ""
        best_count = -1
        for target in targets:
            count = sum(
                1
                for path in self.files
                if isinstance(
                    converters.resolve(extension_of(path), target), converters.Route
                )
            )
            if count > best_count:
                best, best_count = target, count
        return best

    def _refresh_targets(self) -> None:
        targets = catalog.available_targets(self.files)
        previous = self.target
        self.target_combo.blockSignals(True)
        self.target_combo.clear()
        if targets:
            self.target_combo.setEnabled(True)
            for target in targets:
                self.target_combo.addItem(target, target)
                spec = next(
                    (
                        found
                        for path in self.files
                        if (found := compat.route_spec(extension_of(path), target))
                    ),
                    None,
                )
                if spec is not None:
                    detail = f"{spec.kind} · {spec.level} · {spec.engine_label}"
                    if spec.note:
                        detail += f"\n{spec.note}"
                    self.target_combo.setItemData(
                        self.target_combo.count() - 1,
                        detail,
                        Qt.ItemDataRole.ToolTipRole,
                    )
            chosen = previous if previous in targets else self._best_target(targets)
            index = targets.index(chosen)
            self.target_combo.setCurrentIndex(index)
            self.target = targets[index]
        else:
            self.target_combo.setEnabled(False)
            self.target_combo.addItem("—", "")
            self.target = ""
            if self.files:
                self.status.setText(
                    "Estos archivos no tienen ningún formato de salida compatible."
                )
            else:
                self.status.setText("Añade archivos para empezar.")
        self.target_combo.blockSignals(False)
        self._update_target_hint()
        self._refresh_states()
        self._refresh_summary()

    def _update_target_hint(self) -> None:
        """Explica el tipo de conversión y el aviso del destino elegido."""
        if not self.target:
            self.target_hint.setText(
                "Estos archivos no tienen ningún formato de salida compatible."
                if self.files
                else "Selecciona archivos para ver los formatos posibles."
            )
            return
        for path in self.files:
            extension = extension_of(path)
            route = converters.resolve(extension, self.target)
            if isinstance(route, converters.Route):
                level, kind, note = catalog.format_details(extension, self.target)
                text = f"{kind} · {level} · {route.engine}"
                if note:
                    text += f"\n{note}"
                compatible = len(self._compatible_files())
                text += f"\nSe convertirán {compatible} de {len(self.files)} archivos."
                self.target_hint.setText(text)
                return
        self.target_hint.setText("Ningún archivo de la lista admite este destino.")

    def _on_filter_changed(self, _value: str) -> None:
        self.settings.setValue("filter", self.filter_combo.currentText())

    def _on_target_changed(self, _index: int) -> None:
        self.target = str(self.target_combo.currentData() or "")
        self._results.clear()
        self._update_target_hint()
        self._refresh_states()
        self._refresh_summary()

    def _on_overwrite_changed(self, checked: bool) -> None:
        self.overwrite = bool(checked)

    def _state_for(self, path: Path) -> tuple[str, str]:
        try:
            size_text = _human_size(path.stat().st_size)
        except OSError:
            size_text = "—"
        family = catalog.family_of(path) or "Desconocido"

        result = self._results.get(str(path))
        if result is not None:
            if result.ok:
                names = ", ".join(output.name for output in result.outputs[:3])
                return "ok", f"Convertido → {names}"
            return "error", result.error or "Error desconocido"

        extension = extension_of(path)
        if not catalog.is_known(path):
            return "warn", f"Tipo no reconocido ({extension or 'sin extensión'}) · {size_text}"
        mismatch = sniff.mismatch_reason(path, extension)
        if mismatch:
            return "warn", mismatch
        if not converters.targets_for(extension):
            return "warn", converters.reason_for_source(extension)
        if not self.target:
            return "idle", f"{family} · {size_text}"
        route = converters.resolve(extension, self.target)
        if isinstance(route, converters.Route):
            return "idle", f"{family} · {size_text} · listo para convertir"
        if isinstance(route, converters.Unavailable):
            return "warn", route.reason
        return "warn", f"No compatible con {self.target} · {size_text}"

    def _refresh_states(self) -> None:
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            widget = self.list_widget.itemWidget(item)
            if isinstance(widget, FileRow):
                state, detail = self._state_for(Path(widget.path))
                widget.set_state(state, detail)
        if hasattr(self, "hint"):
            count = len(self.files)
            self.hint.setText(
                "Ningún archivo todavía"
                if not count
                else f"{count} archivo{'s' if count != 1 else ''} en la lista"
            )

    def _compatible_files(self) -> list[Path]:
        compatible: list[Path] = []
        if not self.target:
            return compatible
        for path in self.files:
            if not catalog.is_known(path):
                continue
            if isinstance(
                converters.resolve(extension_of(path), self.target), converters.Route
            ):
                compatible.append(path)
        return compatible

    def _refresh_summary(self) -> None:
        compatible = len(self._compatible_files())
        total = 0
        for path in self.files:
            try:
                total += path.stat().st_size
            except OSError:
                continue

        count = len(self.files)
        self.files_chip.setText(f"{count} archivo{'s' if count != 1 else ''}")
        self.size_chip.setText(_human_size(total))
        self.ready_chip.setText(
            f"{compatible} listo{'s' if compatible != 1 else ''}"
        )
        self.ready_label.setText(
            f"{compatible} archivo{'s' if compatible != 1 else ''} listo"
            f"{'s' if compatible != 1 else ''}"
        )

        if not self.files:
            self.ready_hint.setText("Añade archivos para empezar.")
        elif not self.target:
            self.ready_hint.setText("Ninguno de estos archivos tiene salida disponible.")
        else:
            family = catalog.family_of("archivo" + self.target) or "Archivo"
            self.ready_hint.setText(
                f"Salida {self.target.upper()} · {family} · {compatible} de "
                f"{len(self.files)} compatibles"
            )
        if self.target:
            self.target_hint.setToolTip(self.target)
        self._update_actions()

    def _update_actions(self) -> None:
        running = self._worker is not None
        compatible = len(self._compatible_files())
        self.target_combo.setEnabled(not running and bool(self.target))
        self.convert_button.setEnabled(not running and bool(compatible))
        self.convert_button.setToolTip(
            f"Convierte {compatible} archivo{'s' if compatible != 1 else ''}"
            if compatible
            else "Añade archivos compatibles con el formato elegido"
        )

    # ------------------------------------------------------------------ #
    # Destino
    # ------------------------------------------------------------------ #

    def _choose_output_dir(self) -> None:
        if self._worker is not None:
            return
        start = str(self.output_dir or Path.home())
        selected = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de destino", start
        )
        if selected:
            self.output_dir = Path(selected)
            self._update_destination_label()

    def _reset_output_dir(self) -> None:
        if self._worker is not None:
            return
        self.output_dir = None
        self._update_destination_label()

    def _update_destination_label(self) -> None:
        text = str(self.output_dir) if self.output_dir else "Junto al archivo original"
        metrics = self.destination_value.fontMetrics()
        width = max(150, self.destination_value.width() - 16)
        self.destination_value.setText(
            metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, width)
        )
        self.destination_value.setToolTip(text)

    def resizeEvent(self, event) -> None:  # noqa: N802 - API de Qt
        super().resizeEvent(event)
        if hasattr(self, "destination_value"):
            self._update_destination_label()

    # ------------------------------------------------------------------ #
    # Conversión
    # ------------------------------------------------------------------ #

    def _start_conversion(self) -> None:
        if self._worker is not None:
            return
        plans, skipped = engine.plan_conversions(self.files, self.target)
        if not plans:
            detail = "\n".join(f"• {item.source.name}: {item.reason}" for item in skipped[:8])
            QMessageBox.warning(
                self,
                "Nada que convertir",
                "Ningún archivo de la lista se puede convertir con el formato elegido."
                + (f"\n\n{detail}" if detail else ""),
            )
            return
        if skipped:
            detail = "\n".join(f"• {item.source.name}: {item.reason}" for item in skipped[:8])
            answer = QMessageBox.question(
                self,
                "Algunos archivos se omitirán",
                f"{len(skipped)} archivo(s) no se convertirán:\n\n{detail}\n\n"
                f"¿Continuar con los {len(plans)} archivo(s) compatibles?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._results.clear()
        self._last_output_dir = self.output_dir
        self._set_running(True)
        self.progress.setVisible(True)
        self.progress.setRange(0, len(plans))
        self.progress.setValue(0)
        self.status.setText("Preparando la conversión…")

        self._worker = ConversionWorker(plans, self.output_dir, self.overwrite)
        self._worker.progress.connect(self._on_progress)
        self._worker.file_done.connect(self._on_file_done)
        self._worker.all_done.connect(self._on_all_done)
        self._worker.start()

    def _set_running(self, running: bool) -> None:
        for widget in (
            self.add_button,
            self.remove_button,
            self.clear_button,
            self.filter_combo,
            self.target_combo,
            self.overwrite_check,
            self.output_button,
            self.reset_output_button,
            self.formats_button,
        ):
            widget.setEnabled(not running)
        self.list_widget.setEnabled(not running)
        self.cancel_button.setVisible(running)
        self.cancel_button.setEnabled(running)
        self.convert_button.setEnabled(False)
        if running:
            self.status.setText("Convirtiendo…")

    def _on_progress(self, index: int, total: int, name: str) -> None:
        self.progress.setValue(index - 1)
        self.status.setText(f"Convirtiendo {index} de {total}: {name}")
        self.status.setToolTip(name)
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            widget = self.list_widget.itemWidget(item)
            if isinstance(widget, FileRow) and Path(widget.path).name == name:
                widget.set_state("busy", "Convirtiendo…")
                break

    def _on_file_done(self, outcome: engine.Outcome) -> None:
        self._results[str(outcome.source)] = outcome
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            widget = self.list_widget.itemWidget(item)
            if isinstance(widget, FileRow) and Path(widget.path) == outcome.source:
                state, detail = self._state_for(outcome.source)
                widget.set_state(state, detail)
                break

    def _on_all_done(self, outcomes: list[engine.Outcome], cancelled: bool) -> None:
        if self._worker is not None:
            self._worker.wait(2000)
            self._worker.deleteLater()
            self._worker = None
        self._set_running(False)
        self.progress.setValue(len(outcomes))
        ok, failed = engine.summarize(outcomes)
        self.status.setText(
            f"{ok} archivo(s) convertidos, {failed} con errores."
            + (" Conversión cancelada." if cancelled else "")
        )
        self._refresh_states()
        self._refresh_summary()

        errors = [
            f"{outcome.source.name}: {outcome.error}"
            for outcome in outcomes
            if not outcome.ok and outcome.error
        ]
        destination = None
        for outcome in outcomes:
            if outcome.outputs:
                destination = outcome.outputs[0].parent
        if destination is None:
            destination = self._last_output_dir or (
                outcomes[0].source.parent if outcomes else None
            )

        dialog = SummaryDialog(ok, failed, cancelled, errors, destination, self)
        dialog.exec()
        if dialog.wants_open and destination is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(destination)))

    def _cancel_conversion(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.cancel_button.setEnabled(False)
            self.status.setText("Cancelando: se terminará el archivo en curso…")

    # ------------------------------------------------------------------ #
    # Ayuda
    # ------------------------------------------------------------------ #

    def _show_formats(self) -> None:
        FormatsDialog(__version__, catalog.support_report(), self).exec()
