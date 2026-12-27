"""Conversión de imágenes mediante Pillow."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_missing, register_spec

# Extensiones de entrada que Pillow puede abrir de verdad.
_INPUT = (
    ".png", ".jpg", ".jpeg", ".jfif", ".webp", ".bmp", ".dib", ".tif", ".tiff", ".gif",
    ".ico", ".cur", ".avif", ".apng", ".jp2", ".j2k", ".jpx", ".psd", ".ppm", ".pgm",
    ".pbm", ".pnm", ".tga", ".dds", ".pcx", ".sgi", ".qoi", ".mpo",
)

# Salidas con sentido para un conversor: se filtran después por lo que Pillow
# sea capaz de escribir en esta instalación concreta.
_OUTPUT = (
    ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".bmp", ".tif", ".tiff", ".ico",
    ".jp2", ".pdf", ".ppm", ".tga",
)

_FORMATS = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".webp": "WEBP",
    ".avif": "AVIF",
    ".gif": "GIF",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".ico": "ICO",
    ".jp2": "JPEG2000",
    ".pdf": "PDF",
    ".ppm": "PPM",
    ".tga": "TGA",
}

_TARGET_LABEL = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".webp": "WebP",
    ".avif": "AVIF",
    ".gif": "GIF",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".ico": "ICO",
    ".jp2": "JPEG 2000",
    ".pdf": "PDF",
    ".ppm": "PPM",
    ".tga": "TGA",
}

_ANIMATED_FORMATS = {"GIF", "WEBP", "PNG", "TIFF"}


def _pillow():
    from PIL import Image  # importación diferida: no romper si falta Pillow

    Image.init()
    return Image


@lru_cache(maxsize=1)
def _pillow_capabilities() -> tuple[tuple[str, ...], tuple[str, ...]]:
    Image = _pillow()
    registry = Image.registered_extensions()
    readable = tuple(ext for ext in _INPUT if registry.get(ext) in Image.OPEN)
    writable = tuple(ext for ext in _OUTPUT if registry.get(ext) in Image.SAVE)
    return readable, writable


def readable_extensions() -> tuple[str, ...]:
    return _pillow_capabilities()[0]


def writable_extensions() -> tuple[str, ...]:
    return _pillow_capabilities()[1]


def _flatten(Image, image):
    """Quita transparencia componiendo sobre blanco."""
    has_alpha = image.mode in ("RGBA", "LA", "PA") or (
        image.mode == "P" and "transparency" in image.info
    )
    if has_alpha:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    if image.mode not in ("RGB", "L"):
        return image.convert("RGB")
    return image


def _save_still(Image, ImageOps, image, destination: Path, image_format: str) -> None:
    frame = ImageOps.exif_transpose(image) or image
    options: dict[str, object] = {}

    if image_format in ("JPEG", "PDF", "JPEG2000"):
        frame = _flatten(Image, frame)
    elif image_format == "PPM":
        frame = frame.convert("RGB")
    elif image_format == "ICO":
        frame = frame if frame.mode == "RGBA" else frame.convert("RGBA")
        if max(frame.size) > 256:
            resized = frame.copy()
            resized.thumbnail((256, 256))
            frame = resized
        options["sizes"] = [
            (size, size) for size in (256, 128, 64, 48, 32, 16) if size <= max(frame.size)
        ]
    elif image_format == "GIF":
        frame = frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=256)

    if image_format == "JPEG":
        options.update(quality=92, optimize=True)
    elif image_format == "WEBP":
        options.update(quality=92, method=4)
    elif image_format == "AVIF":
        options.update(quality=80)
    elif image_format == "TIFF":
        options.update(compression="tiff_lzw")
    elif image_format == "PNG":
        options.update(optimize=True)
    elif image_format == "PDF":
        options.update(resolution=96.0)

    dpi = image.info.get("dpi")
    if image_format in ("JPEG", "PNG", "TIFF") and isinstance(dpi, (tuple, list)) and dpi:
        try:
            options["dpi"] = (float(dpi[0]), float(dpi[1]))
        except (TypeError, ValueError, IndexError):
            pass

    frame.save(destination, image_format, **options)


def _save_animated(Image, ImageSequence, image, destination: Path, image_format: str) -> None:
    frames = []
    durations = []
    for index, frame in enumerate(ImageSequence.Iterator(image)):
        if index >= 200:
            break
        copy = frame.copy()
        if image_format == "GIF":
            copy = copy.convert("P", palette=Image.Palette.ADAPTIVE, colors=256)
        elif image_format in ("WEBP", "PNG", "TIFF"):
            copy = copy.convert("RGBA")
        frames.append(copy)
        durations.append(frame.info.get("duration", image.info.get("duration", 100)))

    if not frames:
        raise ConversionError("La imagen animada no contiene fotogramas legibles.")

    options: dict[str, object] = {
        "save_all": True,
        "append_images": frames[1:],
        "duration": durations,
        "loop": image.info.get("loop", 0),
    }
    if image_format == "WEBP":
        options.update(quality=90, method=4)
    frames[0].save(destination, image_format, **options)


def _convert(source: Path, destination: Path) -> list[Path]:
    Image = _pillow()
    from PIL import ImageOps, ImageSequence

    target = extension_of(destination)
    image_format = _FORMATS.get(target)
    if not image_format:
        raise ConversionError(f"Formato de imagen de destino no soportado: {target}")

    try:
        image = Image.open(source)
    except Image.UnidentifiedImageError as exc:
        raise ConversionError("El archivo no es una imagen compatible o está dañado.") from exc
    except OSError as exc:
        raise ConversionError(f"No se pudo abrir la imagen: {exc}") from exc

    with image:
        is_animated = bool(getattr(image, "is_animated", False)) and getattr(image, "n_frames", 1) > 1
        try:
            if is_animated and image_format in _ANIMATED_FORMATS:
                _save_animated(Image, ImageSequence, image, destination, image_format)
            else:
                _save_still(Image, ImageOps, image, destination, image_format)
        except ConversionError:
            raise
        except (OSError, ValueError, KeyError) as exc:
            raise ConversionError(
                f"No se pudo guardar como {_TARGET_LABEL.get(target, target)}: {exc}"
            ) from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("La imagen convertida quedó vacía.")
    return [destination]


def register_all() -> None:
    """Registra solo las parejas de la matriz que Pillow puede hacer aquí."""
    from .. import compat

    readable = set(readable_extensions())
    writable = set(writable_extensions())
    for fmt in compat.FORMATS:
        if fmt.category not in ("Imagen", "Vectorial"):
            continue
        for spec in compat.routes_for(fmt.extension):
            if spec.engine == "pillow":
                if fmt.extension not in readable:
                    register_missing(
                        fmt.extension,
                        spec.target,
                        f"Pillow de este equipo no puede abrir los archivos {fmt.name}.",
                    )
                elif spec.target not in writable:
                    register_missing(
                        fmt.extension,
                        spec.target,
                        f"Pillow de este equipo no puede escribir {_TARGET_LABEL.get(spec.target, spec.target)}.",
                    )
                else:
                    register_spec(fmt.extension, spec.target, _convert)
            elif spec.engine == "imagemagick":
                register_spec(fmt.extension, spec.target, _convert_vector)
            elif spec.engine == "svglib":
                register_spec(fmt.extension, spec.target, _convert_svg)


def _convert_svg(source: Path, destination: Path) -> list[Path]:
    """SVG a PDF con svglib; el dibujo se conserva como vector."""
    try:
        from reportlab.graphics import renderPDF
        from svglib.svglib import svg2rlg
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere svglib (pip install svglib).") from exc

    try:
        drawing = svg2rlg(str(source))
    except Exception as exc:
        raise ConversionError(f"No se pudo leer el SVG: {exc}") from exc
    if drawing is None:
        raise ConversionError("El SVG esta vacio o no tiene dibujo que exportar.")
    try:
        renderPDF.drawToFile(drawing, str(destination))
    except Exception as exc:
        raise ConversionError(f"No se pudo crear el PDF: {exc}") from exc
    return [destination]


def _convert_vector(source: Path, destination: Path) -> list[Path]:
    """Convierte imágenes vectoriales con ImageMagick."""
    from .. import compat

    tool = compat.tool_path("imagemagick")
    if not tool:
        raise ConversionError("No se encontró ImageMagick en este equipo.")
    import subprocess

    target = extension_of(destination)
    format_name = _FORMATS.get(target, target.lstrip(".").upper())
    process = subprocess.run(
        [tool, str(source), "-background", "white", "-alpha", "remove", f"{format_name}:{destination}"],
        capture_output=True,
        text=True,
    )
    if process.returncode != 0 or not destination.exists():
        detail = (process.stderr or process.stdout).strip().splitlines()
        raise ConversionError(
            f"ImageMagick no pudo convertir el archivo: {detail[-1] if detail else 'error desconocido'}"
        )
    return [destination]
