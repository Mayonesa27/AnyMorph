"""Conversión de archivos comprimidos.

La biblioteca estándar hace ZIP, TAR, GZ, BZ2 y XZ. 7Z se lee con py7zr y ZST se lee con
7-Zip o el paquete ``zstandard`` si están instalados; si no, la pareja aparece
con su motivo y nunca falla a mitad.
"""

from __future__ import annotations

import bz2
import gzip
import io
import lzma
import shutil
import subprocess
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path
from typing import BinaryIO, Iterator

from ..paths import extension_of
from . import ConversionError, register_spec

_TAR_MODES = {
    ".tar": "w",
    ".tar.gz": "w:gz",
    ".tgz": "w:gz",
    ".tar.bz2": "w:bz2",
    ".tbz2": "w:bz2",
    ".tar.xz": "w:xz",
    ".txz": "w:xz",
}

_SINGLE_STREAM = (".gz", ".bz2", ".xz", ".zst")

_READABLE = (
    ".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz",
    ".tar.zst",
) + _SINGLE_STREAM

_7Z_TYPES = {".zip": "zip", ".7z": "7z", ".tar": "tar"}


def _safe_name(name: str) -> str:
    """Evita rutas absolutas o con '..' dentro del archivo de destino."""
    cleaned = name.replace("\\", "/").lstrip("/")
    parts = [part for part in cleaned.split("/") if part not in ("", ".", "..")]
    return "/".join(parts) or "archivo"


def _zstandard():
    try:
        import zstandard
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError(
            "Requiere el paquete zstandard (pip install zstandard) para leer ZST."
        ) from exc
    return zstandard


def _decompress_single(source: Path, extension: str) -> bytes:
    try:
        if extension == ".gz":
            return gzip.decompress(source.read_bytes())
        if extension == ".bz2":
            return bz2.decompress(source.read_bytes())
        if extension == ".xz":
            return lzma.decompress(source.read_bytes())
        if extension == ".zst":
            zstandard = _zstandard()
            return zstandard.ZstdDecompressor().decompress(
                source.read_bytes(), max_output_size=1_073_741_824
            )
    except ConversionError:
        raise
    except (OSError, EOFError, ValueError, lzma.LZMAError) as exc:
        raise ConversionError(f"No se pudo descomprimir {source.name}: {exc}") from exc
    except Exception as exc:  # zstandard lanza su propia excepción
        raise ConversionError(f"No se pudo descomprimir {source.name}: {exc}") from exc
    raise ConversionError(f"Compresión no soportada: {extension}")


def _iter_tar(source: Path) -> Iterator[tuple[str, BinaryIO, int]]:
    if extension_of(source) == ".tar.zst":
        payload = _decompress_single(source, ".zst")
        archive = tarfile.open(fileobj=io.BytesIO(payload))
    else:
        archive = tarfile.open(source, mode="r:*")
    with archive:
        for member in archive:
            if not member.isfile():
                continue
            stream = archive.extractfile(member)
            if stream is None:
                continue
            with stream:
                yield _safe_name(member.name), stream, member.size


def _iter_members(source: Path) -> Iterator[tuple[str, BinaryIO, int]]:
    """Recorre los archivos que contiene un comprimido, sin extraerlos a disco."""
    extension = extension_of(source)
    try:
        if extension == ".zip":
            with zipfile.ZipFile(source) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    with archive.open(info) as stream:
                        yield _safe_name(info.filename), stream, info.file_size
            return
        if extension in _TAR_MODES or extension == ".tar.zst":
            yield from _iter_tar(source)
            return
        if extension in _SINGLE_STREAM:
            payload = _decompress_single(source, extension)
            yield source.name[: -len(extension)], io.BytesIO(payload), len(payload)
            return
    except (zipfile.BadZipFile, tarfile.TarError) as exc:
        raise ConversionError(f"El archivo comprimido está dañado: {exc}") from exc
    raise ConversionError(f"Formato comprimido no soportado: {extension}")


def _iter_directory(directory: Path) -> Iterator[tuple[str, BinaryIO, int]]:
    for item in sorted(directory.rglob("*")):
        if not item.is_file():
            continue
        name = item.relative_to(directory).as_posix()
        with item.open("rb") as stream:
            yield name, stream, item.stat().st_size


def _write_zip(destination: Path, members: Iterator[tuple[str, BinaryIO, int]]) -> None:
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, stream, _size in members:
            info = zipfile.ZipInfo(name, date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            with archive.open(info, "w") as target:
                shutil.copyfileobj(stream, target, 256 * 1024)


def _write_tar(
    destination: Path, members: Iterator[tuple[str, BinaryIO, int]], mode: str
) -> None:
    with tarfile.open(destination, mode) as archive:
        for name, stream, size in members:
            info = tarfile.TarInfo(name)
            info.size = size
            info.mtime = int(time.time())
            info.mode = 0o644
            archive.addfile(info, stream)


def _write_tar_zst(destination: Path, members: Iterator[tuple[str, BinaryIO, int]]) -> None:
    zstandard = _zstandard()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, stream, size in members:
            info = tarfile.TarInfo(name)
            info.size = size
            info.mtime = int(time.time())
            info.mode = 0o644
            archive.addfile(info, stream)
    destination.write_bytes(zstandard.ZstdCompressor(level=10).compress(buffer.getvalue()))


def _write_single_stream(
    destination: Path, members: Iterator[tuple[str, BinaryIO, int]], extension: str
) -> None:
    iterator = iter(members)
    try:
        _name, stream, _size = next(iterator)
    except StopIteration as exc:
        raise ConversionError("El archivo comprimido está vacío.") from exc
    with stream:
        payload = stream.read()
    if next(iterator, None) is not None:
        raise ConversionError(
            "El destino .gz, .bz2, .xz o .zst solo admite un archivo. Usa .tar.gz para varios."
        )
    if extension == ".gz":
        destination.write_bytes(gzip.compress(payload, 6))
    elif extension == ".bz2":
        destination.write_bytes(bz2.compress(payload, 6))
    elif extension == ".xz":
        destination.write_bytes(lzma.compress(payload, preset=6))
    else:
        destination.write_bytes(_zstandard().ZstdCompressor(level=10).compress(payload))


def _convert(source: Path, destination: Path) -> list[Path]:
    target = extension_of(destination)
    try:
        if target == ".zip":
            _write_zip(destination, _iter_members(source))
        elif target in _TAR_MODES:
            _write_tar(destination, _iter_members(source), _TAR_MODES[target])
        elif target == ".tar.zst":
            _write_tar_zst(destination, _iter_members(source))
        elif target in _SINGLE_STREAM:
            _write_single_stream(destination, _iter_members(source), target)
        else:
            raise ConversionError(f"Formato comprimido de destino no soportado: {target}")
    except ConversionError:
        raise
    except (OSError, ValueError) as exc:
        raise ConversionError(f"No se pudo crear el archivo comprimido: {exc}") from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El archivo comprimido generado quedó vacío.")
    return [destination]


def _extract_with_7zip(source: Path, folder: Path) -> None:
    from .. import compat

    tool = compat.tool_path("sevenzip")
    if not tool:
        raise ConversionError("No se encontró 7-Zip en este equipo.")
    process = subprocess.run(
        [tool, "x", "-y", f"-o{folder}", str(source)],
        capture_output=True,
        text=True,
    )
    if process.returncode != 0:
        raise ConversionError(
            f"7-Zip no pudo abrir {source.name}: "
            f"{(process.stderr or process.stdout).strip().splitlines()[-1:] or ['error']}"
        )


def _convert_py7zr(source: Path, destination: Path) -> list[Path]:
    """Abre un 7Z con py7zr y escribe el destino con la biblioteca estandar."""
    try:
        import py7zr
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere py7zr (pip install py7zr).") from exc

    target = extension_of(destination)
    with tempfile.TemporaryDirectory(prefix=".anymorph-7zr-") as temporary:
        folder = Path(temporary)
        try:
            with py7zr.SevenZipFile(str(source), mode="r") as archive:
                archive.extractall(path=str(folder))
        except Exception as exc:
            raise ConversionError(f"No se pudo abrir el 7Z: {exc}") from exc
        members = _iter_directory(folder)
        if target == ".zip":
            _write_zip(destination, members)
        elif target in _TAR_MODES:
            _write_tar(destination, members, _TAR_MODES[target])
        elif target == ".tar.zst":
            _write_tar_zst(destination, members)
        elif target in _SINGLE_STREAM:
            _write_single_stream(destination, members, target)
        else:
            raise ConversionError(f"Formato comprimido de destino no soportado: {target}")

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El archivo comprimido generado quedo vacio.")
    return [destination]


def _convert_sevenzip(source: Path, destination: Path) -> list[Path]:
    """Lee el origen con 7-Zip y crea el destino con la biblioteca estándar."""
    target = extension_of(destination)
    with tempfile.TemporaryDirectory(prefix=".anymorph-7z-") as temporary:
        folder = Path(temporary)
        _extract_with_7zip(source, folder)
        members = _iter_directory(folder)
        if target == ".zip":
            _write_zip(destination, members)
        elif target in _TAR_MODES:
            _write_tar(destination, members, _TAR_MODES[target])
        elif target == ".tar.zst":
            _write_tar_zst(destination, members)
        elif target in _SINGLE_STREAM:
            _write_single_stream(destination, members, target)
        elif target == ".7z":
            from .. import compat

            tool = compat.tool_path("sevenzip")
            process = subprocess.run(
                [tool, "a", "-y", str(destination), "."],
                cwd=str(folder),
                capture_output=True,
                text=True,
            )
            if process.returncode != 0 or not destination.exists():
                raise ConversionError("7-Zip no pudo crear el archivo de destino.")
        else:
            raise ConversionError(f"Formato comprimido de destino no soportado: {target}")

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El archivo comprimido generado quedó vacío.")
    return [destination]




def _seven_zip():
    """Ruta a 7-Zip, que viaja dentro del ejecutable."""
    from .. import tools

    exe = tools.seven_zip()
    if exe is None:
        raise ConversionError(
            "Falta 7-Zip dentro del ejecutable. Reinstala AnyMorph."
        )
    return exe


def _extract_with_7zip(source: Path, folder: Path) -> None:
    process = subprocess.run(
        [str(_seven_zip()), "x", "-y", f"-o{folder}", str(source)],
        capture_output=True,
        text=True,
        timeout=1800,
    )
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip().splitlines()
        raise ConversionError(
            "7-Zip no pudo abrir el archivo: "
            + (detail[-1] if detail else "error desconocido")
        )


def _repack_with_7zip(source: Path, destination: Path) -> list[Path]:
    """Abre con 7-Zip y vuelve a comprimir en ZIP, TAR o 7Z."""
    target = extension_of(destination)
    with tempfile.TemporaryDirectory(prefix="anymorph_") as folder:
        work = Path(folder)
        _extract_with_7zip(source, work)
        if target == ".7z":
            process = subprocess.run(
                [str(_seven_zip()), "a", "-t7z", "-y", str(destination.resolve()), "*"],
                cwd=str(work),
                capture_output=True,
                text=True,
                timeout=1800,
            )
            if process.returncode != 0 or not destination.exists():
                detail = (process.stderr or process.stdout).strip().splitlines()
                raise ConversionError(
                    "7-Zip no pudo crear el 7Z: "
                    + (detail[-1] if detail else "error desconocido")
                )
            return [destination]
        if target == ".zip":
            _write_zip(destination, _iter_directory(work))
            return [destination]
        mode = _TAR_MODES.get(target)
        if mode:
            _write_tar(destination, _iter_directory(work), mode)
            return [destination]
    raise ConversionError(f"Destino no soportado para 7-Zip: {target}")



def register_all() -> None:
    """Registra las parejas de la matriz que este equipo puede hacer."""
    from .. import compat

    for fmt in compat.FORMATS:
        if fmt.category != "Comprimido":
            continue
        for spec in compat.routes_for(fmt.extension):
            if spec.engine == "stdlib":
                register_spec(fmt.extension, spec.target, _convert)
            elif spec.engine == "sevenzip":
                register_spec(fmt.extension, spec.target, _convert_sevenzip)
            elif spec.engine == "zstd":
                register_spec(fmt.extension, spec.target, _convert)
            elif spec.engine == "py7zr":
                register_spec(fmt.extension, spec.target, _convert_py7zr)


    for spec in compat.routes_for(".rar"):
        register_spec(".rar", spec.target, _repack_with_7zip)
    for source in (".zip", ".tar"):
        for spec in compat.routes_for(source):
            if spec.target == ".7z":
                register_spec(source, spec.target, _repack_with_7zip)