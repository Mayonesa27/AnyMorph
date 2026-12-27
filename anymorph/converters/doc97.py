"""Lector de documentos Word 97-2003 (.doc) sin programas externos.

El archivo .doc es un contenedor OLE con dos partes: el texto y una tabla con
las piezas. Aquí se leen las dos con ``olefile``. El texto sale en su orden real,
las celdas de las tablas se agrupan por filas y las fotos JPEG o PNG que van
dentro del archivo se recuperan y se añaden al resultado.

Lo que no se puede recuperar sin Word: el tamaño exacto de la letra, los
colores, los estilos, la posición de las imágenes y los cuadros de texto.
"""

from __future__ import annotations

import base64
import html
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..paths import extension_of
from . import ConversionError

_WORD_STREAM = "WordDocument"
_TABLE_STREAMS = ("1Table", "0Table")
_MAX_IMAGES = 40
_MAX_IMAGE_BYTES = 12 * 1024 * 1024


@dataclass
class Doc:
    """Contenido leído de un .doc."""

    blocks: list[tuple[str, object]] = field(default_factory=list)
    images: list[tuple[bytes, str]] = field(default_factory=list)


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "little")


def _u32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "little")


def _table_stream(word: bytes, ole) -> bytes:
    """Nombre y contenido de la tabla de piezas (1Table o 0Table)."""
    flags = _u16(word, 0x0A)
    name = _TABLE_STREAMS[0] if flags & 0x0200 else _TABLE_STREAMS[1]
    try:
        return ole.openstream(name).read()
    except OSError:
        for candidate in _TABLE_STREAMS:
            try:
                return ole.openstream(candidate).read()
            except OSError:
                continue
    return b""


def _clx_offset(word: bytes) -> tuple[int, int]:
    """Posición y tamaño de la tabla de piezas dentro de la tabla."""
    try:
        csw = _u16(word, 0x20)
        position = 0x22 + csw * 2
        cslw = _u16(word, position)
        position += 2 + cslw * 4
        position += 2  # cbRgFcLcb
        fc_clx = _u32(word, position + 33 * 8)
        lcb_clx = _u32(word, position + 33 * 8 + 4)
        if 0 < fc_clx < len(word) and 0 < lcb_clx < 5_000_000:
            return fc_clx, lcb_clx
    except (IndexError, ValueError):
        pass
    return 0x01A2, _u32(word, 0x01A6)


def _plausible(text: str) -> bool:
    """True si el texto parece prosa y no basura de un lector desviado."""
    sample = text[:4000]
    if len(sample.strip()) < 4:
        return False
    good = sum(1 for char in sample if char.isprintable() or char.isspace())
    letters = sum(
        1 for char in sample
        if char.isalnum() or char.isspace() or char in ".,;:!?()[]'-"
    )
    return good / len(sample) > 0.9 and letters / len(sample) > 0.6


def _find_clx(table: bytes, limit: int) -> tuple[int, int]:
    """Busca una tabla de piezas válida dentro de la tabla del documento."""
    for index in range(0, max(0, len(table) - 6)):
        if table[index] != 2:
            continue
        size = _u32(table, index + 1)
        if size < 16 or size > 4_000_000 or (size - 4) % 12:
            continue
        if index + 5 + size > len(table):
            continue
        block = table[index + 5 : index + 5 + size]
        pieces = (size - 4) // 12
        codes = [_u32(block, 4 * k) for k in range(pieces + 1)]
        if codes[0] != 0 or codes[-1] != limit:
            continue
        if any(codes[k] > codes[k + 1] for k in range(pieces)):
            continue
        return index, size
    return 0, 0


def _ccp_text(word: bytes) -> int:
    try:
        return _u32(word, 0x004C)
    except ValueError:
        return 0


def _piece_text(
    word: bytes, table: bytes, fc_clx: int, lcb_clx: int, limit: int,
    codepage: str = "cp1252",
) -> str:
    clx = table[fc_clx : fc_clx + lcb_clx]
    index = 0
    while index < len(clx):
        kind = clx[index]
        if kind == 1:
            size = _u16(clx, index + 1)
            index += 3 + size
            continue
        if kind != 2:
            break
        size = _u32(clx, index + 1)
        block = clx[index + 5 : index + 5 + size]
        if len(block) < 16:
            break
        pieces = (size - 4) // 12
        codes = [_u32(block, 4 * k) for k in range(pieces + 1)]
        start = 4 * (pieces + 1)
        chunks: list[str] = []
        for number in range(pieces):
            fc = _u32(block, start + 8 * number + 2)
            compressed = bool(fc & 0x40000000)
            fc &= 0x3FFFFFFF
            if compressed:
                fc //= 2
            count = codes[number + 1] - codes[number]
            if limit:
                count = min(count, max(0, limit - codes[number]))
            if count <= 0 or fc >= len(word):
                continue
            if compressed:
                chunks.append(word[fc : fc + count].decode(codepage, "replace"))
            else:
                chunks.append(word[fc : fc + count * 2].decode("utf-16le", "replace"))
        return "".join(chunks)
    return ""


def _legacy_text(word: bytes, codepage: str = "cp1252") -> str:
    """Texto de Word 6 y 95: va seguido entre fcMin y fcMac, sin tabla."""
    fc_min = _u32(word, 0x18)
    fc_max = _u32(word, 0x1C)
    if not (0 < fc_min < fc_max <= len(word)):
        return ""
    payload = word[fc_min:fc_max]
    if _u16(word, 0x0A) & 0x1000:  # fExtChar: texto Unicode
        return payload.decode("utf-16le", "replace")
    return payload.decode(codepage, "replace")


def _codec(codepage: int | None) -> str:
    """Nombre del códec para el número de página de códigos de Windows."""
    if not codepage or codepage in (0, 1200, 1201, 65001):
        return "cp1252"
    name = f"cp{codepage}"
    try:
        "".encode(name)
    except LookupError:
        return "cp1252"
    return name


def _clean(raw: str) -> str:
    """Quita marcas de control y el código de los campos (índices, etc.)."""
    out: list[str] = []
    inside_field = False
    for char in raw:
        if char == "\x13":
            inside_field = True
            continue
        if char == "\x14":
            inside_field = False
            continue
        if char == "\x15":
            continue
        if inside_field or char in "\x00\x01\x02\x05\x08\x1f":
            continue
        if char in "\x0b\x0c":
            out.append("\n")
        elif char == "\x1e":
            out.append("-")
        else:
            out.append(char)
    return "".join(out)


def _blocks(text: str) -> list[tuple[str, object]]:
    """Separa párrafos y tablas. En Word, 0x07 cierra una celda."""
    blocks: list[tuple[str, object]] = []
    cells: list[str] = []
    buffer: list[str] = []

    def close_paragraph() -> None:
        content = "".join(buffer).strip()
        buffer.clear()
        if cells:
            if content:
                cells[-1] = (cells[-1] + "\n" + content).strip()
            return
        if content:
            blocks.append(("p", content))

    for char in text:
        if char == "\x07":
            content = "".join(buffer).strip()
            buffer.clear()
            if content:
                cells.append(content)
            elif cells:
                _add_table(blocks, cells)
                cells = []
        elif char == "\x0d":
            close_paragraph()
        else:
            buffer.append(char)
    close_paragraph()
    if cells:
        _add_table(blocks, cells)
    return blocks


def _add_table(blocks: list[tuple[str, object]], cells: list[str]) -> None:
    """Guarda la fila como tabla, salvo que sean letras sueltas de un campo."""
    if len(cells) > 3 and sum(len(cell) for cell in cells) < len(cells) * 2:
        blocks.append(("p", "".join(cells)))
        return
    if blocks and blocks[-1][0] == "table":
        blocks[-1][1].append(list(cells))  # type: ignore[union-attr]
        return
    blocks.append(("table", [list(cells)]))


def _valid_image(payload: bytes) -> bool:
    from PIL import Image

    try:
        with Image.open(io.BytesIO(payload)) as probe:
            probe.size
        return True
    except Exception:  # noqa: BLE001 - datos sueltos no son una imagen
        return False


def _images(data: bytes) -> list[tuple[bytes, str]]:
    """Busca JPEG y PNG completos dentro del contenedor."""
    found: list[tuple[bytes, str]] = []
    seen: set[int] = set()

    for match in re.finditer(b"\xff\xd8\xff", data):
        start = match.start()
        end = data.find(b"\xff\xd9", start + 3)
        if end < 0:
            continue
        payload = data[start : end + 2]
        if not 1024 <= len(payload) <= _MAX_IMAGE_BYTES:
            continue
        if hash(payload) in seen or not _valid_image(payload):
            continue
        seen.add(hash(payload))
        found.append((payload, "jpeg"))

    for match in re.finditer(b"\x89PNG\r\n\x1a\n", data):
        start = match.start()
        end = data.find(b"IEND", start + 8)
        if end < 0:
            continue
        payload = data[start : end + 8]
        if not 1024 <= len(payload) <= _MAX_IMAGE_BYTES:
            continue
        if hash(payload) in seen or not _valid_image(payload):
            continue
        seen.add(hash(payload))
        found.append((payload, "png"))

    found.sort(key=lambda item: item[0].__len__(), reverse=True)
    return found[:_MAX_IMAGES]


def read(source: Path) -> Doc:
    """Lee un .doc y devuelve párrafos, tablas e imágenes."""
    try:
        import olefile
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere olefile (pip install olefile).") from exc

    try:
        ole = olefile.OleFileIO(str(source))
    except Exception as exc:  # noqa: BLE001 - archivo dañado o con contraseña
        raise ConversionError(f"No se pudo abrir el documento .doc: {exc}") from exc

    with ole:
        if not ole.exists(_WORD_STREAM):
            raise ConversionError("El archivo no parece un documento de Word 97-2003.")
        try:
            codepage = _codec(getattr(ole.get_metadata(), "codepage", None))
        except Exception:  # noqa: BLE001 - metadatos dañados
            codepage = "cp1252"
        word = ole.openstream(_WORD_STREAM).read()
        if _u16(word, 0x0A) & 0x0100:
            raise ConversionError("El documento está protegido con contraseña.")
        table = _table_stream(word, ole)
        raw = b""
        for name in ole.listdir():
            if name[0] == "Data":
                try:
                    raw = ole.openstream(name[0]).read()
                except OSError:
                    raw = b""
                break

    text = ""
    limit = _ccp_text(word) or 0
    if table:
        fc_clx, lcb_clx = _clx_offset(word)
        if not 0 <= fc_clx < len(table) or table[fc_clx : fc_clx + 1] not in (b"", b""):
            fc_clx, lcb_clx = _find_clx(table, limit)
        if lcb_clx:
            text = _piece_text(word, table, fc_clx, lcb_clx, limit, codepage)
        if not _plausible(text):
            other_fc, other_lcb = _find_clx(table, limit)
            if other_lcb and (other_fc, other_lcb) != (fc_clx, lcb_clx):
                other = _piece_text(word, table, other_fc, other_lcb, limit, codepage)
                if _plausible(other):
                    text = other
    if not text.strip() or not _plausible(text):
        legacy = _legacy_text(word, codepage)
        if _plausible(legacy):
            text = legacy
    if not text.strip():
        raise ConversionError(
            "No se pudo leer el texto del documento .doc (puede estar dañado)."
        )
    document = Doc()
    document.blocks = _blocks(_clean(text))
    payload = (word + raw)[:64 * 1024 * 1024]
    document.images = _images(payload)
    return document


def to_text(document: Doc) -> str:
    """Texto plano con las tablas como filas separadas por barras."""
    parts: list[str] = []
    for kind, payload in document.blocks:
        if kind == "p":
            parts.append(str(payload))
        else:
            parts.append(
                "\n".join(" | ".join(row) for row in payload)  # type: ignore[union-attr]
            )
    return "\n\n".join(parts).strip()


def _html_blocks(document: Doc) -> list[str]:
    parts: list[str] = []
    for kind, payload in document.blocks:
        if kind == "p":
            parts.append(f"<p>{html.escape(str(payload)).replace(chr(10), '<br>')}</p>")
            continue
        rows = "".join(
            "<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in row) + "</tr>"
            for row in payload  # type: ignore[union-attr]
        )
        parts.append(f"<table border=\"1\" cellspacing=\"0\">{rows}</table>")
    for number, (payload, kind) in enumerate(document.images, 1):
        encoded = base64.b64encode(payload).decode("ascii")
        parts.append(f'<p><img alt="Imagen {number}" src="data:image/{kind};base64,{encoded}"></p>')
    return parts


def to_html(document: Doc, title: str) -> str:
    body = "\n".join(_html_blocks(document))
    return (
        "<!DOCTYPE html>\n<html lang=\"es\"><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title>"
        "<style>body{font-family:Segoe UI,Arial,sans-serif;margin:32px auto;"
        "max-width:820px;line-height:1.5}table{border-collapse:collapse;margin:16px 0}"
        "td{border:1px solid #bbb;padding:4px 8px}img{max-width:100%}</style>"
        f"</head><body>\n{body}\n</body></html>\n"
    )


def to_docx(document: Doc, destination: Path) -> list[Path]:
    try:
        import docx
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere python-docx (pip install python-docx).") from exc

    book = docx.Document()
    for kind, payload in document.blocks:
        if kind == "p":
            book.add_paragraph(str(payload))
            continue
        rows = payload  # type: ignore[assignment]
        columns = max(len(row) for row in rows) if rows else 0
        if not columns:
            continue
        table = book.add_table(rows=0, cols=columns)
        table.style = "Table Grid"
        for row in rows:
            cells = table.add_row().cells
            for index, value in enumerate(row):
                if index < columns:
                    cells[index].text = value
    for payload, kind in document.images:
        try:
            book.add_picture(io.BytesIO(payload))
        except Exception:  # noqa: BLE001 - imagen no admitida por python-docx
            continue
    book.save(str(destination))
    return [destination]


def to_pdf(document: Doc, destination: Path, title: str = "") -> list[Path]:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.lib.utils import ImageReader
        from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Table, TableStyle
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere reportlab (pip install reportlab).") from exc

    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "Cuerpo", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=10.5, leading=14.5, spaceAfter=6,
    )
    heading = ParagraphStyle(
        "Titulo", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=16,
    )

    flowable: list[object] = []
    if title:
        flowable.append(Paragraph(html.escape(title), heading))
    width = A4[0] - 4 * cm
    for kind, payload in document.blocks:
        if kind == "p":
            safe = html.escape(str(payload)).replace("\n", "<br/>")
            flowable.append(Paragraph(safe, body))
            continue
        rows = [[cell.replace("\n", " ") for cell in row] for row in payload]  # type: ignore[union-attr]
        columns = max(len(row) for row in rows) if rows else 0
        if not columns:
            continue
        rows = [row + [""] * (columns - len(row)) for row in rows]
        table = Table(rows, colWidths=[width / columns] * columns, repeatRows=0)
        table.setStyle(
            TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa0a6")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        flowable.append(table)
        flowable.append(Paragraph("", body))

    for number, (payload, _kind) in enumerate(document.images, 1):
        try:
            image = ImageReader(io.BytesIO(payload))
            pixel_width, pixel_height = image.getSize()
            draw_width = min(width, 14 * cm)
            draw_height = draw_width * pixel_height / max(pixel_width, 1)
            if draw_height > 18 * cm:
                draw_width *= 18 * cm / draw_height
                draw_height = 18 * cm
            flowable.append(Image(io.BytesIO(payload), width=draw_width, height=draw_height))
            flowable.append(Paragraph(f"Imagen {number}", body))
        except Exception:  # noqa: BLE001 - imagen no dibujable
            continue

    if not flowable:
        flowable.append(Paragraph("El documento no tiene contenido legible.", body))
    SimpleDocTemplate(
        str(destination), pagesize=A4, title=title or destination.stem,
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
    ).build(flowable)
    return [destination]


def convert(source: Path, destination: Path) -> list[Path]:
    """Convierte un .doc conservando texto, orden, tablas e imágenes."""
    from . import textdocs

    document = read(source)
    target = extension_of(destination)
    if target == ".pdf":
        return to_pdf(document, destination, title=source.stem)
    if target == ".docx":
        return to_docx(document, destination)
    if target in (".html", ".htm"):
        destination.write_text(to_html(document, source.stem), encoding="utf-8")
        return [destination]

    text = to_text(document)
    if not text.strip():
        raise ConversionError("El documento .doc no tiene texto legible.")
    if target in (".md", ".markdown"):
        return textdocs.text_string_to_markdown(text, destination)
    if target == ".txt":
        return textdocs.text_string_to_plain(text, destination)
    if target == ".odt":
        return textdocs.text_string_to_odt(text, destination, title=source.stem)
    if target == ".rtf":
        return textdocs.text_string_to_rtf(text, destination, title=source.stem)
    textdocs.write_text(destination, text)
    return [destination]
