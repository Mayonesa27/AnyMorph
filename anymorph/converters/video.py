"""Conversión de vídeo y GIF mediante PyAV (FFmpeg) y Pillow."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from ..paths import extension_of
from . import ConversionError, register_spec
from .audio import AUDIO_TARGETS, AudioEncoder, AudioTarget, _av, convert_audio

_MP2 = AudioTarget("mpeg", "mp2", "s16", 44100, "stereo", 128000)


@dataclass(frozen=True)
class VideoTarget:
    """Cómo se escribe una salida de vídeo."""

    muxer: str
    codec: str
    pixel_format: str = "yuv420p"
    audio: AudioTarget | None = None


VIDEO_TARGETS: dict[str, VideoTarget] = {
    ".mp4": VideoTarget("mp4", "libx264", "yuv420p", AUDIO_TARGETS[".m4a"]),
    ".m4v": VideoTarget("mp4", "libx264", "yuv420p", AUDIO_TARGETS[".m4a"]),
    ".mov": VideoTarget("mov", "libx264", "yuv420p", AUDIO_TARGETS[".m4a"]),
    ".mkv": VideoTarget("matroska", "libx264", "yuv420p", AUDIO_TARGETS[".m4a"]),
    ".webm": VideoTarget("webm", "libvpx", "yuv420p", AUDIO_TARGETS[".ogg"]),
    ".avi": VideoTarget("avi", "mpeg4", "yuv420p", AUDIO_TARGETS[".mp3"]),
    ".flv": VideoTarget("flv", "flv", "yuv420p", AUDIO_TARGETS[".m4a"]),
    ".wmv": VideoTarget("asf", "wmv2", "yuv420p", AUDIO_TARGETS[".wma"]),
    ".mpg": VideoTarget("mpeg", "mpeg2video", "yuv420p", _MP2),
    ".mpeg": VideoTarget("mpeg", "mpeg2video", "yuv420p", _MP2),
    ".3gp": VideoTarget("3gp", "mpeg4", "yuv420p", AUDIO_TARGETS[".m4a"]),
}


def _even(value: int) -> int:
    """Los codificadores con YUV 4:2:0 piden ancho y alto pares."""
    return max(2, value - (value % 2))


def _video_options(stream, codec: str) -> None:
    if codec == "libx264":
        stream.options = {"preset": "veryfast", "crf": "26"}
    elif codec == "libvpx":
        stream.options = {"deadline": "realtime", "cpu-used": "8", "b:v": "1000000"}


def _frame_rate(stream) -> Fraction:
    rate = stream.average_rate or stream.guessed_rate or Fraction(25)
    if not rate or rate <= 0:
        rate = Fraction(25)
    return Fraction(rate)


def _convert_video(source: Path, destination: Path) -> list[Path]:
    """Recodifica vídeo (y su audio si lo tiene) al formato de *destination*."""
    av = _av()
    target_extension = extension_of(destination)
    target = VIDEO_TARGETS.get(target_extension)
    if target is None:
        raise ConversionError(f"Formato de vídeo de destino no soportado: {target_extension}")

    try:
        with av.open(str(source)) as incoming:
            video_stream = next(
                (item for item in incoming.streams if item.type == "video"), None
            )
            if video_stream is None:
                raise ConversionError("El archivo no tiene pista de vídeo.")
            audio_stream = next(
                (item for item in incoming.streams if item.type == "audio"), None
            )

            outgoing = av.open(str(destination), "w", format=target.muxer)
            try:
                rate = _frame_rate(video_stream)
                out_video = outgoing.add_stream(target.codec, rate=rate)
                out_video.width = _even(video_stream.codec_context.width)
                out_video.height = _even(video_stream.codec_context.height)
                out_video.pix_fmt = target.pixel_format
                _video_options(out_video, target.codec)
                time_base = Fraction(rate.denominator, rate.numerator)

                audio_encoder = None
                if audio_stream is not None and target.audio is not None:
                    audio_encoder = AudioEncoder(
                        outgoing,
                        target.audio,
                        audio_stream.codec_context.sample_rate,
                        audio_stream.codec_context.channels,
                    )

                streams = [video_stream]
                if audio_encoder is not None:
                    streams.append(audio_stream)

                index = 0
                for packet in incoming.demux(*streams):
                    if packet.stream.index == video_stream.index:
                        for frame in packet.decode():
                            frame = frame.reformat(
                                format=target.pixel_format,
                                width=out_video.width,
                                height=out_video.height,
                            )
                            frame.pts = index
                            index += 1
                            frame.time_base = time_base
                            frame.pict_type = 0
                            for encoded in out_video.encode(frame):
                                outgoing.mux(encoded)
                    elif audio_encoder is not None and packet.stream.index == audio_stream.index:
                        for frame in packet.decode():
                            audio_encoder.feed(frame)

                for encoded in out_video.encode(None):
                    outgoing.mux(encoded)
                if audio_encoder is not None:
                    audio_encoder.finish()
            finally:
                outgoing.close()
    except ConversionError:
        raise
    except Exception as exc:  # noqa: BLE001 - PyAV lanza sus propias excepciones
        raise ConversionError(f"No se pudo convertir el vídeo: {exc}") from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El vídeo convertido quedó vacío.")
    return [destination]


def _convert_to_gif(source: Path, destination: Path) -> list[Path]:
    """Saca un GIF animado del vídeo: sin audio, hasta 12 fps y 480 px de ancho."""
    av = _av()
    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere Pillow (pip install Pillow).") from exc

    max_width = 480
    max_fps = 12.0
    max_frames = 240
    frames: list[Image.Image] = []
    try:
        with av.open(str(source)) as incoming:
            video_stream = next(
                (item for item in incoming.streams if item.type == "video"), None
            )
            if video_stream is None:
                raise ConversionError("El archivo no tiene pista de vídeo.")
            fps = float(_frame_rate(video_stream))
            step = max(1, int(round(fps / max_fps)))
            index = 0
            for frame in incoming.decode(video_stream):
                if index % step == 0:
                    image = frame.to_image().convert("RGB")
                    if image.width > max_width:
                        height = max(1, round(image.height * max_width / image.width))
                        image = image.resize((max_width, height), Image.LANCZOS)
                    frames.append(
                        image.convert("P", palette=Image.Palette.ADAPTIVE, colors=256)
                    )
                    if len(frames) >= max_frames:
                        break
                index += 1
    except ConversionError:
        raise
    except Exception as exc:  # noqa: BLE001 - PyAV lanza sus propias excepciones
        raise ConversionError(f"No se pudo leer el vídeo: {exc}") from exc

    if not frames:
        raise ConversionError("El vídeo no contiene fotogramas legibles.")

    output_fps = min(max_fps, fps / step)
    duration = max(20, int(round(1000.0 / max(1.0, output_fps))))
    try:
        if len(frames) == 1:
            frames[0].save(destination, format="GIF")
        else:
            frames[0].save(
                destination,
                save_all=True,
                append_images=frames[1:],
                duration=duration,
                loop=0,
                optimize=False,
            )
    except Exception as exc:  # noqa: BLE001 - Pillow lanza sus propias excepciones
        raise ConversionError(f"No se pudo crear el GIF: {exc}") from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El GIF convertido quedó vacío.")
    return [destination]


def _convert_gif_to_video(source: Path, destination: Path) -> list[Path]:
    """Pasa un GIF (animado o no) a vídeo sin pista de audio."""
    av = _av()
    target_extension = extension_of(destination)
    target = VIDEO_TARGETS.get(target_extension)
    if target is None:
        raise ConversionError(f"Formato de vídeo de destino no soportado: {target_extension}")
    try:
        from PIL import Image, ImageSequence
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere Pillow (pip install Pillow).") from exc

    try:
        frames: list[Image.Image] = []
        durations: list[int] = []
        with Image.open(source) as image:
            for frame in ImageSequence.Iterator(image):
                frames.append(frame.convert("RGB"))
                durations.append(int(frame.info.get("duration", image.info.get("duration", 100)) or 100))
                if len(frames) >= 2000:
                    break
    except Exception as exc:  # noqa: BLE001 - Pillow lanza sus propias excepciones
        raise ConversionError(f"No se pudo leer el GIF: {exc}") from exc

    if not frames:
        raise ConversionError("El GIF no contiene fotogramas legibles.")

    average = sum(durations) / len(durations)
    fps = max(1, min(60, int(round(1000.0 / max(20.0, average)))))
    width = _even(frames[0].width)
    height = _even(frames[0].height)
    time_base = Fraction(1, fps)

    try:
        outgoing = av.open(str(destination), "w", format=target.muxer)
        try:
            stream = outgoing.add_stream(target.codec, rate=fps)
            stream.width = width
            stream.height = height
            stream.pix_fmt = target.pixel_format
            _video_options(stream, target.codec)
            for index, image in enumerate(frames):
                if image.size != (width, height):
                    image = image.resize((width, height), Image.LANCZOS)
                frame = av.VideoFrame.from_image(image)
                frame = frame.reformat(
                    format=target.pixel_format, width=width, height=height
                )
                frame.pts = index
                frame.time_base = time_base
                frame.pict_type = 0
                for packet in stream.encode(frame):
                    outgoing.mux(packet)
            for packet in stream.encode(None):
                outgoing.mux(packet)
        finally:
            outgoing.close()
    except ConversionError:
        raise
    except Exception as exc:  # noqa: BLE001 - PyAV lanza sus propias excepciones
        raise ConversionError(f"No se pudo crear el vídeo: {exc}") from exc

    if not destination.exists() or destination.stat().st_size == 0:
        raise ConversionError("El vídeo convertido quedó vacío.")
    return [destination]


def register_all() -> None:
    """Registra las parejas de vídeo, extracción de audio y GIF de la matriz."""
    from .. import compat

    for fmt in compat.FORMATS:
        if fmt.category != "Video":
            continue
        for spec in compat.routes_for(fmt.extension):
            if spec.engine != "pyav":
                continue
            target_spec = compat.format_spec(spec.target)
            if spec.target == ".gif":
                register_spec(fmt.extension, spec.target, _convert_to_gif)
            elif target_spec is not None and target_spec.category == "Audio":
                register_spec(fmt.extension, spec.target, convert_audio)
            else:
                register_spec(fmt.extension, spec.target, _convert_video)

    for spec in compat.routes_for(".gif"):
        if spec.engine == "pyav":
            register_spec(".gif", spec.target, _convert_gif_to_video)
