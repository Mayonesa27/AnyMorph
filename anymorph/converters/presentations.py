"""Lectura de presentaciones sin programas externos.

PPTX y PPSX se abren con ``python-pptx``; ODP con la biblioteca estándar, porque
es un ZIP con XML dentro. De cada diapositiva se guarda el texto, las imágenes y
la posición de cada cosa. El PDF y el HTML se dibujan con esa posición, así que
el resultado se parece a la presentación original. Las fuentes, los efectos y
las animaciones no se copian.
"""

from __future__ import annotations

import base64
import html
import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_spec

_DRAW = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
_STYLE = "urn:oasis:names:tc:opendocument:xmlns:style:1.0"
_FO = "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
_SVG = "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
_XLINK = "http://www.w3.org/1999/xlink"

_EMU_PT = 12700.0
_CM_PT = 28.3464566929

_LAYOUT_NOTE = (
    "Se copian textos, imágenes y posición; las fuentes y los efectos pueden cambiar."
)
_PDF_MARGIN = 24.0


@dataclass
class Piece:
    """Un trozo de diapositiva: texto o imagen, con su caja en puntos."""

    kind: str
    x: float
    y: float
    w: float
    h: float
    text: str = ""
    image: bytes | None = None
    image_name: str = ""
    size: float = 18.0
    bold: bool = False


@dataclass
class Slide:
    """Una diapositiva ya leída."""

    width: float = 720.0
    height: float = 540.0
    pieces: list[Piece] = field(default_factory=list)


def _length_pt(value) -> float | None:
    """Convierte una medida de python-pptx (EMU) a puntos."""
    if value is None:
        return None
    try:
        return float(int(value)) / _EMU_PT
    except (TypeError, ValueError):
        return None


def _pptx_font(shape) -> tuple[float, bool]:
    """Tamaño y negrita del primer texto con formato de la forma."""
    try:
        for paragraph in shape.text_frame.paragraphs:
            for run in paragraph.runs:
                if run.font.size is not None:
                    return float(run.font.size.pt), bool(run.font.bold)
            if paragraph.font.size is not None:
                return float(paragraph.font.size.pt), bool(paragraph.font.bold)
    except Exception:  # noqa: BLE001 - una forma rara no debe romper la lectura
        pass
    return 18.0, False


def _pptx_slides(source: Path) -> list[Slide]:
    try:
        from pptx import Presentation
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere python-pptx (pip install python-pptx).") from exc

    try:
        deck = Presentation(str(source))
    except Exception as exc:  # noqa: BLE001 - zip dañado, cifrado, etc.
        raise ConversionError(f"No se pudo abrir la presentación: {exc}") from exc

    width = _length_pt(deck.slide_width) or 720.0
    height = _length_pt(deck.slide_height) or 540.0
    if width < 50 or height < 50:
        width, height = 720.0, 540.0

    slides: list[Slide] = []
    for slide in deck.slides:
        current = Slide(width=width, height=height)
        flow_y = _PDF_MARGIN
        for shape in slide.shapes:
            left = _length_pt(getattr(shape, "left", None))
            top = _length_pt(getattr(shape, "top", None))
            box_w = _length_pt(getattr(shape, "width", None))
            box_h = _length_pt(getattr(shape, "height", None))

            picture = None
            try:
                if getattr(shape, "shape_type", None) == 13:  # PICTURE
                    picture = shape.image.blob
            except Exception:  # noqa: BLE001 - imagen incrustada no legible
                picture = None

            if picture:
                if box_w is None or box_h is None:
                    box_w, box_h = 240.0, 180.0
                if left is None or top is None:
                    left, top = _PDF_MARGIN, flow_y
                    flow_y += box_h + 12
                current.pieces.append(
                    Piece("image", left, top, box_w, box_h, image=picture,
                          image_name=getattr(shape, "name", "imagen"))
                )
                continue

            if not getattr(shape, "has_text_frame", False):
                continue
            text = shape.text_frame.text.strip()
            if not text:
                continue
            size, bold = _pptx_font(shape)
            if left is None or top is None or box_w is None:
                box_w = width - 2 * _PDF_MARGIN
                left = _PDF_MARGIN
                top = flow_y
            if box_h is None:
                lines = text.count("\n") + 1 + len(text) // 70
                box_h = max(size * 1.4, lines * size * 1.3)
                flow_y = top + box_h + 12
            current.pieces.append(
                Piece("text", left, top, box_w, box_h, text=text, size=size, bold=bold)
            )
        slides.append(current)

    if not slides:
        raise ConversionError("La presentación no tiene diapositivas.")
    return slides


def _cm_to_pt(raw: str) -> float | None:
    text = raw.strip().lower()
    for suffix, factor in (
        ("cm", _CM_PT), ("mm", _CM_PT / 10), ("in", 72.0), ("pt", 1.0), ("px", 0.75),
    ):
        if text.endswith(suffix):
            try:
                return float(text[: -len(suffix)]) * factor
            except ValueError:
                return None
    return None


def _odp_geometry(frame) -> tuple[float, float, float, float] | None:
    values = []
    for name in ("x", "y", "width", "height"):
        raw = frame.get(f"{{{_SVG}}}{name}")
        if not raw:
            return None
        value = _cm_to_pt(raw)
        if value is None:
            return None
        values.append(value)
    return values[0], values[1], values[2], values[3]


def _odp_slides(source: Path) -> list[Slide]:
    try:
        with zipfile.ZipFile(source) as archive:
            content = archive.read("content.xml")
            names = set(archive.namelist())
            media = {name: archive.read(name) for name in names if name.startswith("Pictures/")}
    except (KeyError, zipfile.BadZipFile, OSError) as exc:
        raise ConversionError(f"No se pudo leer el ODP: {exc}") from exc
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise ConversionError(f"El ODP contiene XML no válido: {exc}") from exc

    width, height = 720.0, 540.0
    for layout in root.iter(f"{{{_STYLE}}}page-layout-properties"):
        w = _cm_to_pt(layout.get(f"{{{_FO}}}page-width", "0"))
        h = _cm_to_pt(layout.get(f"{{{_FO}}}page-height", "0"))
        if w and h:
            width, height = w, h
            break

    slides: list[Slide] = []
    for page in root.iter(f"{{{_DRAW}}}page"):
        current = Slide(width=width, height=height)
        flow_y = _PDF_MARGIN
        boxes: list[float] = []

        for frame in page.iter(f"{{{_DRAW}}}frame"):
            geometry = _odp_geometry(frame)
            texts = [
                "".join(paragraph.itertext()).strip()
                for paragraph in frame.iter(f"{{{_TEXT}}}p")
            ]
            text = "\n".join(part for part in texts if part)
            image_name = ""
            for image in frame.iter(f"{{{_DRAW}}}image"):
                href = image.get(f"{{{_XLINK}}}href", "")
                if href:
                    image_name = href
            if geometry is None:
                if text:
                    current.pieces.append(
                        Piece("text", _PDF_MARGIN, flow_y, width - 2 * _PDF_MARGIN,
                              len(texts) * 20.0, text=text, size=18.0)
                    )
                    flow_y += len(texts) * 20.0 + 12
                continue
            x, y, box_w, box_h = geometry
            boxes.append(y + box_h)
            if image_name:
                payload = media.get(image_name)
                if payload:
                    current.pieces.append(
                        Piece("image", x, y, max(box_w, 1), max(box_h, 1),
                              image=payload, image_name=image_name)
                    )
                    continue
            if text:
                current.pieces.append(
                    Piece("text", x, y, max(box_w, 1), max(box_h, 1), text=text, size=18.0)
                )

        loose = [
            "".join(paragraph.itertext()).strip()
            for paragraph in page.iter(f"{{{_TEXT}}}p")
            if not _inside_frame(page, paragraph)
        ]
        loose = [part for part in loose if part]
        if loose:
            start = max(boxes) + 12 if boxes else _PDF_MARGIN
            current.pieces.append(
                Piece("text", _PDF_MARGIN, start, width - 2 * _PDF_MARGIN,
                      len(loose) * 22.0, text="\n".join(loose), size=20.0, bold=True)
            )
        slides.append(current)

    if not slides:
        raise ConversionError("La presentación no tiene diapositivas.")
    return slides


def _inside_frame(page, paragraph) -> bool:
    """True si el párrafo cuelga de un marco con posición propia."""
    for frame in page.iter(f"{{{_DRAW}}}frame"):
        for candidate in frame.iter(f"{{{_TEXT}}}p"):
            if candidate is paragraph:
                return True
    return False


def _slides(path: Path) -> list[Slide]:
    extension = extension_of(path)
    if extension in (".pptx", ".ppsx"):
        return _pptx_slides(path)
    if extension == ".odp":
        return _odp_slides(path)
    raise ConversionError(f"No hay lector de presentaciones para {extension}.")


def extract_presentation_text(source: Path) -> str:
    """Texto de cada diapositiva, con una cabecera por diapositiva."""
    blocks: list[str] = []
    for index, slide in enumerate(_slides(source), 1):
        lines = [piece.text for piece in slide.pieces if piece.kind == "text" and piece.text]
        if any(piece.kind == "image" for piece in slide.pieces):
            lines.append("(con imágenes)")
        blocks.append(f"Diapositiva {index}" + ("\n" + "\n".join(lines) if lines else ""))
    return "\n\n".join(blocks).strip() + "\n"


def _wrap(text: str, width: float, font: str, size: float) -> list[str]:
    from reportlab.pdfbase.pdfmetrics import stringWidth

    lines: list[str] = []
    for raw in text.split("\n"):
        words = raw.split()
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if current and stringWidth(candidate, font, size) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    return lines or [""]


def _to_pdf(slides: list[Slide], destination: Path) -> list[Path]:
    try:
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere reportlab (pip install reportlab).") from exc

    first = slides[0]
    pdf = canvas.Canvas(str(destination), pagesize=(first.width, first.height))
    pdf.setTitle(destination.stem)
    for slide in slides:
        pdf.setPageSize((slide.width, slide.height))
        pdf.setFillColorRGB(1, 1, 1)
        pdf.rect(0, 0, slide.width, slide.height, fill=1, stroke=0)
        for piece in slide.pieces:
            bottom = slide.height - piece.y - piece.h
            if piece.kind == "image" and piece.image:
                try:
                    pdf.drawImage(
                        ImageReader(io.BytesIO(piece.image)),
                        piece.x, bottom, piece.w, piece.h,
                        preserveAspectRatio=True, anchor="c", mask="auto",
                    )
                except Exception:  # noqa: BLE001 - formato no dibujable, se omite
                    pass
                continue
            if not piece.text:
                continue
            font = "Helvetica-Bold" if piece.bold else "Helvetica"
            size = min(max(piece.size, 6.0), 72.0)
            pdf.setFont(font, size)
            pdf.setFillColorRGB(0.08, 0.08, 0.08)
            lines = _wrap(piece.text, max(piece.w, 20.0), font, size)
            leading = size * 1.25
            top = slide.height - piece.y - size
            for number, line in enumerate(lines):
                pdf.drawString(piece.x, top - number * leading, line)
        pdf.showPage()
    pdf.save()
    return [destination]


def _to_html(slides: list[Slide], destination: Path, title: str) -> list[Path]:
    parts = [
        "<!DOCTYPE html>",
        "<html lang=\"es\"><head><meta charset=\"utf-8\">",
        f"<title>{html.escape(title)}</title>",
        "<style>body{font-family:Segoe UI,Arial,sans-serif;background:#f0f0f0;"
        "margin:16px}section{position:relative;margin:0 auto 24px;background:#fff;"
        "box-shadow:0 1px 4px #0003;overflow:hidden}"
        ".t{position:absolute;white-space:pre-wrap}.i{position:absolute;max-width:100%}</style>",
        "</head><body>",
    ]
    for number, slide in enumerate(slides, 1):
        parts.append(
            f"<section style=\"width:{slide.width:.0f}px;height:{slide.height:.0f}px\" "
            f"aria-label=\"Diapositiva {number}\">"
        )
        for piece in slide.pieces:
            style = (
                f"left:{piece.x:.1f}px;top:{piece.y:.1f}px;"
                f"width:{piece.w:.1f}px;height:{piece.h:.1f}px"
            )
            if piece.kind == "image" and piece.image:
                try:
                    from PIL import Image

                    with Image.open(io.BytesIO(piece.image)) as probe:
                        kind = (probe.format or "PNG").lower()
                except Exception:  # noqa: BLE001
                    kind = "png"
                encoded = base64.b64encode(piece.image).decode("ascii")
                parts.append(
                    f"<img class=\"i\" style=\"{style};object-fit:contain\" alt=\"\" "
                    f"src=\"data:image/{kind};base64,{encoded}\">"
                )
                continue
            if piece.text:
                weight = "bold" if piece.bold else "normal"
                parts.append(
                    f"<div class=\"t\" style=\"{style};font-size:{piece.size:.0f}px;"
                    f"font-weight:{weight}\">{html.escape(piece.text)}</div>"
                )
        parts.append("</section>")
    parts.append("</body></html>")
    destination.write_text("\n".join(parts), encoding="utf-8")
    return [destination]


def convert_presentation(source: Path, destination: Path) -> list[Path]:
    """Presentación a PDF, HTML, texto, Markdown o DOCX."""
    from . import textdocs

    target = extension_of(destination)
    if target == ".pdf":
        return _to_pdf(_slides(source), destination)
    if target in (".html", ".htm"):
        return _to_html(_slides(source), destination, source.stem)
    text = extract_presentation_text(source)
    if target == ".docx":
        return textdocs.text_string_to_docx(text, destination)
    if target in (".md", ".markdown"):
        return textdocs.text_string_to_markdown(text, destination)
    if target == ".txt":
        return textdocs.text_string_to_plain(text, destination)
    raise ConversionError(f"Formato de presentación de destino no soportado: {target}")


def register_all() -> None:
    """Registra las parejas de presentación que este equipo puede hacer."""
    from .. import compat

    for source in (".pptx", ".ppsx", ".odp"):
        for spec in compat.routes_for(source):
            register_spec(source, spec.target, convert_presentation)
