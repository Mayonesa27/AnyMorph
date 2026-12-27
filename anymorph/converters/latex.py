"""LaTeX a DOCX, texto, Markdown o HTML con Pandoc, que viaja en el paquete."""

from __future__ import annotations

import subprocess
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_spec

_FORMATS = {
    ".docx": "docx",
    ".txt": "plain",
    ".md": "gfm",
    ".html": "html5",
}


def convert_latex(source: Path, destination: Path) -> list[Path]:
    """Lee el .tex con Pandoc y escribe el formato pedido."""
    from .. import tools

    exe = tools.pandoc()
    if exe is None:
        raise ConversionError(
            "Falta Pandoc dentro del ejecutable. Reinstala AnyMorph."
        )
    target = extension_of(destination)
    output = _FORMATS.get(target)
    if output is None:
        raise ConversionError(f"Destino no soportado para LaTeX: {target}")

    command = [
        str(exe),
        "--from", "latex",
        "--to", output,
        "--output", str(destination.resolve()),
        str(source.resolve()),
    ]
    if target == ".html":
        command.insert(1, "--standalone")
    try:
        process = subprocess.run(
            command, capture_output=True, text=True, timeout=300,
            cwd=str(source.resolve().parent),
        )
    except subprocess.TimeoutExpired as exc:
        raise ConversionError("Pandoc tardó demasiado con este archivo.") from exc
    if process.returncode != 0 or not destination.exists():
        detail = (process.stderr or process.stdout).strip().splitlines()
        raise ConversionError(
            "Pandoc no pudo leer el LaTeX: "
            + (detail[-1] if detail else "error desconocido")
        )
    return [destination]


def register_all() -> None:
    """Registra LaTeX con Pandoc."""
    from .. import compat

    for spec in compat.routes_for(".tex"):
        register_spec(".tex", spec.target, convert_latex)
