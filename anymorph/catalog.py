"""Catálogo de tipos de archivo y destinos disponibles.

Las familias y las extensiones vienen de :mod:`anymorph.compat`, que es la
única fuente de verdad. Así el selector, el informe y las pruebas hablan
siempre de los mismos formatos.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Sequence

from . import compat, converters
from .paths import extension_of

TODOS = "Todos"
CATEGORIES: tuple[str, ...] = (TODOS,) + compat.CATEGORY_ORDER

# Prioridad para etiquetar un archivo con una sola familia.
_FAMILY_PRIORITY = (
    "Imagen", "Vectorial", "Documento", "Hoja de cálculo", "Presentación",
    "Comprimido", "Datos", "Base de datos", "Código", "Texto", "Audio", "Video",
)

_FAMILY_BY_EXTENSION: dict[str, str] = {}
for _family in _FAMILY_PRIORITY:
    for _spec in compat.FORMATS:
        if _spec.category == _family:
            _FAMILY_BY_EXTENSION.setdefault(_spec.extension, _family)
del _family, _spec

# Orden preferente en el selector de formato de salida.
_PREFERRED_TARGETS = (
    ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".bmp", ".tif", ".tiff", ".ico", ".jp2",
    ".pdf", ".docx", ".doc", ".odt", ".rtf", ".md", ".html", ".txt", ".epub", ".xlsx", ".ods",
    ".csv", ".tsv", ".json", ".xml", ".yaml", ".toml", ".sqlite", ".sql", ".zip", ".7z", ".tar.gz",
    ".tar", ".tgz", ".tar.bz2", ".tar.xz", ".gz", ".bz2", ".xz", ".zst", ".svg", ".ppm", ".tga",
    ".mp3", ".wav", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".aiff",
    ".ac3", ".mka", ".amr", ".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv",
    ".wmv", ".mpg", ".mpeg", ".m4v", ".3gp",
)


def extensions_for(category: str) -> tuple[str, ...]:
    """Extensiones de una categoría (sin repetir y en orden estable)."""
    if category == TODOS:
        return tuple(spec.extension for spec in compat.FORMATS)
    return tuple(spec.extension for spec in compat.FORMATS if spec.category == category)


def all_extensions() -> tuple[str, ...]:
    """Todas las extensiones conocidas."""
    return extensions_for(TODOS)


def family_of(path: str | Path) -> str | None:
    """Familia principal de un archivo según su extensión."""
    return _FAMILY_BY_EXTENSION.get(extension_of(path))


def is_known(path: str | Path) -> bool:
    """True si la extensión del archivo está en el catálogo."""
    return extension_of(path) in _FAMILY_BY_EXTENSION


def file_dialog_filter(category: str) -> str:
    """Filtro para el diálogo de selección de archivos."""
    exts = extensions_for(category)
    if not exts:
        return "Todos los archivos (*)"
    patterns = " ".join(f"*{ext}" for ext in exts)
    label = "Archivos compatibles" if category == TODOS else f"{category}s"
    return f"{label} ({patterns});;Todos los archivos (*)"


def sort_targets(targets: Sequence[str]) -> list[str]:
    """Ordena extensiones destino con un criterio legible."""

    def key(ext: str) -> tuple[int, str]:
        try:
            return (_PREFERRED_TARGETS.index(ext), "")
        except ValueError:
            return (len(_PREFERRED_TARGETS), ext)

    return sorted(set(targets), key=key)


def available_targets(files: Sequence[str | Path]) -> list[str]:
    """Destinos disponibles para el conjunto de archivos indicado."""
    targets: set[str] = set()
    for path in files:
        ext = extension_of(path)
        if ext in _FAMILY_BY_EXTENSION:
            targets.update(converters.targets_for(ext))
    return sort_targets(targets)


def support_report() -> str:
    """Resumen legible: cada formato con sus destinos reales y su nivel."""
    lines: list[str] = []
    for family in CATEGORIES[1:]:
        entries: list[str] = []
        for spec in compat.FORMATS:
            if spec.category != family:
                continue
            routes = converters.targets_for(spec.extension)
            if routes:
                entries.append(
                    f"    {spec.extension:10} → {', '.join(sort_targets(routes))}"
                )
            else:
                reason = converters.reason_for_source(spec.extension)
                entries.append(f"    {spec.extension:10}   (sin conversión: {reason})")
        if entries:
            lines.append(family.upper())
            lines.extend(entries)
            lines.append("")
    return "\n".join(lines).strip()


@lru_cache(maxsize=32)
def format_details(source: str, target: str) -> tuple[str, str, str]:
    """(nivel, tipo y aviso) de una pareja, para la interfaz."""
    route = converters.resolve(source, target)
    if isinstance(route, converters.Route):
        return route.level, route.kind, route.note
    if isinstance(route, converters.Unavailable):
        return "", "", route.reason
    return "", "", ""
