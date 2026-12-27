"""Conversión de hojas de cálculo y tablas.

Lee XLSX y XLSM con openpyxl, XLS con xlrd, XLSB con pyxlsb, ODS con la
biblioteca estándar y CSV/TSV con ``csv``. Escribe XLSX, ODS, CSV, TSV, HTML
y PDF. No usa ningún programa externo.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import date, datetime, time
from pathlib import Path
from typing import Iterable

from ..paths import extension_of
from . import ConversionError, register_spec

_ODS_TABLE = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
_ODS_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_ODS_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"

_MAX_ROWS = 200_000
_MAX_COLUMNS = 1_024

Sheet = tuple[str, list[list[str]]]


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _trim(rows: Iterable[list[object]]) -> list[list[str]]:
    """Quita filas y columnas vacías del final."""
    table = [[_cell_text(value) for value in row[:_MAX_COLUMNS]] for row in rows]
    table = [row for row in table[:_MAX_ROWS] if any(cell.strip() for cell in row)]
    return table


def _read_delimited(source: Path) -> list[Sheet]:
    text = source.read_bytes().decode("utf-8-sig", errors="replace")
    delimiter = "\t" if extension_of(source) == ".tsv" else ","
    if extension_of(source) == ".csv":
        sample = "\n".join(text.splitlines()[:20])
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    rows = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    table = _trim(rows)
    if not table:
        raise ConversionError("La tabla está vacía.")
    return [("Hoja1", table)]


def _read_xlsx(source: Path) -> list[Sheet]:
    try:
        import openpyxl
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere openpyxl (pip install openpyxl).") from exc

    try:
        workbook = openpyxl.load_workbook(str(source), data_only=True, read_only=True)
    except Exception as exc:
        raise ConversionError(f"No se pudo leer el libro: {exc}") from exc
    sheets: list[Sheet] = []
    try:
        for worksheet in workbook.worksheets:
            rows = _trim(worksheet.iter_rows(values_only=True))
            if rows:
                sheets.append((worksheet.title or f"Hoja{len(sheets) + 1}", rows))
    finally:
        workbook.close()
    if not sheets:
        raise ConversionError("El libro no tiene datos.")
    return sheets


def _read_xls(source: Path) -> list[Sheet]:
    """XLS de Excel 97-2003 con xlrd."""
    try:
        import xlrd
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere xlrd (pip install xlrd).") from exc

    try:
        book = xlrd.open_workbook(str(source))
    except Exception as exc:
        raise ConversionError(f"No se pudo leer el libro XLS: {exc}") from exc

    sheets: list[Sheet] = []
    for worksheet in book.sheets():
        rows: list[list[str]] = []
        for index in range(worksheet.nrows):
            row: list[str] = []
            for column in range(worksheet.ncols):
                cell = worksheet.cell(index, column)
                if cell.ctype == xlrd.XL_CELL_DATE:
                    try:
                        row.append(_cell_text(xlrd.xldate_as_datetime(cell.value, book.datemode)))
                        continue
                    except Exception:
                        pass
                row.append(_cell_text(cell.value))
            rows.append(row)
        table = _trim(rows)
        if table:
            sheets.append((worksheet.name or f"Hoja{len(sheets) + 1}", table))
    if not sheets:
        raise ConversionError("El libro no tiene datos.")
    return sheets


def _read_xlsb(source: Path) -> list[Sheet]:
    """XLSB de Excel binario con pyxlsb."""
    try:
        import pyxlsb
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere pyxlsb (pip install pyxlsb).") from exc

    sheets: list[Sheet] = []
    try:
        with pyxlsb.open_workbook(str(source)) as workbook:
            for position, name in enumerate(workbook.sheets, 1):
                with workbook.get_sheet(position) as sheet:
                    rows = [[_cell_text(cell.v) for cell in row] for row in sheet.rows()]
                table = _trim(rows)
                if table:
                    sheets.append((name or f"Hoja{len(sheets) + 1}", table))
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError(f"No se pudo leer el libro XLSB: {exc}") from exc

    if not sheets:
        raise ConversionError("El libro no tiene datos.")
    return sheets


def _ods_cell_text(cell) -> str:
    parts = [cell.text or ""]
    for paragraph in cell.iter(f"{{{_ODS_TEXT}}}p"):
        parts.append("".join(paragraph.itertext()))
    return " ".join(part.strip() for part in parts if part and part.strip())


def _read_ods(source: Path) -> list[Sheet]:
    import xml.etree.ElementTree as ET

    try:
        with zipfile.ZipFile(source) as archive:
            content = archive.read("content.xml")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise ConversionError(f"No se pudo leer el ODS: {exc}") from exc
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise ConversionError(f"El ODS contiene XML no válido: {exc}") from exc

    sheets: list[Sheet] = []
    for table in root.iter(f"{{{_ODS_TABLE}}}table"):
        name = table.attrib.get(f"{{{_ODS_TABLE}}}name") or f"Hoja{len(sheets) + 1}"
        rows: list[list[str]] = []
        for row in table.iter(f"{{{_ODS_TABLE}}}table-row"):
            repeated_rows = int(row.attrib.get(f"{{{_ODS_TABLE}}}number-rows-repeated", "1"))
            cells: list[str] = []
            for cell in row:
                tag = cell.tag.rsplit("}", 1)[-1]
                if tag not in ("table-cell", "covered-table-cell"):
                    continue
                repeated = int(cell.attrib.get(f"{{{_ODS_TABLE}}}number-columns-repeated", "1"))
                value = _ods_cell_text(cell)
                cells.extend([value] * min(repeated, _MAX_COLUMNS))
            trimmed = _trim([cells])
            if trimmed:
                for _ in range(min(repeated_rows, _MAX_ROWS)):
                    rows.append(trimmed[0])
        if rows:
            sheets.append((name, rows[:_MAX_ROWS]))
    if not sheets:
        raise ConversionError("La hoja de cálculo no tiene datos.")
    return sheets


def read_sheets(source: Path) -> list[Sheet]:
    extension = extension_of(source)
    if extension in (".csv", ".tsv"):
        return _read_delimited(source)
    if extension in (".xlsx", ".xlsm"):
        return _read_xlsx(source)
    if extension == ".ods":
        return _read_ods(source)
    if extension == ".xls":
        return _read_xls(source)
    if extension == ".xlsb":
        return _read_xlsb(source)
    raise ConversionError(f"No hay lector para la hoja de cálculo {extension}.")


# --------------------------------------------------------------------------- #
# Escritura
# --------------------------------------------------------------------------- #


def _write_xlsx(destination: Path, sheets: list[Sheet]) -> None:
    import openpyxl

    workbook = openpyxl.Workbook()
    default = workbook.active
    for index, (name, rows) in enumerate(sheets):
        worksheet = default if index == 0 else workbook.create_sheet()
        worksheet.title = name[:31] or f"Hoja{index + 1}"
        for row in rows:
            worksheet.append([_as_value(cell) for cell in row])
    try:
        workbook.save(str(destination))
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el XLSX: {exc}") from exc


def _as_value(cell: str):
    """Número si el texto lo parece; si no, texto."""
    text = cell.strip()
    if not text:
        return None
    if re.fullmatch(r"-?\d+", text):
        try:
            return int(text)
        except ValueError:
            return text
    if re.fullmatch(r"-?\d+[.,]\d+", text):
        try:
            return float(text.replace(",", "."))
        except ValueError:
            return text
    return cell


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _write_ods(destination: Path, sheets: list[Sheet]) -> None:
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<office:document-content '
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'office:version="1.2"><office:body><office:spreadsheet>',
    ]
    for name, rows in sheets:
        parts.append(f'<table:table table:name="{_xml_escape(name[:31])}">')
        for row in rows:
            parts.append("<table:table-row>")
            for cell in row:
                parts.append(
                    '<table:table-cell office:value-type="string">'
                    f"<text:p>{_xml_escape(cell)}</text:p></table:table-cell>"
                )
            parts.append("</table:table-row>")
        parts.append("</table:table>")
    parts.append("</office:spreadsheet></office:body></office:document-content>")
    manifest = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
        'manifest:version="1.2">'
        '<manifest:file-entry manifest:full-path="/" '
        'manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>'
        '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
        "</manifest:manifest>"
    )
    try:
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "mimetype",
                "application/vnd.oasis.opendocument.spreadsheet",
                compress_type=zipfile.ZIP_STORED,
            )
            archive.writestr("META-INF/manifest.xml", manifest.encode("utf-8"))
            archive.writestr("content.xml", "".join(parts).encode("utf-8"))
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el ODS: {exc}") from exc


def _sheet_file(destination: Path, sheet: str, total: int) -> Path:
    if total == 1:
        return destination
    safe = re.sub(r"[^\w\- ]+", "_", sheet).strip() or "hoja"
    return destination.with_name(f"{destination.stem}.{safe}{destination.suffix}")


def _write_delimited(destination: Path, sheets: list[Sheet]) -> Path:
    delimiter = "\t" if extension_of(destination) == ".tsv" else ","
    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter)
        writer.writerows(sheets[0][1])
    return destination


def _write_html(destination: Path, sheets: list[Sheet]) -> None:
    blocks: list[str] = []
    for name, rows in sheets:
        caption = f"<h2>{_xml_escape(name)}</h2>" if len(sheets) > 1 else ""
        body = "".join(
            "<tr>"
            + "".join(f"<td>{_xml_escape(cell)}</td>" for cell in row)
            + "</tr>\n"
            for row in rows
        )
        blocks.append(f'{caption}<table border="1" cellspacing="0">{body}</table>')
    destination.write_text(
        "<!DOCTYPE html><html lang=\"es\"><head><meta charset=\"utf-8\">"
        f"<title>{_xml_escape(destination.stem)}</title>"
        "<style>table{border-collapse:collapse;margin:1rem 0}"
        "td{border:1px solid #d0d7de;padding:.35rem .6rem;font-family:sans-serif}</style>"
        "</head><body>\n" + "\n".join(blocks) + "\n</body></html>\n",
        encoding="utf-8",
    )


def _write_pdf(destination: Path, sheets: list[Sheet]) -> None:
    from .textdocs import text_string_to_pdf

    lines: list[str] = []
    for name, rows in sheets:
        if len(sheets) > 1:
            lines.extend([name.upper(), ""])
        lines.extend("  ".join(row).rstrip() for row in rows)
        lines.append("")
    text_string_to_pdf("\n".join(lines).strip() + "\n", destination, title=destination.stem)


def _convert(source: Path, destination: Path) -> list[Path]:
    target = extension_of(destination)
    sheets = read_sheets(source)
    if target in (".xlsx", ".xlsm"):
        _write_xlsx(destination, sheets)
        return [destination]
    if target == ".ods":
        _write_ods(destination, sheets)
        return [destination]
    if target in (".csv", ".tsv"):
        outputs: list[Path] = []
        for name, rows in sheets:
            item = _sheet_file(destination, name, len(sheets))
            _write_delimited(item, [(name, rows)])
            outputs.append(item)
        return outputs
    if target == ".html":
        _write_html(destination, sheets)
        return [destination]
    if target == ".pdf":
        _write_pdf(destination, sheets)
        return [destination]
    raise ConversionError(f"Formato de hoja de cálculo no soportado: {target}")


def register_all() -> None:
    from .. import compat

    handled = {".xlsx", ".xlsm", ".ods", ".csv", ".tsv", ".html", ".pdf", ".xls", ".xlsb"}
    for fmt in compat.FORMATS:
        if fmt.category != "Hoja de cálculo":
            continue
        for spec in compat.routes_for(fmt.extension):
            if spec.target not in handled:
                continue
            if spec.engine == "libreoffice":
                from .office import convert_libreoffice

                register_spec(fmt.extension, spec.target, convert_libreoffice)
            elif spec.engine in ("openpyxl", "stdlib", "xlrd", "pyxlsb"):
                register_spec(fmt.extension, spec.target, _convert)
