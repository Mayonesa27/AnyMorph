"""Utilidades de nombres y extensiones de archivo."""

from __future__ import annotations

from pathlib import Path

# Extensiones que no son un único sufijo: el token completo es la extensión.
COMPOUND_EXTENSIONS = (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst")


def split_extension(name: str) -> tuple[str, str]:
    """Devuelve (nombre_sin_extension, extension_en_minusculas).

    Reconoce extensiones compuestas como ``.tar.gz`` y conserva el nombre
    original tal cual (solo la extensión se normaliza a minúsculas).
    """
    if not name:
        return "", ""
    lowered = name.lower()
    for ext in COMPOUND_EXTENSIONS:
        if lowered.endswith(ext):
            return name[: -len(ext)], ext
    suffix = Path(name).suffix
    if not suffix:
        return name, ""
    return name[: -len(suffix)], suffix.lower()


def extension_of(path: str | Path) -> str:
    """Extensión normalizada de una ruta (incluye el punto)."""
    return split_extension(Path(path).name)[1]


def target_name(source: str | Path, target_extension: str) -> str:
    """Nombre de archivo de destino para una fuente y una extensión destino."""
    stem, _ = split_extension(Path(source).name)
    return stem + target_extension


def unique_destination(directory: Path, name: str, reserved: set[str] | None = None) -> Path:
    """Devuelve una ruta libre dentro de *directory* añadiendo sufijos (1), (2)..."""
    reserved = reserved if reserved is not None else set()
    candidate = directory / name
    if not candidate.exists() and name.lower() not in reserved:
        return candidate
    stem, ext = split_extension(name)
    index = 1
    while True:
        attempt = f"{stem} ({index}){ext}"
        candidate = directory / attempt
        if not candidate.exists() and attempt.lower() not in reserved:
            return candidate
        index += 1
