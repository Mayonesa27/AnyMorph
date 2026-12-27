"""Dibujo de imágenes vectoriales de Windows (EMF y WMF) sin programas externos.

Un EMF y un WMF son listas de órdenes de dibujo: líneas, rectángulos, elipses y
textos. Aquí se leen esas órdenes, se mide el dibujo y se pinta en un PDF con
reportlab. Si el destino es PNG, el PDF se convierte en imagen con Qt.

Se cubren las órdenes habituales. Las órdenes raras (tramados, degradados,
mapas de bits incrustados, mezclas) se ignoran sin romper la conversión.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_spec

_MM_PT = 72.0 / 25.4
_MAX_POINTS = 400_000

Colour = tuple[float, float, float]


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "little")


def _i16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "little", signed=True)


def _u32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "little")


def _i32(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 4], "little", signed=True)


def _colour(value: int) -> Colour:
    """COLORREF (0x00BBGGRR) a una terna de 0 a 1."""
    return (value & 0xFF) / 255.0, ((value >> 8) & 0xFF) / 255.0, ((value >> 16) & 0xFF) / 255.0


def _fit(points: list[tuple[float, float]], width: float, height: float, box: tuple[float, float, float, float]):
    """Escala y desplaza las órdenes para que entren en la página."""
    left, top, right, bottom = box
    span_x = max(right - left, 1.0)
    span_y = max(bottom - top, 1.0)
    scale = min(width / span_x, height / span_y)
    offset_x = (width - span_x * scale) / 2
    offset_y = (height - span_y * scale) / 2

    def project(x: float, y: float) -> tuple[float, float]:
        return (
            offset_x + (x - left) * scale,
            height - offset_y - (y - top) * scale,
        )

    return project


def _extent(points: list[tuple[float, float]], text_points: list[tuple[float, float]]):
    values = points + text_points
    if not values:
        return None
    xs = [point[0] for point in values]
    ys = [point[1] for point in values]
    return min(xs), min(ys), max(xs), max(ys)


# --------------------------------------------------------------------------- #
# EMF
# --------------------------------------------------------------------------- #


def _emf_records(data: bytes):
    offset = 0
    while offset + 8 <= len(data):
        size = _u32(data, offset + 4)
        if size < 8 or offset + size > len(data):
            break
        yield _u32(data, offset), data[offset : offset + size]
        offset += size


def _points(data: bytes, offset: int, count: int) -> list[tuple[float, float]]:
    count = min(max(count, 0), _MAX_POINTS)
    return [
        (float(_i32(data, offset + 8 * k)), float(_i32(data, offset + 8 * k + 4)))
        for k in range(count)
    ]


def _emf_ops(data: bytes):
    """Órdenes de un EMF como tuplas simples, sin dibujar."""
    pens: dict[int, tuple[Colour, float]] = {}
    brushes: dict[int, Colour | None] = {}
    current_pen = ((0.0, 0.0, 0.0), 1.0)
    current_brush: Colour | None = None
    text_colour: Colour = (0.0, 0.0, 0.0)
    last = (0.0, 0.0)

    for kind, record in _emf_records(data):
        try:
            if kind in (3, 4, 6):
                points = _points(record, 28, _u32(record, 24))
                yield "poly", points, kind == 3, current_pen, current_brush
            elif kind == 7:
                count = _u32(record, 24)
                sizes = [_u32(record, 28 + 4 * k) for k in range(min(count, 4096))]
                position = 28 + 4 * min(count, 4096)
                for size in sizes:
                    yield "poly", _points(record, position, size), True, current_pen, current_brush
                    position += 8 * size
            elif kind == 27:
                last = (float(_i32(record, 8)), float(_i32(record, 12)))
            elif kind == 54:
                current = (float(_i32(record, 8)), float(_i32(record, 12)))
                yield "poly", [last, current], False, current_pen, current_brush
                last = current
            elif kind == 42:
                yield "ellipse", (
                    float(_i32(record, 8)), float(_i32(record, 12)),
                    float(_i32(record, 16)), float(_i32(record, 20)),
                ), current_pen, current_brush
            elif kind in (43, 44):
                yield "rect", (
                    float(_i32(record, 8)), float(_i32(record, 12)),
                    float(_i32(record, 16)), float(_i32(record, 20)),
                ), current_pen, current_brush
            elif kind in (83, 84):
                x, y = _i32(record, 36), _i32(record, 40)
                chars = _u32(record, 44)
                offset = _u32(record, 48)
                if 0 < offset < len(record) and chars < 10000:
                    raw = record[offset : offset + chars * (2 if kind == 84 else 1)]
                    value = raw.decode("utf-16le" if kind == 84 else "cp1252", "replace")
                    yield "text", (float(x), float(y)), value, text_colour
            elif kind == 24:
                text_colour = _colour(_u32(record, 8))
            elif kind == 38:
                pens[_u32(record, 8)] = (_colour(_u32(record, 24)), float(max(abs(_i32(record, 20)), 1)))
            elif kind == 95:
                pens[_u32(record, 8)] = (_colour(_u32(record, 40)), float(max(abs(_i32(record, 32)), 1)))
            elif kind == 39:
                brushes[_u32(record, 8)] = None if _u32(record, 12) == 1 else _colour(_u32(record, 16))
            elif kind == 37:
                index = _u32(record, 8)
                if index in pens:
                    current_pen = pens[index]
                elif index in brushes:
                    current_brush = brushes[index]
        except (IndexError, ValueError):
            continue


def _draw_emf(source: Path, destination: Path) -> list[Path]:
    from reportlab.pdfgen import canvas

    data = source.read_bytes()
    if len(data) < 88 or _u32(data, 40) != 0x464D4520:
        raise ConversionError("El archivo no es un EMF válido.")

    frame_left, frame_top = _i32(data, 24), _i32(data, 28)
    frame_right, frame_bottom = _i32(data, 32), _i32(data, 36)
    width = (frame_right - frame_left) * 0.01 * _MM_PT
    height = (frame_bottom - frame_top) * 0.01 * _MM_PT
    if width <= 1 or height <= 1:
        width, height = 480.0, 360.0

    ops = list(_emf_ops(data))
    if not ops:
        raise ConversionError("El EMF no tiene órdenes de dibujo legibles.")

    flat: list[tuple[float, float]] = []
    texts: list[tuple[float, float]] = []
    for op in ops:
        if op[0] == "poly":
            flat.extend(op[1])
        elif op[0] in ("rect", "ellipse"):
            left, top, right, bottom = op[1]
            flat.extend([(left, top), (right, bottom)])
        elif op[0] == "text":
            texts.append(op[1])

    box = _extent(flat, texts)
    if box is None:
        box = (0.0, 0.0, width, height)
    project = _fit(flat + texts, width, height, box)
    scale = min(width / max(box[2] - box[0], 1.0), height / max(box[3] - box[1], 1.0))

    pdf = canvas.Canvas(str(destination), pagesize=(width, height))
    pdf.setTitle(destination.stem)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)

    for op in ops:
        kind = op[0]
        if kind == "poly":
            _, points, closed, pen, brush = op
            if len(points) < 2:
                continue
            pdf.setStrokeColorRGB(*pen[0])
            pdf.setLineWidth(max(pen[1] * scale, 0.25))
            path = pdf.beginPath()
            path.moveTo(*project(*points[0]))
            for x, y in points[1:]:
                path.lineTo(*project(x, y))
            if closed:
                path.close()
            fill = 0
            if closed and brush:
                pdf.setFillColorRGB(*brush)
                fill = 1
            pdf.drawPath(path, stroke=1, fill=fill)
        elif kind in ("rect", "ellipse"):
            _, (left, top, right, bottom), pen, brush = op
            x1, y1 = project(left, top)
            x2, y2 = project(right, bottom)
            pdf.setStrokeColorRGB(*pen[0])
            pdf.setLineWidth(max(pen[1] * scale, 0.25))
            fill = 0
            if brush:
                pdf.setFillColorRGB(*brush)
                fill = 1
            if kind == "rect":
                pdf.rect(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1), stroke=1, fill=fill)
            else:
                pdf.ellipse(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), stroke=1, fill=fill)
        elif kind == "text":
            _, (x, y), value, colour = op
            value = value.replace("\r", " ").replace("\n", " ").strip()
            if not value:
                continue
            size = 12.0
            px, py = project(x, y)
            pdf.setFillColorRGB(*colour)
            pdf.setFont("Helvetica", size)
            pdf.drawString(px, py, value)

    pdf.showPage()
    pdf.save()
    return [destination]


# --------------------------------------------------------------------------- #
# WMF
# --------------------------------------------------------------------------- #


def _wmf_start(data: bytes) -> tuple[int, tuple[float, float, float, float]]:
    """Inicio de las órdenes y caja del dibujo."""
    if len(data) >= 22 and _u32(data, 0) == 0x9AC6CDD7:
        box = (
            float(_i16(data, 6)), float(_i16(data, 8)),
            float(_i16(data, 10)), float(_i16(data, 12)),
        )
        header = _u16(data, 24) * 2 or 18
        return 22 + header, box
    header = _u16(data, 2) * 2 or 18
    return header, (0.0, 0.0, 1000.0, 1000.0)


def _wmf_ops(data: bytes):
    offset, box = _wmf_start(data)
    pens: dict[int, tuple[Colour, float]] = {}
    brushes: dict[int, Colour | None] = {}
    current_pen = ((0.0, 0.0, 0.0), 1.0)
    current_brush: Colour | None = None
    text_colour: Colour = (0.0, 0.0, 0.0)
    window_org = (0, 0)
    window_ext = (1000, 1000)
    last = (0, 0)
    position = offset

    while position + 6 <= len(data):
        size = _u32(data, position) * 2
        function = _u16(data, position + 4)
        if size < 6 or position + size > len(data):
            break
        record = data[position : position + size]
        try:
            if function == 0x0209:
                text_colour = _colour(_u32(record, 6))
            elif function == 0x02FA:
                pens[_u16(record, 6)] = (_colour(_u32(record, 16)), float(max(abs(_i16(record, 10)), 1)))
            elif function == 0x02FC:
                brushes[_u16(record, 6)] = None if _i16(record, 6 + 0) == 1 else _colour(_u32(record, 10))
            elif function == 0x012D:
                index = _u16(record, 6)
                if index in pens:
                    current_pen = pens[index]
                elif index in brushes:
                    current_brush = brushes[index]
            elif function in (0x0325, 0x0324):
                count = _i16(record, 6)
                points = [
                    (float(_i16(record, 8 + 4 * k)), float(_i16(record, 10 + 4 * k)))
                    for k in range(min(max(count, 0), 20000))
                ]
                yield "poly", points, function == 0x0324, current_pen, current_brush
            elif function in (0x041B, 0x0418):
                bottom_y, right_x = _i16(record, 6), _i16(record, 8)
                top_y, left_x = _i16(record, 10), _i16(record, 12)
                kind = "rect" if function == 0x041B else "ellipse"
                yield kind, (float(left_x), float(top_y), float(right_x), float(bottom_y)), current_pen, current_brush
            elif function == 0x0213:
                last = (_i16(record, 8), _i16(record, 6))
            elif function == 0x0214:
                current = (_i16(record, 8), _i16(record, 6))
                yield "poly", [(float(last[0]), float(last[1])), (float(current[0]), float(current[1]))], False, current_pen, current_brush
                last = current
            elif function == 0x0521:
                count = _i16(record, 6)
                value = record[8 : 8 + count].decode("cp1252", "replace")
                x = _i16(record, 8 + count + 2)
                y = _i16(record, 8 + count)
                yield "text", (float(x), float(y)), value, text_colour
            elif function == 0x0A32:
                y, x = _i16(record, 6), _i16(record, 8)
                count = _i16(record, 10)
                value = record[18 : 18 + count].decode("cp1252", "replace")
                yield "text", (float(x), float(y)), value, text_colour
        except (IndexError, ValueError):
            pass
        position += size


def _draw_wmf(source: Path, destination: Path) -> list[Path]:
    from reportlab.pdfgen import canvas

    data = source.read_bytes()
    if len(data) < 20:
        raise ConversionError("El archivo no es un WMF válido.")
    _, box = _wmf_start(data)
    width = max(box[2] - box[0], 1.0)
    height = max(box[3] - box[1], 1.0)

    ops = list(_wmf_ops(data))
    if not ops:
        raise ConversionError("El WMF no tiene órdenes de dibujo legibles.")

    flat: list[tuple[float, float]] = []
    texts: list[tuple[float, float]] = []
    for op in ops:
        if op[0] == "poly":
            flat.extend(op[1])
        elif op[0] in ("rect", "ellipse"):
            left, top, right, bottom = op[1]
            flat.extend([(left, top), (right, bottom)])
        elif op[0] == "text":
            texts.append(op[1])
    measured = _extent(flat, texts)
    if measured is None:
        measured = box
    page_width = max(width, 1.0)
    page_height = max(height, 1.0)
    project = _fit(flat + texts, page_width, page_height, measured)
    scale = min(
        page_width / max(measured[2] - measured[0], 1.0),
        page_height / max(measured[3] - measured[1], 1.0),
    )

    pdf = canvas.Canvas(str(destination), pagesize=(page_width, page_height))
    pdf.setTitle(destination.stem)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.rect(0, 0, page_width, page_height, fill=1, stroke=0)

    for op in ops:
        if op[0] == "poly":
            _, points, closed, pen, brush = op
            if len(points) < 2:
                continue
            pdf.setStrokeColorRGB(*pen[0])
            pdf.setLineWidth(max(pen[1] * scale, 0.25))
            path = pdf.beginPath()
            path.moveTo(*project(*points[0]))
            for x, y in points[1:]:
                path.lineTo(*project(x, y))
            if closed:
                path.close()
            pdf.drawPath(path, stroke=1, fill=0)
        elif op[0] in ("rect", "ellipse"):
            _, (left, top, right, bottom), pen, brush = op
            x1, y1 = project(left, top)
            x2, y2 = project(right, bottom)
            pdf.setStrokeColorRGB(*pen[0])
            pdf.setLineWidth(max(pen[1] * scale, 0.25))
            fill = 0
            if brush:
                pdf.setFillColorRGB(*brush)
                fill = 1
            if op[0] == "rect":
                pdf.rect(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1), stroke=1, fill=fill)
            else:
                pdf.ellipse(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), stroke=1, fill=fill)
        elif op[0] == "text":
            _, (x, y), value, colour = op
            value = value.replace("\r", " ").replace("\n", " ").strip()
            if not value:
                continue
            pdf.setFillColorRGB(*colour)
            pdf.setFont("Helvetica", 10.0)
            pdf.drawString(*project(x, y), value)

    pdf.showPage()
    pdf.save()
    return [destination]


# --------------------------------------------------------------------------- #
# Salida
# --------------------------------------------------------------------------- #


def _to_png(pdf_path: Path, destination: Path) -> bool:
    """Pasa el PDF a PNG con Qt, que ya va dentro de la aplicación."""
    try:
        from PyQt6.QtCore import QSize
        from PyQt6.QtGui import QGuiApplication
        from PyQt6.QtPdf import QPdfDocument, QPdfDocumentRenderOptions
    except ImportError:
        return False
    created = QGuiApplication.instance() is None
    if created:
        QGuiApplication([])
    document = QPdfDocument(None)
    if document.load(str(pdf_path)) != QPdfDocument.Error.None_:
        return False
    size = document.pagePointSize(0)
    if not size.width():
        return False
    width = 1600
    image = document.render(
        0, QSize(width, int(width * size.height() / size.width())), QPdfDocumentRenderOptions()
    )
    saved = image.save(str(destination), "PNG")
    document.close()
    return bool(saved)


def convert(source: Path, destination: Path) -> list[Path]:
    """EMF o WMF a PDF o PNG."""
    target = extension_of(destination)
    if target not in (".pdf", ".png"):
        raise ConversionError(f"Destino no soportado para vectores: {target}")
    render = _draw_emf if extension_of(source) == ".emf" else _draw_wmf

    if target == ".pdf":
        return render(source, destination)

    with tempfile.TemporaryDirectory(prefix="anymorph_") as folder:
        temporary = Path(folder) / "vector.pdf"
        render(source, temporary)
        if not _to_png(temporary, destination):
            raise ConversionError("No se pudo crear el PNG del dibujo vectorial.")
    return [destination]


def register_all() -> None:
    """Registra EMF y WMF con el lector propio."""
    from .. import compat

    for source in (".emf", ".wmf"):
        for spec in compat.routes_for(source):
            register_spec(source, spec.target, convert)
