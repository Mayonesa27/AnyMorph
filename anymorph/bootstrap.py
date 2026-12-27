"""Comprobación e instalación de dependencias al arrancar."""

from __future__ import annotations

import importlib.util
import subprocess
import sys

# (módulo importable, paquete de pip)
REQUIRED: tuple[tuple[str, str], ...] = (
    ("PyQt6", "PyQt6"),
    ("PIL", "Pillow"),
)
RECOMMENDED: tuple[tuple[str, str], ...] = (("docx", "python-docx"),)
OPTIONAL: tuple[tuple[str, str], ...] = (("pypdf", "pypdf"),)


def _missing(packages: tuple[tuple[str, str], ...]) -> list[str]:
    absent: list[str] = []
    for module, package in packages:
        try:
            available = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            available = False
        if not available:
            absent.append(package)
    return absent


def ensure_dependencies() -> bool:
    """Instala lo imprescindible si falta. Devuelve False si no se puede arrancar."""
    absent = _missing(REQUIRED + RECOMMENDED)
    if not absent:
        _report_optional()
        return True

    print("AnyMorph: faltan dependencias:", ", ".join(absent))
    print("Instalando con pip…")
    for package in absent:
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", package]
            )
        except (subprocess.CalledProcessError, OSError) as exc:
            print(f"No se pudo instalar {package}: {exc}")
            print("Instálalas manualmente con:")
            print("  " + sys.executable + " -m pip install " + " ".join(absent))
            return False

    remaining = _missing(REQUIRED)
    if remaining:
        print("Siguen faltando dependencias imprescindibles:", ", ".join(remaining))
        print("  " + sys.executable + " -m pip install " + " ".join(remaining))
        return False

    print("Dependencias instaladas correctamente.")
    _report_optional()
    return True


def _report_optional() -> None:
    absent = _missing(OPTIONAL)
    if absent:
        print(
            "Aviso: sin el paquete opcional "
            + ", ".join(absent)
            + " la extracción de texto de PDF usa el lector de Qt. "
            + f"Puedes instalarlo con: pip install {' '.join(absent)}."
        )
