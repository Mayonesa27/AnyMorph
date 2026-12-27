"""Detección del tipo real de un archivo por su contenido.

Renombrar un PNG a JPG no lo convierte. Antes de planificar una conversión se
mira la cabecera del archivo. Si el contenido no corresponde a la extensión, la
fila lo explica y la conversión no se intenta.
"""

from __future__ import annotations

import zipfile
from functools import lru_cache
from pathlib import Path

from . import compat

_SAME = {
    ".jpeg": ".jpg", ".jfif": ".jpg", ".tif": ".tiff", ".dib": ".bmp",
    ".htm": ".html", ".tgz": ".tar.gz", ".tbz2": ".tar.bz2", ".txz": ".tar.xz",
    ".yml": ".yaml", ".j2k": ".jp2", ".jpx": ".jp2", ".apng": ".png",
    ".mjs": ".js", ".markdown": ".md", ".sqlite3": ".sqlite", ".sqlite": ".db",
    ".xlsm": ".xlsx", ".ppsx": ".pptx",
}

_STRONG = {"Imagen", "Documento", "Hoja de cálculo", "Comprimido", "Presentación"}

_ZIP_DOCUMENTS = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".epub"}


def _zip_kind(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if "word/document.xml" in names:
                return ".docx"
            if "xl/workbook.xml" in names:
                return ".xlsx"
            if "xl/workbook.bin" in names:
                return ".xlsb"
            if "ppt/presentation.xml" in names:
                return ".pptx"
            if "mimetype" in names:
                try:
                    mime = archive.read("mimetype").decode("ascii", errors="ignore")
                except KeyError:
                    mime = ""
                if mime == "application/epub+zip":
                    return ".epub"
                if mime == "application/vnd.oasis.opendocument.text":
                    return ".odt"
                if mime == "application/vnd.oasis.opendocument.spreadsheet":
                    return ".ods"
                if mime == "application/vnd.oasis.opendocument.presentation":
                    return ".odp"
    except (OSError, zipfile.BadZipFile):
        return ""
    return ".zip"


def _ole_kind(path: Path) -> str:
    """Word, Excel o PowerPoint de 97-2003: los tres empiezan igual (OLE2)."""
    try:
        import olefile
    except ImportError:  # pragma: no cover - olefile va en requirements
        return ".doc"
    try:
        with olefile.OleFileIO(str(path)) as container:
            names = {entry[0] for entry in container.listdir()}
    except Exception:
        return ""
    if "WordDocument" in names:
        return ".doc"
    if "Workbook" in names or "Book" in names:
        return ".xls"
    if "PowerPoint Document" in names:
        return ".ppt"
    return ""


def _detect(path: Path) -> str:
    try:
        with path.open("rb") as handle:
            head = handle.read(4096)
            handle.seek(0)
            if head[257:262] == b"ustar":
                return ".tar"
            handle.seek(32769)
            if handle.read(5) == b"CD001":
                return ".iso"
    except OSError:
        return ""

    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    if head[:2] == b"BM":
        return ".bmp"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tiff"
    if head[:4] == b"\x00\x00\x01\x00":
        return ".ico"
    if head[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"
    if head[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1", b"ftyphevc"):
        return ".heic"
    if head[:12] == b"\x00\x00\x00\x0cjP  \r\n\x87\n":
        return ".jp2"
    if head[:4] == b"8BPS":
        return ".psd"
    if head[:5] == b"%PDF-":
        return ".pdf"
    if head[:4] == b"PK\x03\x04":
        return _zip_kind(path)
    if head[:2] == b"\x1f\x8b":
        return ".gz"
    if head[:3] == b"BZh":
        return ".bz2"
    if head[:6] == b"\xfd7zXZ\x00":
        return ".xz"
    if head[:4] == b"\x28\xb5\x2f\xfd":
        return ".zst"
    if head[:4] == b"Rar!":
        return ".rar"
    if head[:6] == b"7z\xbc\xaf\x27\x1c":
        return ".7z"
    if head[:5] == b"{\\rtf":
        return ".rtf"
    if head[:4] == b"\xd0\xcf\x11\xe0":
        return _ole_kind(path)
    if head[:4] in (b"II*\x00",):
        return ".tiff"
    if head[:3] == b"ID3":
        return ".mp3"
    if head[:4] == b"fLaC":
        return ".flac"
    if head[:4] == b"OggS":
        return ".ogg"
    if head[:4] == b"\x1aE\xdf\xa3":
        return ".mkv"
    if head[4:8] == b"ftyp":
        return ".mp4"
    return ""


@lru_cache(maxsize=256)
def _cached(path: str, size: int, modified: int) -> str:
    return _detect(Path(path))


def detect(path: str | Path) -> str:
    """Extensión que corresponde al contenido real; cadena vacía si no se sabe."""
    target = Path(path)
    try:
        stat = target.stat()
    except OSError:
        return ""
    return _cached(str(target), stat.st_size, int(stat.st_mtime))


def mismatch_reason(path: str | Path, extension: str) -> str:
    """Motivo si el contenido no corresponde a la extensión; si no, cadena vacía."""
    spec = compat.format_spec(extension)
    if spec is None or spec.category not in _STRONG:
        return ""
    detected = detect(path)
    if not detected:
        return ""
    if _SAME.get(extension, extension) == _SAME.get(detected, detected):
        return ""
    if extension == ".zip" and detected in _ZIP_DOCUMENTS:
        return ""
    if detected in (".gz", ".bz2", ".xz", ".zst") and extension in (
        ".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst", ".tgz", ".tbz2", ".txz"
    ):
        return ""
    detected_spec = compat.format_spec(detected)
    detected_family = "Comprimido" if detected == ".zip" else (
        detected_spec.category if detected_spec else ""
    )
    if detected_family not in _STRONG:
        return ""
    label = detected_spec.name if detected_spec else detected
    return (
        f"El contenido es {label} ({detected}), no {extension}. "
        "Cambiar la extensión no convierte el archivo."
    )
