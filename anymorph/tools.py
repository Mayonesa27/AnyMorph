"""Programas que viajan dentro del ejecutable.

7-Zip y Pandoc no se instalan en Windows: van en el paquete. PyInstaller los deja
en su carpeta temporal al arrancar. Pandoc pesa mucho, así que se guarda
comprimido y se descomprime la primera vez que hace falta. Al cerrar, la carpeta
temporal se borra.
"""

from __future__ import annotations

import atexit
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

_cleanup_done = False
_cache: dict[str, Path] = {}


def _folders() -> list[Path]:
    """Carpetas donde puede estar la herramienta."""
    folders: list[Path] = []
    bundled = getattr(sys, "_MEIPASS", "")
    if bundled:
        folders.append(Path(bundled) / "tools")
    folders.append(Path(__file__).resolve().parents[1] / "tools")
    return folders


def _work_dir() -> Path:
    folder = Path(tempfile.gettempdir()) / "anymorph-herramientas"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _cleanup() -> None:
    global _cleanup_done
    if _cleanup_done or not _cache:
        return
    _cleanup_done = True
    folder = _work_dir()
    shutil.rmtree(folder, ignore_errors=True)


def tool(name: str) -> Path | None:
    """Ruta a la herramienta lista para usar, o None si no está."""
    key = name.lower()
    if key in _cache:
        return _cache[key]

    for folder in _folders():
        direct = folder / name
        if direct.is_file():
            _cache[key] = direct
            return direct

        packed = folder / f"{name}.zip"
        if packed.is_file():
            target_dir = _work_dir() / packed.stem.replace(".exe", "")
            target = target_dir / name
            if not target.is_file():
                try:
                    with zipfile.ZipFile(packed) as archive:
                        archive.extractall(target_dir)
                except (OSError, zipfile.BadZipFile):
                    return None
            if target.is_file():
                atexit.register(_cleanup)
                _cache[key] = target
                return target
    return None


def seven_zip() -> Path | None:
    return tool("7z.exe")


def pandoc() -> Path | None:
    return tool("pandoc.exe")
