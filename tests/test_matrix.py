"""Matriz completa: cada formato de entrada contra cada salida declarada.

Genera una muestra de cada extensión conocida, ejecuta todas las conversiones
que la aplicación ofrece y comprueba que el resultado se abre de verdad.
"""

from __future__ import annotations

import bz2
import gzip
import io
import json
import lzma
import math
import shutil
import sqlite3
import struct
import sys
import tarfile
import tempfile
import unittest
import wave
import zipfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from anymorph import catalog, converters, engine  # noqa: E402
from anymorph.paths import extension_of  # noqa: E402

TEXT = "# Titulo\n\nParrafo con **negrita** y `codigo`.\n\n- uno\n- dos\n"

# Formatos sin conversión disponible en este equipo: no se les exige muestra.
SIN_MUESTRA = (".doc", ".mobi", ".djvu", ".rar", ".xlsb", ".ppt", ".iso", ".cab", ".eps", ".emf", ".wmf", ".tex", ".zst", ".tar.zst")


def _archive(path: Path, extension: str) -> None:
    if extension == ".zip":
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("uno.txt", "primero")
    elif extension in (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz"):
        mode = {
            ".tar": "w", ".tar.gz": "w:gz", ".tgz": "w:gz", ".tar.bz2": "w:bz2",
            ".tbz2": "w:bz2", ".tar.xz": "w:xz", ".txz": "w:xz",
        }[extension]
        with tarfile.open(path, mode) as archive:
            payload = b"primero"
            info = tarfile.TarInfo("uno.txt")
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
    elif extension == ".7z":
        import py7zr

        with py7zr.SevenZipFile(path, "w") as archive:
            archive.writestr("uno.txt", "primero")
    elif extension == ".gz":
        path.write_bytes(gzip.compress(b"contenido de prueba"))
    elif extension == ".bz2":
        path.write_bytes(bz2.compress(b"contenido de prueba"))
    elif extension == ".xz":
        path.write_bytes(lzma.compress(b"contenido de prueba"))


def _document(path: Path, extension: str) -> bool:
    from anymorph.converters import textdocs

    if extension == ".pdf":
        origin = path.with_name("origen.txt")
        origin.write_text(TEXT, encoding="utf-8")
        textdocs.text_to_pdf(origin, path)
    elif extension == ".docx":
        import docx

        document = docx.Document()
        document.add_heading("Titulo", level=1)
        document.add_paragraph("Parrafo de prueba")
        document.save(str(path))
    elif extension == ".odt":
        textdocs.text_string_to_odt(TEXT, path)
    elif extension == ".epub":
        container = (
            '<?xml version="1.0"?><container><rootfiles>'
            '<rootfile full-path="OEBPS/content.opf"/></rootfiles></container>'
        )
        package = (
            '<?xml version="1.0"?><package><manifest>'
            '<item id="c1" href="cap1.xhtml"/></manifest><spine>'
            '<itemref idref="c1"/></spine></package>'
        )
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("mimetype", "application/epub+zip")
            archive.writestr("META-INF/container.xml", container)
            archive.writestr("OEBPS/content.opf", package)
            archive.writestr("OEBPS/cap1.xhtml", "<html><body><h1>Capitulo uno</h1></body></html>")
    elif extension in (".pptx", ".ppsx"):
        from pptx import Presentation

        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = "Diapositiva de prueba"
        slide.placeholders[1].text = "Hola mundo"
        deck.save(str(path))
    elif extension == ".odp":
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("mimetype", "application/vnd.oasis.opendocument.presentation")
            archive.writestr(
                "content.xml",
                '<?xml version="1.0"?><office:document-content '
                'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
                'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
                "<office:body><office:presentation><draw:page>"
                "<text:p>Titulo ODP</text:p><text:p>Segundo texto</text:p>"
                "</draw:page></office:presentation></office:body></office:document-content>",
            )
    elif extension == ".svg":
        path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40">'
            '<rect width="80" height="40" fill="#0b8f72"/></svg>',
            encoding="utf-8",
        )
    elif extension == ".rtf":
        path.write_text(r"{\rtf1\ansi\deff0{\fonttbl{\f0 Segoe UI;}}Texto de prueba\par }", encoding="utf-8")
    elif extension == ".html":
        path.write_text(
            "<html><head><title>Guia</title></head><body><h1>Titulo</h1>"
            "<p>Hola <strong>mundo</strong>.</p><ul><li>uno</li></ul></body></html>",
            encoding="utf-8",
        )
    else:
        return False
    return True


def _data(path: Path, extension: str) -> bool:
    if extension == ".xls":
        try:
            import xlwt
        except ImportError:
            return False
        book = xlwt.Workbook()
        sheet = book.add_sheet("Datos")
        for row_index, row in enumerate([["id", "nombre"], [1, "Ana"]]):
            for column, value in enumerate(row):
                sheet.write(row_index, column, value)
        book.save(str(path))
    elif extension == ".csv":
        path.write_text("id;nombre;total\n1;Ana;10.5\n2;Luis;7\n", encoding="utf-8")
    elif extension == ".tsv":
        path.write_text("id\tnombre\n1\tAna\n", encoding="utf-8")
    elif extension == ".json":
        path.write_text(json.dumps([{"a": 1, "b": "x"}]), encoding="utf-8")
    elif extension == ".ndjson":
        path.write_text('{"a": 1, "b": "x"}\n{"a": 2, "b": "y"}\n', encoding="utf-8")
    elif extension in (".yaml", ".yml"):
        path.write_text("tabla:\n  a: 1\n  b: x\n", encoding="utf-8")
    elif extension == ".toml":
        path.write_text('[tabla]\na = 1\nb = "x"\n', encoding="utf-8")
    elif extension == ".ini":
        path.write_text("[seccion]\nclave=valor\nnumero=2\n", encoding="utf-8")
    elif extension == ".properties":
        path.write_text("clave=valor\nnumero=2\n", encoding="utf-8")
    elif extension == ".xml":
        path.write_text(
            '<?xml version="1.0" encoding="utf-8"?><raiz><fila><a>1</a><b>x</b></fila></raiz>',
            encoding="utf-8",
        )
    elif extension == ".xhtml":
        path.write_text(
            '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml">'
            '<body><h1>Titulo</h1></body></html>',
            encoding="utf-8",
        )
    elif extension in (".xlsx", ".ods"):
        from anymorph.converters import spreadsheets

        sheets = [("Hoja1", [["id", "nombre"], ["1", "Ana"], ["2", "Luis"]])]
        if extension == ".xlsx":
            spreadsheets._write_xlsx(path, sheets)
        else:
            spreadsheets._write_ods(path, sheets)
    elif extension == ".tex":
        path.write_text("\\documentclass{article}\n\\begin{document}\nHola\n\\end{document}\n", encoding="utf-8")
    elif extension == ".sql":
        path.write_text("CREATE TABLE t (id INTEGER);\nINSERT INTO t VALUES (1);\n", encoding="utf-8")
    elif extension in (".db", ".sqlite", ".sqlite3"):
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE t (id INTEGER, nombre TEXT)")
        connection.execute("INSERT INTO t VALUES (1, 'Ana')")
        connection.commit()
        connection.close()
    else:
        return False
    return True


def _write_tone(path: Path, seconds: float = 0.4, rate: int = 44100) -> None:
    """WAV estéreo con un tono, hecho con la biblioteca estándar."""
    frames = bytearray()
    for index in range(int(seconds * rate)):
        value = int(12000 * math.sin(2 * math.pi * 440 * index / rate))
        frames += struct.pack("<hh", value, value)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))


def _audio_sample(path: Path, extension: str, directory: Path) -> Path | None:
    base = directory / "base_tono.wav"
    if not base.exists():
        _write_tone(base)
    if extension == ".wav":
        shutil.copyfile(base, path)
        return path
    route = converters.resolve(".wav", extension)
    if not isinstance(route, converters.Route):
        return None
    route.handler(base, path)
    return path


def _video_sample(path: Path, extension: str, directory: Path) -> Path | None:
    """Vídeo pequeño con imagen y sonido para probar todas las salidas."""
    base = directory / "base_video.mp4"
    if not base.exists():
        import av
        from PIL import Image

        tone = directory / "base_video.wav"
        if not tone.exists():
            _write_tone(tone, seconds=0.6)
        outgoing = av.open(str(base), "w", format="mp4")
        try:
            video = outgoing.add_stream("libx264", rate=10)
            video.width = 64
            video.height = 48
            video.pix_fmt = "yuv420p"
            video.options = {"preset": "ultrafast", "crf": "30"}
            audio = outgoing.add_stream("aac", rate=44100)
            audio.layout = "stereo"
            audio.format = "fltp"
            audio.bit_rate = 128000
            resampler = av.AudioResampler(format="fltp", layout="stereo", rate=44100)
            with av.open(str(tone)) as incoming:
                for frame in incoming.decode(audio=0):
                    frame.pts = None
                    for resampled in resampler.resample(frame):
                        resampled.pts = None
                        for packet in audio.encode(resampled):
                            outgoing.mux(packet)
            for resampled in resampler.resample(None):
                resampled.pts = None
                for packet in audio.encode(resampled):
                    outgoing.mux(packet)
            for packet in audio.encode(None):
                outgoing.mux(packet)
            for index in range(6):
                image = Image.new("RGB", (64, 48), ((index * 40) % 256, 30, 200))
                frame = av.VideoFrame.from_image(image).reformat(format="yuv420p")
                frame.pts = index
                frame.time_base = Fraction(1, 10)
                frame.pict_type = 0
                for packet in video.encode(frame):
                    outgoing.mux(packet)
            for packet in video.encode(None):
                outgoing.mux(packet)
        finally:
            outgoing.close()
    if extension == ".mp4":
        shutil.copyfile(base, path)
        return path
    route = converters.resolve(".mp4", extension)
    if not isinstance(route, converters.Route):
        return None
    route.handler(base, path)
    return path


def sample_for(directory: Path, extension: str) -> Path | None:
    """Crea un archivo válido de la extensión indicada, o None si no se puede."""
    from PIL import Image

    path = directory / f"muestra{extension}"
    if _document(path, extension) or _data(path, extension):
        return path
    if extension in catalog.extensions_for("Audio"):
        return _audio_sample(path, extension, directory)
    if extension in catalog.extensions_for("Video"):
        return _video_sample(path, extension, directory)
    if extension in (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz", ".gz", ".bz2", ".xz", ".7z"):
        _archive(path, extension)
        return path
    if extension in SIN_MUESTRA:
        return None
    if extension in catalog.extensions_for("Texto") or extension in catalog.extensions_for("Código"):
        path.write_text(TEXT, encoding="utf-8")
        return path
    if extension in catalog.extensions_for("Hoja de cálculo") or extension in catalog.extensions_for("Datos"):
        if _data(path, extension):
            return path
        return None
    try:
        Image.new("RGBA", (40, 30), (200, 40, 40, 255)).save(path)
    except Exception:
        try:
            Image.new("RGB", (40, 30), (200, 40, 40)).save(path)
        except Exception:
            return None
    return path


def _opens(path: Path) -> bool:
    from PIL import Image

    extension = extension_of(path)
    if path.stat().st_size == 0:
        return False
    if extension in catalog.extensions_for("Audio"):
        import av

        with av.open(str(path)) as container:
            if not container.streams.audio:
                return False
            return any(True for _ in container.decode(audio=0))
    if extension in catalog.extensions_for("Video"):
        import av

        with av.open(str(path)) as container:
            if not container.streams.video:
                return False
            return any(True for _ in container.decode(video=0))
    if extension == ".pdf":
        data = path.read_bytes()
        return data.startswith(b"%PDF") and b"%%EOF" in data[-1024:]
    if extension == ".docx":
        with zipfile.ZipFile(path) as archive:
            return "word/document.xml" in archive.namelist()
    if extension == ".odt":
        with zipfile.ZipFile(path) as archive:
            return "content.xml" in archive.namelist()
    if extension == ".rtf":
        return path.read_text(encoding="latin-1").lstrip().startswith("{\\rtf")
    if extension in (".html", ".htm"):
        markup = path.read_text(encoding="utf-8", errors="replace").lower()
        return "<html" in markup or "<body" in markup
    if extension == ".json":
        json.loads(path.read_text(encoding="utf-8-sig"))
        return True
    if extension == ".xml":
        import xml.etree.ElementTree as ET

        ET.fromstring(path.read_text(encoding="utf-8"))
        return True
    if extension == ".ndjson":
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        return bool(lines) and all(json.loads(line) is not None for line in lines)
    if extension in (".yaml", ".yml"):
        import yaml

        return yaml.safe_load(path.read_text(encoding="utf-8")) is not None
    if extension == ".toml":
        import tomllib

        return isinstance(tomllib.loads(path.read_text(encoding="utf-8")), dict)
    if extension == ".ini":
        import configparser

        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(path.read_text(encoding="utf-8"))
        return bool(parser.sections())
    if extension == ".properties":
        return "=" in path.read_text(encoding="utf-8")
    if extension == ".xlsx":
        import openpyxl

        workbook = openpyxl.load_workbook(str(path), read_only=True)
        try:
            return bool(workbook.sheetnames)
        finally:
            workbook.close()
    if extension == ".ods":
        with zipfile.ZipFile(path) as archive:
            return "content.xml" in archive.namelist()
    if extension == ".epub":
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            return "META-INF/container.xml" in names and any(
                name.endswith(('.xhtml', '.html')) for name in names
            )
    if extension == ".xhtml":
        return "<html" in path.read_text(encoding="utf-8", errors="replace").lower()
    if extension == ".tar.zst":
        import zstandard

        payload = zstandard.ZstdDecompressor().decompress(path.read_bytes())
        with tarfile.open(fileobj=io.BytesIO(payload)) as archive:
            return bool(archive.getmembers())
    if extension == ".zst":
        import zstandard

        return bool(zstandard.ZstdDecompressor().decompress(path.read_bytes()))
    if extension == ".sql":
        dump = path.read_text(encoding="utf-8").upper()
        return "CREATE" in dump or "INSERT" in dump
    if extension in (".sqlite", ".db", ".sqlite3"):
        connection = sqlite3.connect(path)
        try:
            connection.execute("SELECT name FROM sqlite_master").fetchall()
        finally:
            connection.close()
        return True
    if extension == ".zip":
        with zipfile.ZipFile(path) as archive:
            return archive.testzip() is None and bool(archive.namelist())
    if extension in (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz"):
        with tarfile.open(path) as archive:
            return bool(archive.getmembers())
    if extension == ".gz":
        return bool(gzip.decompress(path.read_bytes()))
    if extension == ".bz2":
        return bool(bz2.decompress(path.read_bytes()))
    if extension == ".xz":
        return bool(lzma.decompress(path.read_bytes()))
    if extension == ".7z":
        import py7zr

        with py7zr.SevenZipFile(str(path)) as archive:
            return bool(archive.getnames())
    if extension == ".svg":
        return "<svg" in path.read_text(encoding="utf-8", errors="replace").lower()
    if extension in catalog.extensions_for("Imagen"):
        with Image.open(path) as image:
            image.load()
        return True
    return bool(path.read_text(encoding="utf-8", errors="replace").strip())


class ConversionMatrixTests(unittest.TestCase):
    """Cada par declarado convierte y produce un archivo que se abre."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls._temporary.name)
        cls.samples = cls.root / "muestras"
        cls.samples.mkdir()
        cls.outputs = cls.root / "salida"
        cls.outputs.mkdir()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._temporary.cleanup()

    def test_every_declared_pair_produces_a_readable_file(self) -> None:
        failures: list[str] = []
        checked = 0
        for source_ext in catalog.all_extensions():
            if not converters.targets_for(source_ext):
                continue
            source = sample_for(self.samples, source_ext)
            if source is None:
                continue
            for target in converters.targets_for(source_ext):
                checked += 1
                plans, skipped = engine.plan_conversions([source], target)
                if not plans:
                    failures.append(f"{source_ext}→{target}: {skipped[0].reason if skipped else 'sin plan'}")
                    continue
                folder = self.outputs / f"{source_ext.strip('.')}_{target.strip('.').replace('.', '_')}"
                folder.mkdir(exist_ok=True)
                outcome = engine.run(plans, folder)[0]
                if not outcome.ok:
                    failures.append(f"{source_ext}→{target}: {outcome.error}")
                    continue
                if not all(_opens(item) for item in outcome.outputs):
                    failures.append(f"{source_ext}→{target}: el resultado no se abre")
        self.assertGreater(checked, 300)
        self.assertEqual(failures, [], "\n".join(failures[:20]))

    def test_pdf_to_docx_keeps_the_text(self) -> None:
        source = sample_for(self.samples, ".pdf")
        self.assertIsNotNone(source)
        plans, skipped = engine.plan_conversions([source], ".docx")
        self.assertEqual(skipped, [])
        outcome = engine.run(plans, self.outputs / "pdf_docx")[0]
        self.assertTrue(outcome.ok, outcome.error)
        import docx

        document = docx.Document(str(outcome.outputs[0]))
        text = " ".join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn("Parrafo con", text)

    def test_code_and_html_give_real_markdown(self) -> None:
        code = self.samples / "ejemplo.py"
        code.write_text("print('hola')\n", encoding="utf-8")
        outcome = engine.run(
            engine.plan_conversions([code], ".md")[0], self.outputs / "codigo_md"
        )[0]
        self.assertTrue(outcome.ok, outcome.error)
        self.assertIn("```python", outcome.outputs[0].read_text(encoding="utf-8"))

        page = self.samples / "pagina.html"
        page.write_text(
            "<h1>Titulo</h1><p>Hola <strong>mundo</strong></p><ul><li>uno</li></ul>",
            encoding="utf-8",
        )
        outcome = engine.run(
            engine.plan_conversions([page], ".md")[0], self.outputs / "html_md"
        )[0]
        self.assertTrue(outcome.ok, outcome.error)
        markdown = outcome.outputs[0].read_text(encoding="utf-8")
        self.assertIn("# Titulo", markdown)
        self.assertIn("**mundo**", markdown)
        self.assertIn("- uno", markdown)

    def test_single_stream_targets_only_for_single_stream_sources(self) -> None:
        for source in (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".txz"):
            targets = set(converters.targets_for(source))
            self.assertFalse(targets & {".gz", ".bz2", ".xz"}, source)

    def test_unreadable_sources_explain_why(self) -> None:
        for extension in (".ppt", ".iso", ".mobi", ".djvu", ".mpo", ".eps"):
            self.assertEqual(converters.targets_for(extension), [], extension)
            self.assertTrue(converters.reason_for_source(extension), extension)


if __name__ == "__main__":
    unittest.main()
