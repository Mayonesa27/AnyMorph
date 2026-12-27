"""Conversión de bases de datos SQLite, CSV, JSON y volcados SQL."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_spec

_SQLITE = (".db", ".sqlite", ".sqlite3")
_CSV = (".csv", ".tsv")
_ROW_LIMIT = 200_000


def _read_text_file(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _safe_table_name(name: str) -> str:
    cleaned = "".join(char if char.isalnum() or char == "_" else "_" for char in name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = "tabla_" + cleaned
    return cleaned


def _connect_readonly(path: Path) -> sqlite3.Connection:
    try:
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise ConversionError(f"No se pudo abrir la base de datos: {exc}") from exc
    return connection


def _tables(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row[0] for row in rows]


def _rows(connection: sqlite3.Connection, table: str) -> tuple[list[str], list[tuple]]:
    try:
        cursor = connection.execute(f"SELECT * FROM {_quote(table)} LIMIT {_ROW_LIMIT}")
        columns = [description[0] for description in cursor.description or []]
        return columns, cursor.fetchall()
    except sqlite3.Error as exc:
        raise ConversionError(f"No se pudo leer la tabla «{table}»: {exc}") from exc


def _json_default(value):
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


def _literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, bytes):
        return "X'" + value.hex() + "'"
    return "'" + str(value).replace("'", "''") + "'"


def sqlite_to_csv(source: Path, destination: Path) -> list[Path]:
    connection = _connect_readonly(source)
    try:
        tables = _tables(connection)
        if not tables:
            raise ConversionError("La base de datos no contiene tablas.")
        outputs: list[Path] = []
        for table in tables:
            name = destination.name if len(tables) == 1 else f"{destination.stem}.{_safe_table_name(table)}{destination.suffix}"
            target = destination.with_name(name)
            columns, rows = _rows(connection, table)
            with target.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(columns)
                writer.writerows(rows)
            outputs.append(target)
        return outputs
    finally:
        connection.close()


def sqlite_to_json(source: Path, destination: Path) -> list[Path]:
    connection = _connect_readonly(source)
    try:
        tables = _tables(connection)
        if not tables:
            raise ConversionError("La base de datos no contiene tablas.")
        payload = {"database": source.name, "tables": {}}
        for table in tables:
            columns, rows = _rows(connection, table)
            payload["tables"][table] = [dict(zip(columns, row)) for row in rows]
        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default),
            encoding="utf-8",
        )
        return [destination]
    finally:
        connection.close()


def sqlite_to_sql(source: Path, destination: Path) -> list[Path]:
    connection = _connect_readonly(source)
    try:
        tables = _tables(connection)
        if not tables:
            raise ConversionError("La base de datos no contiene tablas.")
        lines = [
            "-- Volcado SQL generado por AnyMorph",
            f"-- Origen: {source.name}",
            "PRAGMA foreign_keys=OFF;",
            "BEGIN TRANSACTION;",
        ]
        for table in tables:
            schema = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if schema and schema[0]:
                lines.append(f"{schema[0]};")
            columns, rows = _rows(connection, table)
            if columns:
                column_list = ", ".join(_quote(column) for column in columns)
                for row in rows:
                    values = ", ".join(_literal(value) for value in row)
                    lines.append(f"INSERT INTO {_quote(table)} ({column_list}) VALUES ({values});")
        lines.append("COMMIT;")
        destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return [destination]
    finally:
        connection.close()


def sqlite_backup(source: Path, destination: Path) -> list[Path]:
    origin = _connect_readonly(source)
    try:
        target = sqlite3.connect(destination)
        try:
            origin.backup(target)
        finally:
            target.close()
    finally:
        origin.close()
    return [destination]


def _csv_rows(source: Path) -> tuple[list[str], list[list[str]]]:
    text = _read_text_file(source)
    if extension_of(source) == ".tsv":
        sample = "\t".join(text.splitlines()[:20])
        dialect_delimiter = "\t"
    else:
        sample = "\n".join(text.splitlines()[:20])
        try:
            dialect_delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            dialect_delimiter = ","
    reader = csv.reader(io.StringIO(text), delimiter=dialect_delimiter)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        raise ConversionError("El archivo CSV/TSV está vacío.")
    header = [cell.strip() or f"columna_{index + 1}" for index, cell in enumerate(rows[0])]
    return header, rows[1:]


def _unique_headers(header: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result: list[str] = []
    for name in header:
        key = name.lower()
        if key in seen:
            seen[key] += 1
            result.append(f"{name}_{seen[key]}")
        else:
            seen[key] = 0
            result.append(name)
    return result


def _is_int(value: str) -> bool:
    try:
        int(value)
    except ValueError:
        return False
    return True


def _is_float(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def _infer_type(values: list[str]) -> str:
    present = [value for value in values if value.strip()]
    if not present:
        return "TEXT"
    if all(_is_int(value.strip()) for value in present):
        return "INTEGER"
    if all(_is_float(value.strip()) for value in present):
        return "REAL"
    return "TEXT"


def _convert_value(value: str, column_type: str):
    text = value.strip()
    if not text:
        return None
    if column_type == "INTEGER":
        return int(text)
    if column_type == "REAL":
        return float(text)
    return value


def csv_to_sqlite(source: Path, destination: Path) -> list[Path]:
    header, rows = _csv_rows(source)
    columns = _unique_headers(header)
    if len(rows) > _ROW_LIMIT:
        rows = rows[:_ROW_LIMIT]
    types = [
        _infer_type([row[index] for row in rows if index < len(row)])
        for index in range(len(columns))
    ]
    connection = sqlite3.connect(destination)
    try:
        existing = set(_tables(connection))
        table = _safe_table_name(source.stem)
        suffix = 2
        while table in existing:
            table = f"{_safe_table_name(source.stem)}_{suffix}"
            suffix += 1
        definition = ", ".join(
            f"{_quote(column)} {column_type}" for column, column_type in zip(columns, types)
        )
        connection.execute(f"CREATE TABLE {_quote(table)} ({definition})")
        placeholders = ", ".join("?" for _ in columns)
        payload = []
        for row in rows:
            padded = row + [""] * (len(columns) - len(row))
            payload.append(
                tuple(_convert_value(padded[index], types[index]) for index in range(len(columns)))
            )
        connection.executemany(f"INSERT INTO {_quote(table)} VALUES ({placeholders})", payload)
        connection.commit()
    except sqlite3.Error as exc:
        raise ConversionError(f"No se pudo crear la base de datos: {exc}") from exc
    finally:
        connection.close()
    return [destination]


def csv_to_json(source: Path, destination: Path) -> list[Path]:
    header, rows = _csv_rows(source)
    columns = _unique_headers(header)
    payload = [
        {columns[index]: (row[index] if index < len(row) else "") for index in range(len(columns))}
        for row in rows
    ]
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return [destination]


def csv_rewrite(source: Path, destination: Path) -> list[Path]:
    header, rows = _csv_rows(source)
    delimiter = "\t" if extension_of(destination) == ".tsv" else ","
    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter)
        writer.writerow(header)
        writer.writerows(rows)
    return [destination]


def json_to_csv(source: Path, destination: Path) -> list[Path]:
    try:
        data = json.loads(_read_text_file(source))
    except json.JSONDecodeError as exc:
        raise ConversionError(f"El JSON no es válido: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise ConversionError(
            "Solo se pueden convertir a CSV los JSON que contienen una lista de objetos o de listas."
        )
    if isinstance(data[0], dict):
        columns: list[str] = []
        for item in data:
            if isinstance(item, dict):
                for key in item:
                    if key not in columns:
                        columns.append(key)
        rows = [[item.get(column, "") for column in columns] for item in data if isinstance(item, dict)]
    elif isinstance(data[0], list):
        columns = [f"columna_{index + 1}" for index in range(max(len(row) for row in data))]
        rows = [list(row) for row in data]
    else:
        raise ConversionError("El JSON debe contener objetos o listas para convertirse a CSV.")

    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)
    return [destination]


def sql_to_sqlite(source: Path, destination: Path) -> list[Path]:
    script = _read_text_file(source)
    connection = sqlite3.connect(destination)
    try:
        connection.executescript(script)
        connection.commit()
    except sqlite3.Error as exc:
        raise ConversionError(f"El volcado SQL no se pudo ejecutar: {exc}") from exc
    finally:
        connection.close()
    return [destination]


def register_all() -> None:
    """Registra las parejas de base de datos declaradas en la matriz."""
    for source in _SQLITE:
        for target in _SQLITE:
            if source != target:
                register_spec(source, target, sqlite_backup)
        register_spec(source, ".csv", sqlite_to_csv)
        register_spec(source, ".json", sqlite_to_json)
        register_spec(source, ".sql", sqlite_to_sql)

    for source in _CSV:
        for target in _SQLITE:
            register_spec(source, target, csv_to_sqlite)
        register_spec(source, ".json", csv_to_json)
        for target in _CSV:
            if source != target:
                register_spec(source, target, csv_rewrite)

    register_spec(".sql", ".sqlite", sql_to_sqlite)
