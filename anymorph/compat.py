"""Registro direccional de conversiones.

Cada formato de origen declara qué destinos admite y con qué motor. No se
asume que A → B implique B → A: la matriz es explícita y se puede revisar en un
solo sitio. Cada pareja indica su nivel, el tipo de conversión y un aviso
cuando el resultado puede perder información.

Niveles
    Nativa          Bibliotecas de Python integradas en la aplicación.
    Avanzada        Posible, pero puede perder estructura o metadatos.

Desde la 2.2.0 la aplicación no usa ningún programa externo: toda la matriz se
resuelve con bibliotecas de Python. Los formatos que necesitaban LibreOffice,
7-Zip, ImageMagick o Pandoc ya no se convierten y explican el motivo.

Tipos
    Completa        El contenido se transforma y se conserva.
    Exportación     El resultado es una vista del original (por ejemplo, PDF a imágenes).
    Con pérdidas    El resultado puede no conservar todo.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass

NATIVA = "Nativa"
DEPENDENCIA = "Con dependencias"
AVANZADA = "Avanzada"

COMPLETA = "Completa"
EXPORTACION = "Exportación"
PERDIDAS = "Con pérdidas"

# --------------------------------------------------------------------------- #
# Formatos
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FormatSpec:
    extension: str
    name: str
    category: str
    priority: str = "Media"


def _formats(category: str, rows: list[tuple[str, str, str]]) -> list[FormatSpec]:
    return [FormatSpec(ext, name, category, priority) for ext, name, priority in rows]


FORMATS: tuple[FormatSpec, ...] = tuple(
    _formats("Imagen", [
        (".png", "PNG", "Imprescindible"), (".jpg", "JPEG", "Imprescindible"),
        (".jpeg", "JPEG", "Imprescindible"), (".jfif", "JPEG", "Media"),
        (".webp", "WebP", "Imprescindible"), (".bmp", "BMP", "Alta"),
        (".dib", "BMP", "Baja"), (".gif", "GIF", "Alta"),
        (".tif", "TIFF", "Media"), (".tiff", "TIFF", "Media"),
        (".ico", "Icono", "Media"), (".cur", "Cursor", "Baja"),
        (".avif", "AVIF", "Media"), (".heic", "HEIC", "Media"),
        (".apng", "APNG", "Baja"), (".jp2", "JPEG 2000", "Baja"),
        (".j2k", "JPEG 2000", "Baja"), (".jpx", "JPEG 2000", "Baja"),
        (".tga", "Targa", "Baja"), (".dds", "DirectDraw Surface", "Baja"),
        (".pcx", "PCX", "Baja"), (".sgi", "SGI", "Baja"), (".qoi", "QOI", "Baja"),
        (".ppm", "PPM", "Baja"), (".pgm", "PGM", "Baja"), (".pbm", "PBM", "Baja"),
        (".pnm", "PNM", "Baja"), (".psd", "Photoshop", "Baja"),
        (".mpo", "MPO", "Baja"),
    ])
    + _formats("Vectorial", [
        (".svg", "SVG", "Alta"), (".eps", "EPS", "Media"),
        (".emf", "EMF", "Baja"), (".wmf", "WMF", "Baja"),
    ])
    + _formats("Documento", [
        (".pdf", "PDF", "Imprescindible"), (".docx", "Word moderno", "Imprescindible"),
        (".doc", "Word 97-2003", "Alta"), (".odt", "OpenDocument", "Alta"),
        (".rtf", "Rich Text Format", "Alta"), (".epub", "EPUB", "Media"),
        (".mobi", "MOBI", "Baja"), (".djvu", "DJVU", "Baja"),
    ])
    + _formats("Hoja de cálculo", [
        (".xlsx", "Excel moderno", "Imprescindible"), (".xls", "Excel 97-2003", "Alta"),
        (".ods", "OpenDocument", "Alta"), (".csv", "CSV", "Imprescindible"),
        (".tsv", "TSV", "Alta"), (".xlsm", "Excel con macros", "Media"),
        (".xlsb", "Excel binario", "Baja"),
    ])
    + _formats("Presentación", [
        (".pptx", "PowerPoint moderno", "Imprescindible"),
        (".ppt", "PowerPoint 97-2003", "Alta"),
        (".odp", "OpenDocument", "Alta"), (".ppsx", "Pase de diapositivas", "Media"),
    ])
    + _formats("Texto", [
        (".txt", "Texto plano", "Imprescindible"), (".md", "Markdown", "Alta"),
        (".markdown", "Markdown", "Media"), (".rst", "reStructuredText", "Baja"),
        (".log", "Registro", "Baja"), (".nfo", "NFO", "Baja"),
        (".srt", "Subtítulos SRT", "Baja"), (".sub", "Subtítulos SUB", "Baja"),
        (".tex", "LaTeX", "Baja"),
    ])
    + _formats("Código", [
        (".html", "HTML", "Alta"), (".htm", "HTML", "Alta"),
        (".xhtml", "XHTML", "Media"), (".css", "CSS", "Media"),
        (".scss", "SCSS", "Baja"), (".py", "Python", "Media"),
        (".js", "JavaScript", "Media"), (".mjs", "JavaScript", "Baja"),
        (".jsx", "JSX", "Baja"), (".ts", "TypeScript", "Media"),
        (".tsx", "TSX", "Baja"), (".c", "C", "Baja"), (".h", "Cabecera C", "Baja"),
        (".cpp", "C++", "Baja"), (".hpp", "Cabecera C++", "Baja"),
        (".cs", "C#", "Baja"), (".java", "Java", "Baja"), (".php", "PHP", "Baja"),
        (".rb", "Ruby", "Baja"), (".go", "Go", "Baja"), (".rs", "Rust", "Baja"),
        (".swift", "Swift", "Baja"), (".kt", "Kotlin", "Baja"),
        (".dart", "Dart", "Baja"), (".lua", "Lua", "Baja"), (".sql", "SQL", "Media"),
        (".sh", "Shell", "Baja"), (".bat", "Lote", "Baja"), (".ps1", "PowerShell", "Baja"),
        (".vb", "Visual Basic", "Baja"), (".asm", "Ensamblador", "Baja"),
        (".pl", "Perl", "Baja"), (".r", "R", "Baja"), (".m", "Objective-C", "Baja"),
        (".scala", "Scala", "Baja"), (".ex", "Elixir", "Baja"), (".exs", "Elixir", "Baja"),
        (".clj", "Clojure", "Baja"), (".hs", "Haskell", "Baja"),
        (".vue", "Vue", "Baja"), (".svelte", "Svelte", "Baja"),
    ])
    + _formats("Comprimido", [
        (".zip", "ZIP", "Imprescindible"), (".7z", "7-Zip", "Imprescindible"),
        (".rar", "RAR", "Alta"), (".tar", "TAR", "Alta"), (".gz", "GZIP", "Alta"),
        (".tar.gz", "TAR + GZIP", "Alta"), (".tgz", "TAR + GZIP", "Media"),
        (".bz2", "BZIP2", "Media"), (".tar.bz2", "TAR + BZIP2", "Media"),
        (".tbz2", "TAR + BZIP2", "Baja"), (".xz", "XZ", "Media"),
        (".tar.xz", "TAR + XZ", "Media"), (".txz", "TAR + XZ", "Baja"),
        (".zst", "Zstandard", "Media"), (".tar.zst", "TAR + Zstandard", "Baja"),
        (".cab", "Cabinet", "Baja"), (".iso", "Imagen de disco", "Baja"),
    ])
    + _formats("Datos", [
        (".json", "JSON", "Imprescindible"), (".xml", "XML", "Imprescindible"),
        (".yaml", "YAML", "Alta"), (".yml", "YAML", "Alta"),
        (".toml", "TOML", "Media"), (".ini", "INI", "Media"),
        (".properties", "Java Properties", "Baja"), (".ndjson", "JSON Lines", "Media"),
    ])
    + _formats("Base de datos", [
        (".db", "SQLite", "Media"), (".sqlite", "SQLite", "Media"),
        (".sqlite3", "SQLite", "Media"),
    ])
    + _formats("Audio", [
        (".mp3", "MP3", "Imprescindible"), (".wav", "WAV", "Imprescindible"),
        (".flac", "FLAC", "Alta"), (".ogg", "Ogg Vorbis", "Alta"),
        (".opus", "Opus", "Alta"), (".m4a", "MP4 Audio", "Alta"),
        (".aac", "AAC", "Alta"), (".wma", "Windows Media Audio", "Media"),
        (".aiff", "AIFF", "Media"), (".ac3", "Dolby AC-3", "Media"),
        (".mka", "Matroska Audio", "Media"), (".amr", "AMR", "Baja"),
    ])
    + _formats("Video", [
        (".mp4", "MP4", "Imprescindible"), (".mkv", "Matroska", "Imprescindible"),
        (".avi", "AVI", "Alta"), (".mov", "QuickTime", "Alta"),
        (".webm", "WebM", "Alta"), (".flv", "Flash Video", "Media"),
        (".wmv", "Windows Media Video", "Media"), (".mpg", "MPEG", "Media"),
        (".mpeg", "MPEG", "Media"), (".m4v", "MP4 Vídeo", "Media"),
        (".3gp", "3GP", "Baja"),
    ])
)

CATEGORY_ORDER: tuple[str, ...] = (
    "Imagen", "Vectorial", "Documento", "Hoja de cálculo", "Presentación",
    "Texto", "Código", "Comprimido", "Datos", "Base de datos",
    "Audio", "Video",
)

FORMATS_BY_EXTENSION: dict[str, FormatSpec] = {fmt.extension: fmt for fmt in FORMATS}


def format_spec(extension: str) -> FormatSpec | None:
    return FORMATS_BY_EXTENSION.get(extension.lower())


# --------------------------------------------------------------------------- #
# Motores
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Engine:
    key: str
    label: str
    module: str = ""      # módulo de Python que hace falta
    binary: str = ""      # programa que viaja dentro del ejecutable


ENGINES: dict[str, Engine] = {
    "stdlib": Engine("stdlib", "Biblioteca de Python"),
    "pillow": Engine("pillow", "Pillow", module="PIL"),
    "docx": Engine("docx", "python-docx", module="docx"),
    "pypdf": Engine("pypdf", "pypdf", module="pypdf"),
    "pyqt": Engine("pyqt", "Qt PDF", module="PyQt6.QtPdf"),
    "openpyxl": Engine("openpyxl", "openpyxl", module="openpyxl"),
    "yaml": Engine("yaml", "PyYAML", module="yaml"),
    "pyxlsb": Engine("pyxlsb", "pyxlsb", module="pyxlsb"),
    "xlrd": Engine("xlrd", "xlrd", module="xlrd"),
    "zstd": Engine("zstd", "zstandard", module="zstandard"),
    "pptx": Engine("pptx", "python-pptx", module="pptx"),
    "py7zr": Engine("py7zr", "py7zr", module="py7zr"),
    "svglib": Engine("svglib", "svglib", module="svglib"),
    "doc97": Engine("doc97", "lector de Word 97", module="olefile"),
    "vector": Engine("vector", "lector vectorial de Windows", module="reportlab"),
    "7zip": Engine("7zip", "7-Zip incluido", binary="7z.exe"),
    "pandoc": Engine("pandoc", "Pandoc incluido", binary="pandoc.exe"),
    "pyav": Engine("pyav", "PyAV (FFmpeg)", module="av"),
}

_engine_cache: dict[str, tuple[bool, str]] = {}


def engine_ready(key: str) -> tuple[bool, str]:
    """(disponible, motivo). Cachea el resultado por motor."""
    if key in _engine_cache:
        return _engine_cache[key]
    engine = ENGINES.get(key)
    if engine is None:
        result = (False, f"Motor desconocido: {key}.")
    elif engine.binary:
        from . import tools

        result = (True, "") if tools.tool(engine.binary) else (
            False, f"Falta {engine.label}, que debe ir dentro del ejecutable."
        )
    elif engine.module:
        try:
            found = importlib.util.find_spec(engine.module) is not None
        except (ImportError, ValueError):
            found = False
        result = (True, "") if found else (
            False, f"Requiere {engine.label} (pip install {engine.module.split('.')[0]})."
        )
    else:
        result = (True, "")
    _engine_cache[key] = result
    return result


# --------------------------------------------------------------------------- #
# Rutas dirección por dirección
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class RouteSpec:
    target: str
    engine: str
    level: str
    kind: str
    note: str = ""

    @property
    def engine_label(self) -> str:
        return ENGINES.get(self.engine, Engine(self.engine, self.engine)).label


def _r(target: str, engine: str, level: str, kind: str, note: str = "") -> RouteSpec:
    return RouteSpec(target, engine, level, kind, note)


_PDF_LOSS = (
    "Puede perder tablas, columnas, imágenes y la distribución. "
    "El texto se extrae; el diseño no se reconstruye."
)

ROUTES: dict[str, tuple[RouteSpec, ...]] = {
    # ------------------------------- Documentos --------------------------- #
    ".pdf": (
        _r(".docx", "pypdf", NATIVA, PERDIDAS, _PDF_LOSS),
        _r(".odt", "stdlib", NATIVA, PERDIDAS, _PDF_LOSS),
        _r(".txt", "pypdf", NATIVA, COMPLETA, "Se extrae el texto, sin formato."),
        _r(".html", "stdlib", NATIVA, PERDIDAS, "Un párrafo por bloque de texto."),
        _r(".jpg", "pyqt", NATIVA, EXPORTACION, "Una imagen por página del PDF."),
        _r(".png", "pyqt", NATIVA, EXPORTACION, "Una imagen por página del PDF."),
    ),
    ".docx": (
        _r(".pdf", "docx", NATIVA, COMPLETA, "Conversión fiable; revisa fuentes e imágenes."),
        _r(".doc", "libreoffice", DEPENDENCIA, PERDIDAS, "Word 97-2003 no admite todo el formato moderno."),
        _r(".odt", "docx", NATIVA, COMPLETA),
        _r(".rtf", "docx", NATIVA, PERDIDAS, "Se conservan títulos, listas y texto; no el diseño."),
        _r(".txt", "docx", NATIVA, PERDIDAS),
        _r(".md", "docx", NATIVA, PERDIDAS, "Conserva títulos, listas y negritas."),
        _r(".html", "docx", NATIVA, PERDIDAS),
        _r(".epub", "docx", NATIVA, PERDIDAS, "El libro se genera con los bloques del documento."),
    ),
    ".doc": tuple(
        _r(target, "libreoffice", DEPENDENCIA, kind, note)
        for target, kind, note in (
            (".pdf", COMPLETA, ""),
            (".docx", COMPLETA, ""),
            (".odt", COMPLETA, ""),
            (".rtf", PERDIDAS, ""),
            (".txt", PERDIDAS, "Se pierde todo el formato."),
            (".html", PERDIDAS, ""),
        )
    ),
    ".odt": (
        _r(".pdf", "stdlib", NATIVA, COMPLETA),
        _r(".docx", "docx", NATIVA, COMPLETA),
        _r(".doc", "libreoffice", DEPENDENCIA, PERDIDAS, "Word 97-2003 no admite todo el formato."),
        _r(".rtf", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
        _r(".html", "stdlib", NATIVA, PERDIDAS),
        _r(".epub", "stdlib", NATIVA, PERDIDAS),
    ),
    ".rtf": (
        _r(".pdf", "stdlib", NATIVA, COMPLETA),
        _r(".docx", "docx", NATIVA, PERDIDAS),
        _r(".doc", "libreoffice", DEPENDENCIA, PERDIDAS),
        _r(".odt", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS, "Se pierde todo el formato."),
        _r(".html", "stdlib", NATIVA, PERDIDAS),
    ),
    ".txt": (
        _r(".pdf", "stdlib", NATIVA, COMPLETA),
        _r(".docx", "docx", NATIVA, COMPLETA, "Crea un documento nuevo; no hay formato que recuperar."),
        _r(".odt", "stdlib", NATIVA, COMPLETA),
        _r(".rtf", "stdlib", NATIVA, COMPLETA),
        _r(".html", "stdlib", NATIVA, COMPLETA),
        _r(".md", "stdlib", NATIVA, COMPLETA),
    ),
    ".html": (
        _r(".pdf", "stdlib", NATIVA, PERDIDAS),
        _r(".docx", "docx", NATIVA, PERDIDAS),
        _r(".odt", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
        _r(".md", "stdlib", NATIVA, PERDIDAS, "Conserva títulos, listas, enlaces y negritas."),
    ),
    ".htm": (
        _r(".pdf", "stdlib", NATIVA, PERDIDAS),
        _r(".docx", "docx", NATIVA, PERDIDAS),
        _r(".odt", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
        _r(".md", "stdlib", NATIVA, PERDIDAS, "Conserva títulos, listas, enlaces y negritas."),
    ),
    ".md": (
        _r(".pdf", "stdlib", NATIVA, PERDIDAS),
        _r(".docx", "docx", NATIVA, PERDIDAS),
        _r(".odt", "stdlib", NATIVA, PERDIDAS),
        _r(".html", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, COMPLETA),
        _r(".epub", "stdlib", NATIVA, PERDIDAS, "Se genera un libro con los bloques del Markdown."),
    ),
    ".epub": (
        _r(".pdf", "stdlib", NATIVA, PERDIDAS, "El libro se trata como documento; se pierde el diseño."),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
        _r(".html", "stdlib", NATIVA, PERDIDAS),
    ),
    # ---------------------------- Hojas de cálculo ------------------------ #
    ".xlsx": (
        _r(".xls", "libreoffice", DEPENDENCIA, PERDIDAS),
        _r(".ods", "openpyxl", NATIVA, PERDIDAS, "Se conservan valores y fórmulas simples."),
        _r(".csv", "openpyxl", NATIVA, PERDIDAS, "Una hoja por archivo; sin formato ni fórmulas."),
        _r(".tsv", "openpyxl", NATIVA, PERDIDAS, "Una hoja por archivo; sin formato ni fórmulas."),
        _r(".pdf", "openpyxl", NATIVA, EXPORTACION, "Se exporta el texto de cada hoja."),
        _r(".html", "openpyxl", NATIVA, PERDIDAS),
    ),
    ".xls": tuple(
        _r(target, "libreoffice", DEPENDENCIA, kind, note)
        for target, kind, note in (
            (".xlsx", PERDIDAS, ""), (".ods", PERDIDAS, ""), (".csv", PERDIDAS, ""),
            (".tsv", PERDIDAS, ""), (".pdf", EXPORTACION, ""), (".html", PERDIDAS, ""),
        )
    ),
    ".ods": (
        _r(".xlsx", "openpyxl", NATIVA, PERDIDAS),
        _r(".xls", "libreoffice", DEPENDENCIA, PERDIDAS),
        _r(".csv", "stdlib", NATIVA, PERDIDAS, "Una hoja por archivo; sin formato ni fórmulas."),
        _r(".tsv", "stdlib", NATIVA, PERDIDAS, "Una hoja por archivo; sin formato ni fórmulas."),
        _r(".pdf", "stdlib", NATIVA, EXPORTACION),
        _r(".html", "stdlib", NATIVA, PERDIDAS),
    ),
    ".csv": (
        _r(".xlsx", "openpyxl", NATIVA, PERDIDAS),
        _r(".xls", "libreoffice", DEPENDENCIA, PERDIDAS),
        _r(".ods", "stdlib", NATIVA, PERDIDAS),
        _r(".tsv", "stdlib", NATIVA, COMPLETA, "Solo cambia el separador."),
        _r(".json", "stdlib", NATIVA, PERDIDAS, "Los tipos se deducen del texto."),
        _r(".xml", "stdlib", NATIVA, PERDIDAS),
        _r(".html", "stdlib", NATIVA, PERDIDAS),
        _r(".sqlite", "stdlib", NATIVA, PERDIDAS, "Se crea una tabla con el contenido."),
        _r(".db", "stdlib", NATIVA, PERDIDAS, "Se crea una tabla con el contenido."),
    ),
    ".tsv": (
        _r(".csv", "stdlib", NATIVA, COMPLETA, "Solo cambia el separador."),
        _r(".xlsx", "openpyxl", NATIVA, PERDIDAS),
        _r(".xls", "libreoffice", DEPENDENCIA, PERDIDAS),
        _r(".ods", "stdlib", NATIVA, PERDIDAS),
        _r(".json", "stdlib", NATIVA, PERDIDAS),
        _r(".xml", "stdlib", NATIVA, PERDIDAS),
        _r(".sqlite", "stdlib", NATIVA, PERDIDAS, "Se crea una tabla con el contenido."),
    ),
    ".xlsm": (
        _r(".xlsx", "openpyxl", NATIVA, PERDIDAS, "Puede eliminar las macros."),
        _r(".xls", "libreoffice", DEPENDENCIA, PERDIDAS),
        _r(".ods", "openpyxl", NATIVA, PERDIDAS),
        _r(".pdf", "openpyxl", NATIVA, EXPORTACION),
        _r(".csv", "openpyxl", NATIVA, PERDIDAS),
    ),
    ".xlsb": tuple(
        _r(target, "libreoffice", DEPENDENCIA, kind, note)
        for target, kind, note in (
            (".xlsx", PERDIDAS, "Puede eliminar las macros."), (".xls", PERDIDAS, ""),
            (".csv", PERDIDAS, ""), (".ods", PERDIDAS, ""),
        )
    ),
    # -------------------------------- Imágenes ---------------------------- #
    ".png": (
        _r(".jpg", "pillow", NATIVA, PERDIDAS, "Se pierde la transparencia."),
        _r(".webp", "pillow", NATIVA, COMPLETA),
        _r(".bmp", "pillow", NATIVA, COMPLETA),
        _r(".tiff", "pillow", NATIVA, COMPLETA),
        _r(".ico", "pillow", NATIVA, PERDIDAS, "Se reduce a 256 píxeles como máximo."),
        _r(".avif", "pillow", NATIVA, PERDIDAS, "Compresión con pérdida."),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".jpg": (
        _r(".png", "pillow", NATIVA, COMPLETA, "No recupera la calidad perdida."),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".bmp", "pillow", NATIVA, COMPLETA),
        _r(".tiff", "pillow", NATIVA, COMPLETA),
        _r(".avif", "pillow", NATIVA, PERDIDAS),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".jpeg": (
        _r(".png", "pillow", NATIVA, COMPLETA, "No recupera la calidad perdida."),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".bmp", "pillow", NATIVA, COMPLETA),
        _r(".tiff", "pillow", NATIVA, COMPLETA),
        _r(".avif", "pillow", NATIVA, PERDIDAS),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".webp": (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".gif", "pillow", NATIVA, PERDIDAS, "Se pierde la animación si la hay."),
        _r(".bmp", "pillow", NATIVA, COMPLETA),
        _r(".tiff", "pillow", NATIVA, COMPLETA),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".bmp": (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".tiff", "pillow", NATIVA, COMPLETA),
        _r(".ico", "pillow", NATIVA, PERDIDAS),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".gif": (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS, "Se pierden la animación y la transparencia."),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".bmp", "pillow", NATIVA, PERDIDAS),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".tiff": (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".bmp", "pillow", NATIVA, COMPLETA),
        _r(".pdf", "pillow", NATIVA, EXPORTACION, "Una imagen por página si hay varias."),
    ),
    ".tif": (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".bmp", "pillow", NATIVA, COMPLETA),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ),
    ".ico": (
        _r(".png", "pillow", NATIVA, PERDIDAS, "Se guarda el tamaño mayor."),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".bmp", "pillow", NATIVA, PERDIDAS),
    ),
    ".avif": (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".tiff", "pillow", NATIVA, COMPLETA),
    ),
    ".heic": (
        _r(".png", "pillow", NATIVA, PERDIDAS),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".tiff", "pillow", NATIVA, PERDIDAS),
    ),
    ".psd": (
        _r(".png", "pillow", NATIVA, PERDIDAS, "Se pierden las capas; se guarda la imagen compuesta."),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".tiff", "pillow", NATIVA, PERDIDAS),
    ),
    ".mpo": (
        _r(".png", "pillow", NATIVA, PERDIDAS),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
    ),
    # ----------------------------- Vectoriales ---------------------------- #
    ".svg": (
        _r(".png", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".jpg", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".webp", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".pdf", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".eps", "imagemagick", DEPENDENCIA, PERDIDAS),
    ),
    ".eps": (
        _r(".pdf", "imagemagick", DEPENDENCIA, PERDIDAS),
        _r(".png", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".jpg", "imagemagick", DEPENDENCIA, EXPORTACION),
    ),
    ".emf": (
        _r(".svg", "imagemagick", DEPENDENCIA, PERDIDAS),
        _r(".png", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".pdf", "imagemagick", DEPENDENCIA, EXPORTACION),
    ),
    ".wmf": (
        _r(".svg", "imagemagick", DEPENDENCIA, PERDIDAS),
        _r(".png", "imagemagick", DEPENDENCIA, EXPORTACION),
        _r(".pdf", "imagemagick", DEPENDENCIA, EXPORTACION),
    ),
    # ----------------------------- Comprimidos ---------------------------- #
    ".zip": (
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
        _r(".tar.xz", "stdlib", NATIVA, COMPLETA),
    ),
    ".7z": (
        _r(".zip", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.gz", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.xz", "sevenzip", DEPENDENCIA, COMPLETA),
    ),
    ".rar": tuple(
        _r(target, "sevenzip", DEPENDENCIA, COMPLETA)
        for target in (".zip", ".7z", ".tar", ".tar.gz")
    ),
    ".tar": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
        _r(".tar.bz2", "stdlib", NATIVA, COMPLETA),
        _r(".tar.xz", "stdlib", NATIVA, COMPLETA),
    ),
    ".gz": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
    ),
    ".tar.gz": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.bz2", "stdlib", NATIVA, COMPLETA),
        _r(".tar.xz", "stdlib", NATIVA, COMPLETA),
    ),
    ".tgz": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.bz2", "stdlib", NATIVA, COMPLETA),
        _r(".tar.xz", "stdlib", NATIVA, COMPLETA),
    ),
    ".bz2": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.bz2", "stdlib", NATIVA, COMPLETA),
    ),
    ".tar.bz2": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
        _r(".tar.xz", "stdlib", NATIVA, COMPLETA),
    ),
    ".tbz2": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
    ),
    ".xz": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.xz", "stdlib", NATIVA, COMPLETA),
    ),
    ".tar.xz": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
        _r(".tar.bz2", "stdlib", NATIVA, COMPLETA),
    ),
    ".txz": (
        _r(".zip", "stdlib", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "stdlib", NATIVA, COMPLETA),
        _r(".tar.gz", "stdlib", NATIVA, COMPLETA),
    ),
    ".zst": (
        _r(".zip", "zstd", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar.zst", "zstd", NATIVA, COMPLETA),
    ),
    ".tar.zst": (
        _r(".zip", "zstd", NATIVA, COMPLETA),
        _r(".7z", "sevenzip", DEPENDENCIA, COMPLETA),
        _r(".tar", "zstd", NATIVA, COMPLETA),
        _r(".tar.zst", "zstd", NATIVA, COMPLETA),
    ),
    # ------------------------------- Datos -------------------------------- #
    ".json": (
        _r(".xml", "stdlib", NATIVA, PERDIDAS),
        _r(".yaml", "yaml", NATIVA, PERDIDAS),
        _r(".csv", "stdlib", NATIVA, PERDIDAS, "Solo si el JSON es una lista de objetos o de listas."),
        _r(".tsv", "stdlib", NATIVA, PERDIDAS, "Solo si el JSON es una lista de objetos o de listas."),
        _r(".toml", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
    ),
    ".xml": (
        _r(".json", "stdlib", NATIVA, PERDIDAS, "Atributos y elementos repetidos necesitan reglas; se aplican de forma fija."),
        _r(".yaml", "yaml", NATIVA, PERDIDAS),
        _r(".csv", "stdlib", NATIVA, PERDIDAS),
        _r(".tsv", "stdlib", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
    ),
    ".yaml": (
        _r(".json", "yaml", NATIVA, COMPLETA),
        _r(".xml", "yaml", NATIVA, PERDIDAS),
        _r(".toml", "yaml", NATIVA, PERDIDAS),
        _r(".txt", "yaml", NATIVA, PERDIDAS),
    ),
    ".yml": (
        _r(".json", "yaml", NATIVA, COMPLETA),
        _r(".xml", "yaml", NATIVA, PERDIDAS),
        _r(".toml", "yaml", NATIVA, PERDIDAS),
        _r(".txt", "yaml", NATIVA, PERDIDAS),
    ),
    ".toml": (
        _r(".json", "stdlib", NATIVA, COMPLETA),
        _r(".yaml", "yaml", NATIVA, COMPLETA),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
    ),
    ".ini": (
        _r(".json", "stdlib", NATIVA, PERDIDAS, "Las secciones y los valores se convierten con reglas fijas."),
        _r(".yaml", "yaml", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
    ),
    ".properties": (
        _r(".json", "stdlib", NATIVA, PERDIDAS),
        _r(".yaml", "yaml", NATIVA, PERDIDAS),
        _r(".txt", "stdlib", NATIVA, PERDIDAS),
    ),
    ".ndjson": (
        _r(".json", "stdlib", NATIVA, COMPLETA),
        _r(".csv", "stdlib", NATIVA, PERDIDAS),
        _r(".tsv", "stdlib", NATIVA, PERDIDAS),
    ),
    # ---------------------------- Código y marcado ------------------------ #
    ".xhtml": (
        _r(".html", "stdlib", NATIVA, COMPLETA),
        _r(".xml", "stdlib", NATIVA, COMPLETA),
    ),
    ".tex": (
        _r(".pdf", "pandoc", DEPENDENCIA, COMPLETA),
        _r(".txt", "pandoc", DEPENDENCIA, PERDIDAS),
    ),
    # -------------------------- Base de datos ----------------------------- #
    ".db": (
        _r(".sqlite", "stdlib", NATIVA, COMPLETA),
        _r(".sqlite3", "stdlib", NATIVA, COMPLETA),
        _r(".csv", "stdlib", NATIVA, PERDIDAS, "Una tabla por archivo."),
        _r(".json", "stdlib", NATIVA, COMPLETA),
        _r(".sql", "stdlib", NATIVA, COMPLETA),
    ),
    ".sqlite": (
        _r(".db", "stdlib", NATIVA, COMPLETA),
        _r(".sqlite3", "stdlib", NATIVA, COMPLETA),
        _r(".csv", "stdlib", NATIVA, PERDIDAS, "Una tabla por archivo."),
        _r(".json", "stdlib", NATIVA, COMPLETA),
        _r(".sql", "stdlib", NATIVA, COMPLETA),
    ),
    ".sqlite3": (
        _r(".db", "stdlib", NATIVA, COMPLETA),
        _r(".sqlite", "stdlib", NATIVA, COMPLETA),
        _r(".csv", "stdlib", NATIVA, PERDIDAS, "Una tabla por archivo."),
        _r(".json", "stdlib", NATIVA, COMPLETA),
        _r(".sql", "stdlib", NATIVA, COMPLETA),
    ),
    ".sql": (
        _r(".sqlite", "stdlib", NATIVA, COMPLETA),
        _r(".db", "stdlib", NATIVA, COMPLETA),
    ),
}

# El código fuente solo se copia a texto, Markdown o documento. Nunca a otro
# lenguaje: traducir Python a JavaScript no es cambiar de formato.
_CODE_TARGETS = (".txt", ".md", ".pdf", ".docx")
for _spec in FORMATS:
    if _spec.category != "Código" or _spec.extension in ROUTES:
        continue
    ROUTES[_spec.extension] = tuple(
        _r(
            target,
            "stdlib" if target in (".txt", ".md") else ("docx" if target == ".docx" else "stdlib"),
            NATIVA,
            COMPLETA if target in (".txt", ".md") else PERDIDAS,
            "El código va en un bloque de Markdown con su lenguaje." if target == ".md" else "",
        )
        for target in _CODE_TARGETS
    )
del _spec

# Imágenes rasterizadas menos habituales: salidas básicas y reales.
_IMAGE_EXTRAS = (
    ".jfif", ".dib", ".cur", ".apng", ".jp2", ".j2k", ".jpx", ".tga", ".dds",
    ".pcx", ".sgi", ".qoi", ".ppm", ".pgm", ".pbm", ".pnm",
)
for _ext in _IMAGE_EXTRAS:
    ROUTES.setdefault(_ext, (
        _r(".png", "pillow", NATIVA, COMPLETA),
        _r(".jpg", "pillow", NATIVA, PERDIDAS),
        _r(".webp", "pillow", NATIVA, PERDIDAS),
        _r(".pdf", "pillow", NATIVA, EXPORTACION),
    ))

# Formatos de texto plano además de TXT y MD.
_TEXT_EXTRAS = (".markdown", ".rst", ".log", ".nfo", ".srt", ".sub")
for _ext in _TEXT_EXTRAS:
    ROUTES.setdefault(_ext, (
        _r(".txt", "stdlib", NATIVA, COMPLETA),
        _r(".md", "stdlib", NATIVA, COMPLETA),
        _r(".html", "stdlib", NATIVA, COMPLETA),
        _r(".pdf", "stdlib", NATIVA, COMPLETA),
        _r(".docx", "docx", NATIVA, COMPLETA),
    ))
del _ext

# Presentaciones: todo pasa por LibreOffice (segunda fase).
_PRESENTATION_TARGETS = {
    ".pptx": (".pdf", ".ppt", ".odp"),
    ".ppt": (".pdf", ".pptx", ".odp"),
    ".odp": (".pdf", ".pptx", ".ppt"),
    ".ppsx": (".pdf", ".pptx", ".odp"),
}
for _source, _targets in _PRESENTATION_TARGETS.items():
    ROUTES[_source] = tuple(
        _r(target, "libreoffice", DEPENDENCIA, PERDIDAS, "Animaciones y transiciones pueden cambiar.")
        for target in _targets
    )
del _source, _targets

# JFIF es JPEG con otro nombre: misma matriz.
ROUTES.setdefault(".jfif", ROUTES[".jpeg"])

# 2.2.0: fuera los motores que eran un programa aparte. Solo se ofrece lo que
# hace Python, así que no hay nada que instalar y ninguna pareja depende de otro
# programa.
_EXTERNAL_ENGINES = frozenset({"libreoffice", "sevenzip", "imagemagick", "pandoc"})
ROUTES = {
    source: tuple(spec for spec in specs if spec.engine not in _EXTERNAL_ENGINES)
    for source, specs in ROUTES.items()
}
ROUTES = {source: specs for source, specs in ROUTES.items() if specs}

# 2.3.0: lectores de Python para formatos que antes pedían un programa. Son
# parejas de solo lectura: el archivo se convierte a los destinos de siempre.
_VECTOR_NOTE = "Se dibujan líneas, figuras y textos comunes; efectos raros pueden faltar."
_DOC_NOTE = (
    "Se copian texto y orden, tablas como tablas e imágenes al final; "
    "fuentes, colores y posición exacta no."
)
_LAYOUT_NOTE = (
    "Se copian textos, imágenes y su posición; las fuentes y los efectos pueden "
    "cambiar."
)
ROUTES[".zip"] = ROUTES[".zip"] + (
    _r(".7z", "7zip", NATIVA, COMPLETA, "Se extrae y se vuelve a comprimir."),
)
ROUTES[".tar"] = ROUTES[".tar"] + (
    _r(".7z", "7zip", NATIVA, COMPLETA, "Se extrae y se vuelve a comprimir."),
)
ROUTES.update({
    ".doc": (
        _r(".pdf", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
        _r(".docx", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
        _r(".odt", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
        _r(".rtf", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
        _r(".txt", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
        _r(".html", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
        _r(".md", "doc97", AVANZADA, PERDIDAS, _DOC_NOTE),
    ),
    ".xls": (
        _r(".xlsx", "xlrd", NATIVA, PERDIDAS, "Valores y textos; no las macros."),
        _r(".ods", "xlrd", NATIVA, PERDIDAS, "Valores y textos; no las macros."),
        _r(".csv", "xlrd", NATIVA, PERDIDAS, "Una hoja por archivo."),
        _r(".tsv", "xlrd", NATIVA, PERDIDAS, "Una hoja por archivo."),
        _r(".pdf", "xlrd", NATIVA, EXPORTACION, "Se exporta el texto de cada hoja."),
        _r(".html", "xlrd", NATIVA, PERDIDAS),
    ),
    ".xlsb": (
        _r(".xlsx", "pyxlsb", NATIVA, PERDIDAS, "Valores y textos; no las macros."),
        _r(".ods", "pyxlsb", NATIVA, PERDIDAS, "Valores y textos; no las macros."),
        _r(".csv", "pyxlsb", NATIVA, PERDIDAS, "Una hoja por archivo."),
        _r(".tsv", "pyxlsb", NATIVA, PERDIDAS, "Una hoja por archivo."),
        _r(".pdf", "pyxlsb", NATIVA, EXPORTACION, "Se exporta el texto de cada hoja."),
    ),
    ".pptx": (
        _r(".pdf", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".txt", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".md", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".html", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
    ),
    ".ppsx": (
        _r(".pdf", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".txt", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".md", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".html", "pptx", NATIVA, PERDIDAS, _LAYOUT_NOTE),
    ),
    ".odp": (
        _r(".pdf", "stdlib", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".txt", "stdlib", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".md", "stdlib", NATIVA, PERDIDAS, _LAYOUT_NOTE),
        _r(".html", "stdlib", NATIVA, PERDIDAS, _LAYOUT_NOTE),
    ),
    ".7z": (
        _r(".zip", "py7zr", NATIVA, COMPLETA),
        _r(".tar", "py7zr", NATIVA, COMPLETA),
        _r(".tar.gz", "py7zr", NATIVA, COMPLETA),
        _r(".tar.xz", "py7zr", NATIVA, COMPLETA),
    ),
    ".svg": (
        _r(".pdf", "svglib", NATIVA, EXPORTACION, "Se dibuja el vector en una página PDF."),
    ),
    ".rar": (
        _r(".zip", "7zip", NATIVA, COMPLETA, "Se extrae y se vuelve a comprimir."),
        _r(".7z", "7zip", NATIVA, COMPLETA, "Se extrae y se vuelve a comprimir."),
        _r(".tar", "7zip", NATIVA, COMPLETA, "Se extrae y se vuelve a comprimir."),
        _r(".tar.gz", "7zip", NATIVA, COMPLETA, "Se extrae y se vuelve a comprimir."),
    ),
    ".tex": (
        _r(".docx", "pandoc", AVANZADA, PERDIDAS, "Se copian títulos, listas, tablas y "
           "ecuaciones; el diseño de la página no."),
        _r(".txt", "pandoc", AVANZADA, PERDIDAS),
        _r(".md", "pandoc", AVANZADA, PERDIDAS),
        _r(".html", "pandoc", AVANZADA, PERDIDAS),
    ),
    ".emf": (
        _r(".pdf", "vector", NATIVA, EXPORTACION, _VECTOR_NOTE),
        _r(".png", "vector", NATIVA, EXPORTACION, _VECTOR_NOTE),
    ),
    ".wmf": (
        _r(".pdf", "vector", NATIVA, EXPORTACION, _VECTOR_NOTE),
        _r(".png", "vector", NATIVA, EXPORTACION, _VECTOR_NOTE),
    ),
})

# ------------------------------ 3.0.0: audio y vídeo ----------------------- #
_AUDIO_FORMATS = (
    ".mp3", ".wav", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".wma",
    ".aiff", ".ac3", ".mka", ".amr",
)
_VIDEO_FORMATS = (
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".mpg",
    ".mpeg", ".m4v", ".3gp",
)
_LOSSLESS_AUDIO = {".wav", ".flac", ".aiff"}
_AUDIO_REENCODE = "Se vuelve a codificar; puede perder calidad respecto al original."
_AUDIO_LOSSLESS = "Se conserva el audio decodificado; no recupera calidad perdida."
_VIDEO_REENCODE = "Se recodifican imagen y sonido; puede perder calidad."
_AUDIO_EXTRACT = "Se extrae la pista de audio; la imagen no se incluye."
_GIF_NOTE = "GIF animado sin audio: hasta 12 imágenes por segundo y 480 píxeles de ancho."
_GIF_VIDEO_NOTE = "El GIF no tiene audio y se pasa a velocidad constante."

for _source in _AUDIO_FORMATS:
    ROUTES[_source] = tuple(
        _r(
            _target,
            "pyav",
            NATIVA,
            COMPLETA if _target in _LOSSLESS_AUDIO else PERDIDAS,
            _AUDIO_LOSSLESS if _target in _LOSSLESS_AUDIO else _AUDIO_REENCODE,
        )
        for _target in _AUDIO_FORMATS
        if _target != _source
    )
for _source in _VIDEO_FORMATS:
    ROUTES[_source] = (
        tuple(
            _r(_target, "pyav", NATIVA, PERDIDAS, _VIDEO_REENCODE)
            for _target in _VIDEO_FORMATS
            if _target != _source
        )
        + tuple(
            _r(
                _target,
                "pyav",
                NATIVA,
                COMPLETA if _target in _LOSSLESS_AUDIO else PERDIDAS,
                _AUDIO_EXTRACT,
            )
            for _target in _AUDIO_FORMATS
        )
        + (_r(".gif", "pyav", NATIVA, EXPORTACION, _GIF_NOTE),)
    )
ROUTES[".gif"] = ROUTES.get(".gif", ()) + tuple(
    _r(_target, "pyav", NATIVA, PERDIDAS, _GIF_VIDEO_NOTE)
    for _target in (".mp4", ".webm", ".mkv", ".mov")
)
del _source

# Formatos que se pueden extraer pero no convertir.
_NOT_CONVERTIBLE: dict[str, str] = {
    ".ppt": "PowerPoint 97-2003 necesita LibreOffice. Esta versión no usa programas externos.",
    ".eps": "EPS necesita Ghostscript o ImageMagick. Esta versión no usa programas externos.",
    ".mobi": "Los libros MOBI necesitan Kindle o Calibre; no se pueden leer aquí.",
    ".djvu": "Los documentos DJVU necesitan un visor externo; no se pueden leer aquí.",
    ".cab": "Los archivos CAB solo se pueden extraer; no hay motor para crearlos.",
    ".iso": "Las imágenes ISO se montan o se extraen; no se convierten a otro comprimido.",
}


def routes_for(source: str) -> tuple[RouteSpec, ...]:
    return ROUTES.get(source.lower(), ())


def route_spec(source: str, target: str) -> RouteSpec | None:
    source, target = source.lower(), target.lower()
    for spec in ROUTES.get(source, ()):
        if spec.target == target:
            return spec
    return None


def targets_for(source: str) -> list[str]:
    """Destinos declarados para un formato, sin mirar si el motor está listo."""
    return [spec.target for spec in routes_for(source)]


def describes(source: str, target: str) -> str:
    spec = route_spec(source, target)
    if spec is None:
        return ""
    return f"{spec.kind} · {spec.engine_label}"


def not_convertible_reason(source: str) -> str:
    return _NOT_CONVERTIBLE.get(source.lower(), "")


def declared_pairs() -> int:
    return sum(len(specs) for specs in ROUTES.values())


__all__ = [
    "COMPLETA", "DEPENDENCIA", "EXPORTACION", "NATIVA", "PERDIDAS",
    "ENGINES", "FORMATS", "FORMATS_BY_EXTENSION", "ROUTES", "CATEGORY_ORDER",
    "FormatSpec", "RouteSpec", "declared_pairs", "describes", "engine_ready",
    "format_spec", "not_convertible_reason", "route_spec", "routes_for",
    "targets_for",
]
