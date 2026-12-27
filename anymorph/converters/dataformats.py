"""Conversión entre datos estructurados: JSON, XML, YAML, TOML, INI, CSV y TSV.

Todas las rutas son direccionales y están declaradas en :mod:`anymorph.compat`.
Ninguna conversión cambia solo la extensión: el contenido se lee y se vuelve a
escribir en el formato de destino.
"""

from __future__ import annotations

import configparser
import csv
import io
import json
import re
from pathlib import Path
from typing import Any

from ..paths import extension_of
from . import ConversionError, register_spec

_MAX_ROWS = 200_000


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- #
# Lectura
# --------------------------------------------------------------------------- #


def _yaml_module():
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere PyYAML (pip install pyyaml).") from exc
    return yaml


def _xml_element(element) -> Any:
    children = list(element)
    if not children:
        return (element.text or "").strip()
    result: dict[str, Any] = {}
    for child in children:
        tag = child.tag.rsplit("}", 1)[-1]
        value = _xml_element(child)
        if tag in result:
            if not isinstance(result[tag], list):
                result[tag] = [result[tag]]
            result[tag].append(value)
        else:
            result[tag] = value
    for key, value in element.attrib.items():
        result["@" + key.rsplit("}", 1)[-1]] = value
    return result


def load_data(source: Path) -> Any:
    extension = extension_of(source)
    text = _read_text(source)
    if extension == ".json":
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConversionError(f"El JSON no es válido: {exc}") from exc
    if extension == ".ndjson":
        items: list[Any] = []
        for number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ConversionError(f"La línea {number} del NDJSON no es JSON válido: {exc}") from exc
        if not items:
            raise ConversionError("El archivo NDJSON está vacío.")
        return items
    if extension in (".yaml", ".yml"):
        try:
            return _yaml_module().safe_load(text)
        except Exception as exc:
            raise ConversionError(f"El YAML no es válido: {exc}") from exc
    if extension == ".toml":
        try:
            import tomllib
        except ImportError as exc:  # pragma: no cover - Python < 3.11
            raise ConversionError("Se necesita Python 3.11 o superior para leer TOML.") from exc
        try:
            return tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConversionError(f"El TOML no es válido: {exc}") from exc
    if extension == ".ini":
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str  # conserva mayúsculas
        try:
            parser.read_string(text)
        except configparser.Error as exc:
            raise ConversionError(f"El INI no es válido: {exc}") from exc
        return {section: dict(parser[section]) for section in parser.sections()}
    if extension == ".properties":
        result: dict[str, str] = {}
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped[0] in "#!":
                continue
            match = re.match(r"([^=:]+)[=:]\s*(.*)$", stripped)
            if match:
                result[match.group(1).strip()] = match.group(2).strip()
        if not result:
            raise ConversionError("El archivo de propiedades está vacío.")
        return result
    if extension == ".xml":
        import xml.etree.ElementTree as ET

        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            raise ConversionError(f"El XML no es válido: {exc}") from exc
        children = list(root)
        tags = {child.tag for child in children}
        if children and len(tags) == 1:
            # Lista de registros repetidos: se trata como una tabla.
            rows: list[Any] = []
            for child in children:
                value = _xml_element(child)
                if isinstance(value, dict):
                    rows.append(value)
                else:
                    rows.append({child.tag.rsplit("}", 1)[-1]: value})
            return rows
        return {root.tag.rsplit("}", 1)[-1]: _xml_element(root)}
    if extension in (".csv", ".tsv"):
        delimiter = "\t" if extension == ".tsv" else ","
        if extension == ".csv":
            sample = "\n".join(text.splitlines()[:20])
            try:
                delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
            except csv.Error:
                delimiter = ","
        rows = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
        rows = [row for row in rows if any(cell.strip() for cell in row)][:_MAX_ROWS]
        if not rows:
            raise ConversionError("La tabla está vacía.")
        header = [cell.strip() or f"columna_{index + 1}" for index, cell in enumerate(rows[0])]
        return [dict(zip(header, row)) for row in rows[1:]]
    raise ConversionError(f"No hay lector para el formato {extension}.")


# --------------------------------------------------------------------------- #
# Escritura
# --------------------------------------------------------------------------- #


def _safe_tag(tag: str) -> str:
    return re.sub(r"[^\w.\-]", "_", tag) or "item"


def _data_to_xml(data: Any, root: str = "root") -> str:
    def render(value: Any, tag: str) -> str:
        safe = _safe_tag(tag)
        if isinstance(value, list):
            # Una lista se envuelve en un elemento; si no, el XML tendría
            # varios elementos raíz y no sería válido.
            inner = "".join(render(item, "item") for item in value)
            return f"<{safe}>{inner}</{safe}>"
        if isinstance(value, dict):
            inner = []
            for key, item in value.items():
                if key.startswith("@"):
                    continue
                inner.append(render(item, key))
            attributes = "".join(
                " " + _safe_tag(key[1:]) + '="' + _escape(str(item)) + '"'
                for key, item in value.items()
                if key.startswith("@")
            )
            return f"<{safe}{attributes}>{''.join(inner)}</{safe}>"
        if value is None:
            return f"<{safe}/>"
        return f"<{safe}>{_escape(str(value))}</{safe}>"

    def _escape(text: str) -> str:
        return (
            text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    return '<?xml version="1.0" encoding="utf-8"?>\n' + render(data, root) + "\n"


def _tabular(data: Any) -> tuple[list[str], list[list[Any]]]:
    if isinstance(data, list) and data and isinstance(data[0], dict):
        columns: list[str] = []
        for item in data:
            if isinstance(item, dict):
                for key in item:
                    if key not in columns:
                        columns.append(key)
        return columns, [[item.get(column, "") for column in columns] for item in data if isinstance(item, dict)]
    if isinstance(data, list) and data and isinstance(data[0], list):
        columns = [f"columna_{index + 1}" for index in range(max(len(row) for row in data))]
        return columns, [list(row) for row in data]
    if isinstance(data, dict):
        scalar = {key: value for key, value in data.items() if not isinstance(value, (dict, list))}
        if scalar:
            return list(scalar), [list(scalar.values())]
    raise ConversionError(
        "Los datos no son una tabla. Se necesita una lista de objetos o de listas."
    )


def _delimiter_for(extension: str) -> str:
    return "\t" if extension == ".tsv" else ","


def _to_text(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n"


def _toml_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_scalar(item) for item in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def _toml_dump(data: dict[str, Any]) -> str:
    lines: list[str] = []
    tables: list[tuple[str, dict[str, Any]]] = []

    def walk(table: dict[str, Any], prefix: str) -> None:
        scalars = {
            key: value
            for key, value in table.items()
            if not isinstance(value, dict)
            and not (isinstance(value, list) and value and isinstance(value[0], dict))
        }
        for key, value in scalars.items():
            lines.append(f"{key} = {_toml_scalar(value)}")
        if scalars and prefix:
            lines.append("")
        for key, value in table.items():
            name = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                tables.append((name, value))
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                for item in value:
                    tables.append((name + "[]", item))

    if not isinstance(data, dict):
        raise ConversionError("TOML necesita un objeto en el nivel superior.")
    walk(data, "")
    for name, table in tables:
        if name.endswith("[]"):
            lines.append(f"[[{name[:-2]}]]")
        else:
            lines.append(f"[{name}]")
        for key, value in table.items():
            if not isinstance(value, (dict, list)):
                lines.append(f"{key} = {_toml_scalar(value)}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _convert(source: Path, destination: Path) -> list[Path]:
    target = extension_of(destination)
    data = load_data(source)

    if target == ".json":
        destination.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
        return [destination]
    if target in (".yaml", ".yml"):
        destination.write_text(
            _yaml_module().safe_dump(
                data, allow_unicode=True, sort_keys=False, default_flow_style=False
            ),
            encoding="utf-8",
        )
        return [destination]
    if target == ".xml":
        root = source.stem if not isinstance(data, (list, dict)) else "root"
        if isinstance(data, dict) and len(data) == 1:
            root, data = next(iter(data.items()))
        destination.write_text(_data_to_xml(data, root=str(root)), encoding="utf-8")
        return [destination]
    if target == ".toml":
        if not isinstance(data, dict):
            data = {"items": data}
        destination.write_text(_toml_dump(data), encoding="utf-8")
        return [destination]
    if target in (".csv", ".tsv"):
        columns, rows = _tabular(data)
        with destination.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=_delimiter_for(target))
            writer.writerow(columns)
            writer.writerows(rows)
        return [destination]
    if target == ".txt":
        destination.write_text(_to_text(data), encoding="utf-8")
        return [destination]
    raise ConversionError(f"Formato de datos no soportado: {target}")


def register_all() -> None:
    from .. import compat

    for fmt in compat.FORMATS:
        if fmt.category != "Datos":
            continue
        for spec in compat.routes_for(fmt.extension):
            if spec.engine in ("stdlib", "yaml"):
                register_spec(fmt.extension, spec.target, _convert)
