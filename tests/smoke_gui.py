"""Prueba de humo de la interfaz 2.0 de AnyMorph (sin ventanas reales)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import QSettings  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from anymorph import APP_NAME, __version__, catalog  # noqa: E402
from anymorph.ui.widgets import FileRow  # noqa: E402
from anymorph.ui.window import MainWindow  # noqa: E402


def main() -> int:
    app = QApplication([])
    settings = QSettings(
        str(Path(tempfile.gettempdir()) / "anymorph_smoke.ini"),
        QSettings.Format.IniFormat,
    )
    settings.clear()
    window = MainWindow(settings=settings)
    window.show()

    problems: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    check(__version__ == "3.0.0", f"versión inesperada: {__version__}")
    check(window.list_widget.count() == 0, "la lista debería empezar vacía")
    check(window.convert_button.isEnabled() is False,
          "Convertir debería empezar deshabilitado")
    check(window._theme_name == "dark", "el tema inicial debería ser oscuro")
    check("Audio" in catalog.CATEGORIES and "Video" in catalog.CATEGORIES,
          "faltan las familias de audio y vídeo")

    window._add_files([str(ROOT / "README.md")])
    check(window.list_widget.count() == 1, "debería haber un archivo en la lista")
    check(window.target != "", "debería haber un formato de destino")
    check(window.convert_button.isEnabled() is True,
          "Convertir debería activarse con un Markdown")
    row = window.list_widget.itemWidget(window.list_widget.item(0))
    check(isinstance(row, FileRow), "la fila no es un FileRow")
    check(window.files_chip.text() == "1 archivo", f"chip: {window.files_chip.text()!r}")
    check(window.ready_chip.text().startswith("1 listo"), f"chip: {window.ready_chip.text()!r}")
    check("listo" in window.ready_label.text(), f"resumen: {window.ready_label.text()!r}")

    window._toggle_theme()
    check(window._theme_name == "light", "el tema no cambió a claro")
    window._toggle_theme()
    check(window._theme_name == "dark", "el tema no volvió a oscuro")

    unknown = Path(tempfile.gettempdir()) / "anymorph_desconocido.zzz"
    unknown.write_text("x", encoding="utf-8")
    window._add_files([str(unknown)])
    check(window.list_widget.count() == 2, "debería haberse añadido el segundo archivo")
    unknown.unlink(missing_ok=True)

    window._clear_files()
    check(window.list_widget.count() == 0, "la lista no se vació")

    window.close()
    settings.clear()
    app.quit()

    if problems:
        print("FALLOS:")
        for item in problems:
            print(f"  - {item}")
        return 1
    print(f"smoke 2.3 OK · {APP_NAME} {__version__} · tema {window._theme_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
