"""Registro de conversiones disponibles.

El registro solo guarda lo que la aplicación puede hacer de verdad. La matriz
direccional vive en :mod:`anymorph.compat`: allí cada formato declara sus
destinos, su motor y su aviso. Aquí se resuelve cada pareja contra el equipo:

* Si el motor está listo, la pareja es una :class:`Route` con nivel y aviso.
* Si falta una biblioteca o un programa externo, es una :class:`Unavailable`
  con el motivo, para que la lista lo explique en lugar de fallar.
* Si la pareja no está en la matriz, no existe: nunca se inventa.

La primera declaración de un par gana: los módulos registran primero las
conversiones específicas y después las genéricas.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import compat

Handler = Callable[[Path, Path], list[Path]]


class ConversionError(Exception):
    """Error controlado durante una conversión, con mensaje para el usuario."""


@dataclass(frozen=True)
class Route:
    """Conversión disponible."""

    handler: Handler
    description: str = ""
    spec: compat.RouteSpec | None = None

    @property
    def level(self) -> str:
        return self.spec.level if self.spec else ""

    @property
    def kind(self) -> str:
        return self.spec.kind if self.spec else ""

    @property
    def note(self) -> str:
        return self.spec.note if self.spec else ""

    @property
    def engine(self) -> str:
        return self.spec.engine_label if self.spec else ""


@dataclass(frozen=True)
class Unavailable:
    """Conversión declarada pero no realizable en este entorno."""

    reason: str
    spec: compat.RouteSpec | None = None


_registry: dict[tuple[str, str], Route | Unavailable] = {}
_built = False


def register(
    source: str,
    target: str,
    handler: Handler | None = None,
    *,
    description: str = "",
    reason: str = "",
) -> None:
    """Registra una conversión fuera de la matriz (uso interno y pruebas)."""
    key = (source.lower(), target.lower())
    if handler is not None:
        _registry.setdefault(key, Route(handler, description))
    else:
        _registry.setdefault(key, Unavailable(reason or "Conversión no disponible"))


def register_spec(source: str, target: str, handler: Handler) -> bool:
    """Registra una pareja siguiendo la matriz direccional de :mod:`compat`.

    Devuelve True si la conversión queda disponible. Si el motor no está listo,
    deja el motivo para la interfaz.
    """
    spec = compat.route_spec(source, target)
    if spec is None:
        return False
    key = (source.lower(), target.lower())
    ready, reason = compat.engine_ready(spec.engine)
    if not ready:
        _registry.setdefault(key, Unavailable(reason, spec))
        return False
    _registry.setdefault(
        key,
        Route(handler, f"{spec.kind} · {spec.engine_label}", spec),
    )
    return True


def register_missing(source: str, target: str, reason: str) -> None:
    """Marca una pareja de la matriz como no disponible con un motivo propio."""
    spec = compat.route_spec(source, target)
    if spec is None:
        return
    _registry.setdefault((source.lower(), target.lower()), Unavailable(reason, spec))


def build() -> None:
    """Construye el registro una sola vez."""
    global _built
    if _built:
        return
    _built = True
    from . import (
        archives, audio, dataformats, databases, images, latex, presentations,
        spreadsheets, textdocs, vector, video,
    )

    for module in (
        images, latex, textdocs, spreadsheets, presentations, dataformats, archives,
        databases, vector, audio, video,
    ):
        module.register_all()


def resolve(source: str, target: str) -> Route | Unavailable | None:
    """Resuelve un par origen/destino. ``None`` si no está declarado."""
    build()
    return _registry.get((source.lower(), target.lower()))


def targets_for(source: str) -> list[str]:
    """Extensiones destino realmente disponibles para una extensión origen."""
    build()
    src = source.lower()
    return sorted(
        target
        for (origin, target), route in _registry.items()
        if origin == src and isinstance(route, Route)
    )


def reason_for_source(source: str) -> str:
    """Primer motivo declarado para una fuente sin conversiones disponibles."""
    build()
    src = source.lower()
    for (origin, _target), route in _registry.items():
        if origin == src and isinstance(route, Unavailable):
            return route.reason
    declared = compat.not_convertible_reason(src)
    if declared:
        return declared
    return "No hay conversiones disponibles para este tipo de archivo."


def route_for(source: str, target: str) -> Route | Unavailable | None:
    """Igual que :func:`resolve`, con nombre más descriptivo."""
    return resolve(source, target)
