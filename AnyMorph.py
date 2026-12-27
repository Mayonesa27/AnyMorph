"""AnyMorph - punto de entrada de la aplicación."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    from anymorph.bootstrap import ensure_dependencies

    if not ensure_dependencies():
        return 1

    from PyQt6.QtWidgets import QApplication

    from anymorph import APP_NAME, __version__
    from anymorph.ui.assets import app_icon
    from anymorph.ui.window import MainWindow

    application = QApplication(sys.argv)
    application.setApplicationName(APP_NAME)
    application.setApplicationDisplayName(f"{APP_NAME} {__version__}")
    application.setApplicationVersion(__version__)
    application.setOrganizationName(APP_NAME)
    application.setWindowIcon(app_icon())

    window = MainWindow()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
