"""Conversión de audio mediante PyAV (FFmpeg)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_spec


def _av():
    """Importa PyAV solo cuando hace falta, con un error legible si falta."""
    try:
        import av
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError(
            "Requiere PyAV (FFmpeg para Python) para convertir audio y vídeo. "
            "Instálalo con: pip install av"
        ) from exc
    return av


@dataclass(frozen=True)
class AudioTarget:
    """Cómo se escribe una salida de audio."""

    muxer: str
    codec: str
    sample_format: str
    rate: int | None = None
    layout: str | None = None
    bit_rate: int | None = None


AUDIO_TARGETS: dict[str, AudioTarget] = {
    ".mp3": AudioTarget("mp3", "libmp3lame", "s16p", 44100, "stereo", 192000),
    ".wav": AudioTarget("wav", "pcm_s16le", "s16"),
    ".flac": AudioTarget("flac", "flac", "s16"),
    ".ogg": AudioTarget("ogg", "libvorbis", "fltp", 44100, "stereo"),
    ".opus": AudioTarget("opus", "libopus", "s16", 48000, "stereo", 96000),
    ".m4a": AudioTarget("ipod", "aac", "fltp", 44100, "stereo", 128000),
    ".aac": AudioTarget("adts", "aac", "fltp", 44100, "stereo", 128000),
    ".wma": AudioTarget("asf", "wmav2", "fltp", 44100, "stereo", 128000),
    ".aiff": AudioTarget("aiff", "pcm_s16be", "s16"),
    ".ac3": AudioTarget("ac3", "ac3", "fltp", 48000, "stereo", 192000),
    ".mka": AudioTarget("matroska", "aac", "fltp", 44100, "stereo", 128000),
    ".amr": AudioTarget("amr", "amr_nb", "s16", 8000, "mono", 12200),
}


class AudioEncoder:
    """Codifica fotogramas de audio de un contenedor de salida."""

    def __init__(
        self,
        container,
        target: AudioTarget,
        source_rate: int | None,
        source_channels: int | None,
    ) -> None:
        av = _av()
        rate = target.rate or source_rate or 44100
        layout = target.layout or ("stereo" if (source_channels or 1) >= 2 else "mono")
        self._container = container
        self.stream = container.add_stream(target.codec, rate=rate)
        self.stream.layout = layout
        self.stream.format = target.sample_format
        if target.bit_rate:
            self.stream.bit_rate = target.bit_rate
        self._resampler = av.AudioResampler(
            format=target.sample_format, layout=layout, rate=rate
        )

    def _encode(self, frame) -> None:
        frame.pts = None
        for packet in self.stream.encode(frame):
            self._container.mux(packet)

    def feed(self, frame) -> None:
        """Acepta un fotograma decodificado y lo remuestrea si hace falta."""
        frame.pts = None
        for resampled in self._resampler.resample(frame):
            self._encode(resampled)

    def finish(self) -> None:
        """Vacía el remuestreador y el codificador al terminar."""
        for resampled in self._resampler.resample(None):
            self._encode(resampled)
        for packet in self.stream.encode(None):
            self._container.mux(packet)


def convert_audio(source: Path, destination: Path) -> list[Path]:
    """Convierte la primera pista de audio de *source* al formato de *destination*.

    Sirve tanto para archivos de audio como para sacar el sonido de un vídeo.
    """
    av = _av()
    target_extension = extension_of(destination)
    target = AUDIO_TARGETS.get(target_extension)
    if target is None:
        raise ConversionError(f"Formato de audio de destino no soportado: {target_extension}")

    try:
        with av.open(str(source)) as incoming:
            stream = next((item for item in incoming.streams if item.type == "audio"), None)
            if stream is None:
                raise ConversionError("El archivo no tiene pista de audio.")
            outgoing = av.open(str(destination), "w", format=target.muxer)
            try:
                encoder = AudioEncoder(
                    outgoing,
                    target,
                    stream.codec_context.sample_rate,
                    stream.codec_context.channels,
                )
                for packet in incoming.demux(stream):
                    for frame in packet.decode():
                        encoder.feed(frame)
                encoder.finish()
            finally:
                outgoing.close()
    except ConversionError:
        raise
    except Exception as exc:  # noqa: BLE001 - PyAV lanza sus propias excepciones
        raise ConversionError(f"No se pudo convertir el audio: {exc}") from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El audio convertido quedó vacío.")
    return [destination]


def register_all() -> None:
    """Registra las parejas de audio de la matriz que PyAV puede hacer aquí."""
    from .. import compat

    for fmt in compat.FORMATS:
        if fmt.category != "Audio":
            continue
        for spec in compat.routes_for(fmt.extension):
            if spec.engine == "pyav":
                register_spec(fmt.extension, spec.target, convert_audio)
