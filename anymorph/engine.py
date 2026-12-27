"""Planificación y ejecución de conversiones."""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

from . import catalog, converters, sniff
from .paths import extension_of, target_name, unique_destination

ProgressHook = Callable[[int, int, "Plan"], None]
ResultHook = Callable[["Outcome"], None]
CancelHook = Callable[[], bool]


@dataclass(frozen=True)
class Plan:
    """Conversión que se va a realizar."""

    source: Path
    target: str
    route: converters.Route
    family: str | None = None


@dataclass(frozen=True)
class Skipped:
    """Archivo que no se puede convertir y motivo."""

    source: Path
    reason: str


@dataclass
class Outcome:
    """Resultado de una conversión."""

    source: Path
    target: str
    outputs: list[Path] = field(default_factory=list)
    error: str | None = None
    duration: float = 0.0

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.outputs)


def plan_conversions(files: Sequence[str | Path], target: str) -> tuple[list[Plan], list[Skipped]]:
    """Separa los archivos convertibles de los que no lo son, con su motivo."""
    plans: list[Plan] = []
    skipped: list[Skipped] = []
    for item in files:
        path = Path(item)
        extension = extension_of(path)
        if not extension:
            skipped.append(Skipped(path, "El archivo no tiene extensión."))
            continue
        if not catalog.is_known(path):
            skipped.append(Skipped(path, f"Tipo de archivo no reconocido ({extension})."))
            continue
        if not path.is_file():
            skipped.append(Skipped(path, "El archivo no existe o no es accesible."))
            continue
        mismatch = sniff.mismatch_reason(path, extension)
        if mismatch:
            skipped.append(Skipped(path, mismatch))
            continue
        route = converters.resolve(extension, target)
        if isinstance(route, converters.Route):
            plans.append(Plan(path, target, route, catalog.family_of(path)))
        elif isinstance(route, converters.Unavailable):
            skipped.append(Skipped(path, route.reason))
        elif target:
            skipped.append(Skipped(path, f"No se admite «{extension} → {target}»."))
        else:
            skipped.append(Skipped(path, "No hay formato de salida seleccionado."))
    return plans, skipped


def destination_name(source: str | Path, target: str) -> str:
    """Nombre del archivo de salida esperado."""
    return target_name(source, target)


def _destination_directory(source: Path, output_dir: Path | None) -> Path:
    return Path(output_dir) if output_dir else source.parent


def run(
    plans: Sequence[Plan],
    output_dir: Path | None,
    overwrite: bool = False,
    *,
    on_start: ProgressHook | None = None,
    on_done: ResultHook | None = None,
    should_cancel: CancelHook | None = None,
) -> list[Outcome]:
    """Ejecuta las conversiones y devuelve un resultado por archivo.

    Cada conversión se escribe en una carpeta temporal dentro del destino y solo
    se mueve a su ubicación definitiva si termina correctamente, de modo que un
    fallo nunca deja archivos a medias. Si se cancela, los archivos restantes no
    se procesan.
    """
    outcomes: list[Outcome] = []
    used_names: set[str] = set()

    for index, plan in enumerate(plans, start=1):
        if should_cancel is not None and should_cancel():
            break
        if on_start is not None:
            on_start(index, len(plans), plan)

        started = time.perf_counter()
        outcome = Outcome(plan.source, plan.target)
        directory = _destination_directory(plan.source, output_dir)

        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            outcome.error = f"No se pudo preparar la carpeta de destino: {exc}"
            outcome.duration = time.perf_counter() - started
            outcomes.append(outcome)
            if on_done is not None:
                on_done(outcome)
            continue

        staging = Path(tempfile.mkdtemp(prefix=".anymorph-", dir=str(directory)))
        try:
            staged_path = staging / destination_name(plan.source, plan.target)
            produced = plan.route.handler(plan.source, staged_path)
            if not produced:
                produced = [staged_path]
            existing = [item for item in produced if item.exists()]
            if not existing:
                raise converters.ConversionError("La conversión no generó ningún archivo.")

            for item in existing:
                if overwrite:
                    final = directory / item.name
                    if final.exists() and final.resolve() == plan.source.resolve():
                        raise converters.ConversionError(
                            "El resultado sustituiría al archivo original. Elige otra carpeta de destino."
                        )
                else:
                    final = unique_destination(directory, item.name, used_names)
                used_names.add(final.name.lower())
                os.replace(str(item), str(final))
                outcome.outputs.append(final)
        except converters.ConversionError as exc:
            outcome.error = str(exc)
        except Exception as exc:  # noqa: BLE001 - se informa al usuario, nunca se silencia
            outcome.error = f"Error inesperado: {exc}"
        finally:
            shutil.rmtree(staging, ignore_errors=True)

        outcome.duration = time.perf_counter() - started
        outcomes.append(outcome)
        if on_done is not None:
            on_done(outcome)

    return outcomes


def summarize(outcomes: Iterable[Outcome]) -> tuple[int, int]:
    """Cuenta (correctos, fallidos)."""
    ok = failed = 0
    for outcome in outcomes:
        if outcome.ok:
            ok += 1
        else:
            failed += 1
    return ok, failed
