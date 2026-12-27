"""Pruebas de las conversiones y del motor de AnyMorph."""

from __future__ import annotations

import io
import json
import sqlite3
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from anymorph import converters, engine  # noqa: E402
from anymorph.converters import images, textdocs  # noqa: E402
from anymorph.paths import extension_of  # noqa: E402


def convert(source: Path, target: str, destination: Path) -> list[Path]:
    route = converters.resolve(extension_of(source), target)
    if not isinstance(route, converters.Route):
        raise AssertionError(f"Sin ruta para {source.name} → {target}: {route!r}")
    return route.handler(source, destination)


class TemporaryDirectoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.dir = Path(self._temporary.name)

    def tearDown(self) -> None:
        self._temporary.cleanup()


class ImageConversionTests(TemporaryDirectoryTest):
    def setUp(self) -> None:
        super().setUp()
        try:
            from PIL import Image
        except ImportError:  # pragma: no cover
            self.skipTest("Pillow no está instalado")
        self.Image = Image
        self.rgba = self.dir / "alpha.png"
        Image.new("RGBA", (32, 24), (255, 0, 0, 128)).save(self.rgba)

    def test_png_to_jpeg_flattens_alpha(self) -> None:
        output = convert(self.rgba, ".jpg", self.dir / "alpha.jpg")[0]
        with self.Image.open(output) as image:
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(image.size, (32, 24))

    def test_png_to_pdf(self) -> None:
        output = convert(self.rgba, ".pdf", self.dir / "alpha.pdf")[0]
        self.assertTrue(output.read_bytes().startswith(b"%PDF"))

    def test_animated_gif_keeps_frames_when_converted_to_webp(self) -> None:
        frames = [
            self.Image.new("RGB", (20, 20), color)
            for color in ((255, 0, 0), (0, 255, 0), (0, 0, 255))
        ]
        animated = self.dir / "anim.gif"
        frames[0].save(animated, save_all=True, append_images=frames[1:], duration=100, loop=0)
        output = convert(animated, ".webp", self.dir / "anim.webp")[0]
        with self.Image.open(output) as image:
            self.assertGreaterEqual(getattr(image, "n_frames", 1), 3)

    def test_every_offered_image_target_can_really_be_written(self) -> None:
        writable = images.writable_extensions()
        for target in converters.targets_for(".png"):
            self.assertIn(target, writable)

    def test_corrupt_image_raises_controlled_error(self) -> None:
        broken = self.dir / "rota.png"
        broken.write_bytes(b"no soy una imagen")
        with self.assertRaises(converters.ConversionError):
            convert(broken, ".jpg", self.dir / "rota.jpg")


class TextConversionTests(TemporaryDirectoryTest):
    def test_markdown_to_html_renders_common_elements(self) -> None:
        source = self.dir / "nota.md"
        source.write_text(
            "# Titulo\n\nTexto con **negrita** y `codigo`.\n\n- uno\n- dos\n", encoding="utf-8"
        )
        output = convert(source, ".html", self.dir / "nota.html")[0]
        markup = output.read_text(encoding="utf-8")
        self.assertIn("<h1>Titulo</h1>", markup)
        self.assertIn("<strong>negrita</strong>", markup)
        self.assertIn("<li>uno</li>", markup)

    def test_markdown_to_text_strips_markers(self) -> None:
        source = self.dir / "nota.md"
        source.write_text("# Titulo\n\n- punto\n\n**fuerte**\n", encoding="utf-8")
        text = convert(source, ".txt", self.dir / "nota.txt")[0].read_text(encoding="utf-8")
        self.assertIn("Titulo", text)
        self.assertIn("• punto", text)
        self.assertIn("fuerte", text)
        self.assertNotIn("**", text)

    def test_html_to_text_ignores_scripts(self) -> None:
        source = self.dir / "pagina.html"
        source.write_text(
            "<html><body><h1>Hola</h1><script>var x=1;</script><p>Mundo &amp; cia</p></body></html>",
            encoding="utf-8",
        )
        text = convert(source, ".txt", self.dir / "pagina.txt")[0].read_text(encoding="utf-8")
        self.assertIn("Hola", text)
        self.assertIn("Mundo & cia", text)
        self.assertNotIn("var x", text)

    def test_text_to_pdf_paginates_and_has_valid_structure(self) -> None:
        source = self.dir / "largo.txt"
        source.write_text("\n".join(f"linea {index}" for index in range(200)), encoding="utf-8")
        data = convert(source, ".pdf", self.dir / "largo.pdf")[0].read_bytes()
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
        self.assertEqual(data.count(b"/Type /Page /Parent"), 5)
        self._assert_offsets(data)

    def _assert_offsets(self, data: bytes) -> None:
        start = data.rindex(b"startxref")
        xref_offset = int(data[start:].split(b"\n")[1])
        self.assertTrue(data[xref_offset:].startswith(b"xref"))
        table = data[xref_offset:].split(b"\n")
        total = int(table[1].split(b" ")[1])
        for number in range(1, total):
            offset = int(table[2 + number].split(b" ")[0])
            self.assertTrue(
                data[offset:].startswith(f"{number} 0 obj".encode("ascii")),
                f"El objeto {number} no apunta a su posición",
            )

    def test_text_to_docx_and_back(self) -> None:
        try:
            import docx  # noqa: F401
        except ImportError:  # pragma: no cover
            self.skipTest("python-docx no está instalado")
        source = self.dir / "doc.md"
        source.write_text("# Titulo\n\nParrafo con **negrita**.\n\n- punto uno\n", encoding="utf-8")
        document = convert(source, ".docx", self.dir / "doc.docx")[0]
        markdown = convert(document, ".md", self.dir / "vuelta.md")[0].read_text(encoding="utf-8")
        self.assertIn("# Titulo", markdown)
        self.assertIn("- punto uno", markdown)

    def test_odt_to_text(self) -> None:
        source = self.dir / "texto.odt"
        content = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<office:document-content '
            'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
            'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
            "<office:body><office:text>"
            '<text:h text:outline-level="1">Titulo ODT</text:h>'
            "<text:p>Primer parrafo</text:p>"
            "<text:p>Segundo <text:span>parrafo</text:span></text:p>"
            "</office:text></office:body></office:document-content>"
        )
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
            archive.writestr("content.xml", content)
        text = convert(source, ".txt", self.dir / "texto.txt")[0].read_text(encoding="utf-8")
        self.assertIn("Titulo ODT", text)
        self.assertIn("Primer parrafo", text)
        self.assertIn("Segundo parrafo", text)

    def test_epub_to_text_follows_spine(self) -> None:
        source = self.dir / "libro.epub"
        container = (
            '<?xml version="1.0"?><container><rootfiles>'
            '<rootfile full-path="OEBPS/content.opf"/></rootfiles></container>'
        )
        package = (
            '<?xml version="1.0"?><package><manifest>'
            '<item id="c1" href="cap1.xhtml"/><item id="c2" href="cap2.xhtml"/>'
            "</manifest><spine>"
            '<itemref idref="c1"/><itemref idref="c2"/>'
            "</spine></package>"
        )
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("mimetype", "application/epub+zip")
            archive.writestr("META-INF/container.xml", container)
            archive.writestr("OEBPS/content.opf", package)
            archive.writestr("OEBPS/cap1.xhtml", "<html><body><h1>Capitulo uno</h1></body></html>")
            archive.writestr("OEBPS/cap2.xhtml", "<html><body><p>Final del libro</p></body></html>")
        text = convert(source, ".txt", self.dir / "libro.txt")[0].read_text(encoding="utf-8")
        self.assertIn("Capitulo uno", text)
        self.assertIn("Final del libro", text)
        self.assertLess(text.index("Capitulo uno"), text.index("Final del libro"))

    def test_unavailable_format_explains_reason(self) -> None:
        self.assertEqual(converters.targets_for(".mobi"), [])
        self.assertIn("MOBI", converters.reason_for_source(".mobi"))


class ArchiveConversionTests(TemporaryDirectoryTest):
    def test_zip_to_tar_gz_keeps_members(self) -> None:
        source = self.dir / "paquete.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("uno.txt", "primero")
            archive.writestr("dos.txt", "segundo")
        output = convert(source, ".tar.gz", self.dir / "paquete.tar.gz")[0]
        with tarfile.open(output, "r:gz") as archive:
            names = sorted(archive.getnames())
            self.assertEqual(names, ["dos.txt", "uno.txt"])
            self.assertEqual(archive.extractfile("uno.txt").read(), b"primero")

    def test_single_stream_to_zip(self) -> None:
        import gzip

        source = self.dir / "datos.txt.gz"
        source.write_bytes(gzip.compress(b"contenido comprimido"))
        output = convert(source, ".zip", self.dir / "datos.zip")[0]
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(archive.namelist(), ["datos.txt"])
            self.assertEqual(archive.read("datos.txt"), b"contenido comprimido")

    def test_single_stream_target_not_offered_for_archives(self) -> None:
        # Un ZIP o un TAR pueden tener varios archivos: .gz, .bz2 y .xz no se
        # ofrecen para ellos porque fallarían.
        self.assertNotIn(".gz", converters.targets_for(".zip"))
        self.assertNotIn(".bz2", converters.targets_for(".tar"))
        self.assertIn(".tar.gz", converters.targets_for(".zip"))
        self.assertIn(".zip", converters.targets_for(".gz"))

    def test_member_paths_are_sanitised(self) -> None:
        source = self.dir / "raro.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("../../fuera.txt", "x")
        output = convert(source, ".tar", self.dir / "raro.tar")[0]
        with tarfile.open(output) as archive:
            self.assertEqual(archive.getnames(), ["fuera.txt"])


class DatabaseConversionTests(TemporaryDirectoryTest):
    def _database(self) -> Path:
        path = self.dir / "datos.db"
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE clientes (id INTEGER, nombre TEXT)")
        connection.execute("INSERT INTO clientes VALUES (1, 'Ana'), (2, 'Luis')")
        connection.execute("CREATE TABLE pedidos (id INTEGER, total REAL)")
        connection.execute("INSERT INTO pedidos VALUES (1, 19.5)")
        connection.commit()
        connection.close()
        return path

    def test_sqlite_to_csv_creates_one_file_per_table(self) -> None:
        source = self._database()
        outputs = convert(source, ".csv", self.dir / "datos.csv")
        names = sorted(path.name for path in outputs)
        self.assertEqual(names, ["datos.clientes.csv", "datos.pedidos.csv"])
        content = (self.dir / "datos.clientes.csv").read_text(encoding="utf-8-sig")
        self.assertIn("Ana", content)

    def test_sqlite_to_json_and_sql(self) -> None:
        source = self._database()
        payload = json.loads(
            convert(source, ".json", self.dir / "datos.json")[0].read_text(encoding="utf-8")
        )
        self.assertEqual(sorted(payload["tables"]), ["clientes", "pedidos"])
        self.assertEqual(payload["tables"]["clientes"][0]["nombre"], "Ana")

        dump = convert(source, ".sql", self.dir / "datos.sql")[0].read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE", dump)
        self.assertIn("INSERT INTO", dump)

    def test_csv_to_sqlite_infers_types(self) -> None:
        source = self.dir / "ventas.csv"
        source.write_text("id;importe;nota\n1;10.5;hola\n2;7;adios\n", encoding="utf-8")
        database = convert(source, ".sqlite", self.dir / "ventas.sqlite")[0]
        connection = sqlite3.connect(database)
        try:
            types = {row[1]: row[2] for row in connection.execute("PRAGMA table_info(ventas)")}
            self.assertEqual(types["id"], "INTEGER")
            self.assertEqual(types["importe"], "REAL")
            self.assertEqual(types["nota"], "TEXT")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM ventas").fetchone()[0], 2)
        finally:
            connection.close()

    def test_json_to_csv(self) -> None:
        source = self.dir / "lista.json"
        source.write_text(json.dumps([{"a": 1, "b": 2}, {"a": 3, "b": 4}]), encoding="utf-8")
        text = convert(source, ".csv", self.dir / "lista.csv")[0].read_text(encoding="utf-8-sig")
        self.assertIn("a,b", text.replace("\r", ""))
        self.assertIn("1,2", text)

    def test_sql_dump_restores_database(self) -> None:
        source = self._database()
        dump = convert(source, ".sql", self.dir / "datos.sql")[0]
        restored = convert(dump, ".sqlite", self.dir / "restaurada.sqlite")[0]
        connection = sqlite3.connect(restored)
        try:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], 2
            )
        finally:
            connection.close()


class EngineTests(TemporaryDirectoryTest):
    def _image(self, name: str = "foto.png") -> Path:
        try:
            from PIL import Image
        except ImportError:  # pragma: no cover
            self.skipTest("Pillow no está instalado")
        path = self.dir / name
        Image.new("RGB", (16, 16), (10, 20, 30)).save(path)
        return path

    def test_plan_reports_reason_for_incompatible_target(self) -> None:
        source = self._image()
        plans, skipped = engine.plan_conversions([source], ".docx")
        self.assertEqual(plans, [])
        self.assertEqual(len(skipped), 1)
        self.assertIn("No se admite", skipped[0].reason)

    def test_run_writes_output_and_leaves_no_temporary_folders(self) -> None:
        source = self._image()
        output_dir = self.dir / "salida"
        plans, _skipped = engine.plan_conversions([source], ".pdf")
        outcomes = engine.run(plans, output_dir)
        self.assertEqual(len(outcomes), 1)
        self.assertTrue(outcomes[0].ok, outcomes[0].error)
        self.assertTrue(outcomes[0].outputs[0].exists())
        leftovers = [path for path in output_dir.iterdir() if path.name.startswith(".anymorph-")]
        self.assertEqual(leftovers, [])

    def test_existing_names_are_not_overwritten_by_default(self) -> None:
        source = self._image()
        output_dir = self.dir / "salida"
        plans, _skipped = engine.plan_conversions([source], ".pdf")
        first = engine.run(plans, output_dir)[0]
        second = engine.run(plans, output_dir)[0]
        self.assertNotEqual(first.outputs[0].name, second.outputs[0].name)
        self.assertTrue(second.outputs[0].name.endswith(" (1).pdf"))

    def test_overwrite_replaces_existing_file(self) -> None:
        source = self._image()
        output_dir = self.dir / "salida"
        plans, _skipped = engine.plan_conversions([source], ".pdf")
        first = engine.run(plans, output_dir)[0]
        second = engine.run(plans, output_dir, overwrite=True)[0]
        self.assertEqual(first.outputs[0], second.outputs[0])

    def test_cancel_stops_remaining_files(self) -> None:
        sources = [self._image(f"foto{i}.png") for i in range(3)]
        plans, _skipped = engine.plan_conversions(sources, ".pdf")
        processed: list[Path] = []

        def should_cancel() -> bool:
            return len(processed) >= 1

        outcomes = engine.run(
            plans,
            self.dir / "salida",
            on_done=lambda outcome: processed.append(outcome.source),
            should_cancel=should_cancel,
        )
        self.assertEqual(len(outcomes), 1)

    def test_two_sources_with_the_same_output_name_do_not_collide(self) -> None:
        first = self.dir / "informe.txt"
        first.write_text("texto plano", encoding="utf-8")
        second = self.dir / "informe.md"
        second.write_text("# markdown", encoding="utf-8")

        plans, _skipped = engine.plan_conversions([first, second], ".pdf")
        self.assertEqual(len(plans), 2)
        outcomes = engine.run(plans, self.dir / "salida")
        names = sorted(outcome.outputs[0].name for outcome in outcomes if outcome.ok)
        self.assertEqual(names, ["informe (1).pdf", "informe.pdf"])
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())


if __name__ == "__main__":
    unittest.main()
