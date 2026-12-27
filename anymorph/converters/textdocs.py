"""Conversiones de texto, código y documentos."""

from __future__ import annotations

import html
import importlib.util
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable

from ..paths import extension_of
from . import ConversionError, register_spec

_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

# Archivos de datos: sus conversiones viven en el módulo de bases de datos.
_DATA_EXTENSIONS = (".csv", ".tsv", ".json")

_FENCE = "```"


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


# --------------------------------------------------------------------------- #
# Texto plano
# --------------------------------------------------------------------------- #


def read_text(path: Path) -> str:
    """Lee un archivo de texto probando codificaciones habituales."""
    data = path.read_bytes()
    if not data:
        return ""
    if b"\x00" in data[:4096]:
        raise ConversionError("El archivo parece binario y no se puede tratar como texto.")
    for encoding in _ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def write_text(path: Path, text: str) -> None:
    """Escribe texto en UTF-8 con saltos de línea LF."""
    path.write_text(text, encoding="utf-8", newline="\n")


def _normalize(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def convert_plain_text(source: Path, destination: Path) -> list[Path]:
    write_text(destination, read_text(source))
    return [destination]


# --------------------------------------------------------------------------- #
# Markdown
# --------------------------------------------------------------------------- #


def _inline(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', escaped)
    return escaped


_HTML_DOCUMENT = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ margin: 0 auto; max-width: 46rem; padding: 2rem 1.25rem 4rem;
         font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
         line-height: 1.6; color: #1f2328; background: #ffffff; }}
  h1, h2, h3, h4, h5, h6 {{ line-height: 1.25; margin: 2rem 0 .75rem; }}
  h1 {{ font-size: 2rem; border-bottom: 1px solid #d8dee4; padding-bottom: .3rem; }}
  h2 {{ font-size: 1.5rem; border-bottom: 1px solid #d8dee4; padding-bottom: .3rem; }}
  code {{ background: #f0f1f3; border-radius: 4px; padding: .15em .35em;
          font-family: "Cascadia Code", Consolas, "Courier New", monospace; font-size: .92em; }}
  pre {{ background: #f6f8fa; border-radius: 6px; padding: 1rem; overflow-x: auto; }}
  pre code {{ background: none; padding: 0; }}
  blockquote {{ margin: 1rem 0; padding: .25rem 1rem; border-left: 4px solid #d0d7de; color: #57606a; }}
  a {{ color: #0969da; }}
  hr {{ border: none; border-top: 1px solid #d8dee4; margin: 2rem 0; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid #d8dee4; padding: .45rem .7rem; text-align: left; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def markdown_to_html(text: str, title: str = "Documento") -> str:
    """Conversión de Markdown a HTML para los elementos habituales."""
    lines = _normalize(text).split("\n")
    body: list[str] = []
    paragraph: list[str] = []
    open_list: str | None = None
    index = 0

    def flush_paragraph() -> None:
        if paragraph:
            body.append("<p>" + _inline(" ".join(paragraph)) + "</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal open_list
        if open_list:
            body.append(f"</{open_list}>")
            open_list = None

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith(_FENCE):
            flush_paragraph()
            close_list()
            language = stripped[len(_FENCE):].strip()
            index += 1
            code: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith(_FENCE):
                code.append(lines[index])
                index += 1
            index += 1
            class_attribute = f' class="language-{html.escape(language)}"' if language else ""
            body.append(f"<pre><code{class_attribute}>{html.escape(chr(10).join(code))}</code></pre>")
            continue

        if not stripped:
            flush_paragraph()
            close_list()
            index += 1
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            flush_paragraph()
            close_list()
            level = len(heading.group(1))
            body.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            index += 1
            continue

        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            flush_paragraph()
            close_list()
            body.append("<hr>")
            index += 1
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            close_list()
            quote = stripped.lstrip(">").strip()
            body.append(f"<blockquote><p>{_inline(quote)}</p></blockquote>")
            index += 1
            continue

        bullet = re.match(r"^[-*+]\s+(.*)$", stripped)
        ordered = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if bullet or ordered:
            flush_paragraph()
            kind = "ul" if bullet else "ol"
            if open_list != kind:
                close_list()
                body.append(f"<{kind}>")
                open_list = kind
            item = (bullet or ordered).group(1)
            body.append(f"<li>{_inline(item)}</li>")
            index += 1
            continue

        close_list()
        paragraph.append(stripped)
        index += 1

    flush_paragraph()
    close_list()
    return _HTML_DOCUMENT.format(title=html.escape(title), body="\n".join(body))


def markdown_to_text(text: str) -> str:
    """Markdown a texto plano legible."""
    output: list[str] = []
    for line in _normalize(text).split("\n"):
        stripped = line.strip()
        if stripped.startswith(_FENCE):
            continue
        heading = re.match(r"^#{1,6}\s+(.*)$", stripped)
        if heading:
            output.append(heading.group(1))
            continue
        bullet = re.match(r"^[-*+]\s+(.*)$", stripped)
        if bullet:
            output.append("• " + bullet.group(1))
            continue
        if stripped.startswith(">"):
            output.append(stripped.lstrip(">").strip())
            continue
        output.append(line)
    joined = "\n".join(output)
    joined = re.sub(r"`([^`]+)`", r"\1", joined)
    joined = re.sub(r"\*\*(.+?)\*\*", r"\1", joined)
    joined = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", joined)
    joined = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"\1 (\2)", joined)
    return joined


def html_to_text(markup: str) -> str:
    """Extrae texto legible de un documento HTML."""

    class Extractor(HTMLParser):
        BLOCKS = {
            "p", "div", "section", "article", "header", "footer", "main", "aside",
            "blockquote", "pre", "figure", "figcaption", "table", "ul", "ol", "h1",
            "h2", "h3", "h4", "h5", "h6", "title", "head",
        }

        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.parts: list[str] = []
            self._skip = 0

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style"):
                self._skip += 1
            elif tag == "br":
                self.parts.append("\n")
            elif tag == "li":
                self.parts.append("\n• ")
            elif tag in self.BLOCKS:
                self.parts.append("\n")
            elif tag in ("td", "th"):
                self.parts.append("\t")

        def handle_endtag(self, tag):
            if tag in ("script", "style"):
                self._skip = max(0, self._skip - 1)
            elif tag in self.BLOCKS:
                self.parts.append("\n")

        def handle_data(self, data):
            if not self._skip:
                self.parts.append(data)

    parser = Extractor()
    parser.feed(markup)
    parser.close()
    raw = "".join(parser.parts).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n")]
    compact: list[str] = []
    for line in lines:
        if not line and compact and compact[-1] == "":
            continue
        compact.append(line)
    return "\n".join(compact).strip()


class _MarkdownExtractor(HTMLParser):
    """Convierte HTML en Markdown para los elementos habituales."""

    _HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
    _BLOCKS = {
        "p", "div", "section", "article", "header", "footer", "main", "aside",
        "blockquote", "figure", "figcaption", "table", "thead", "tbody", "tr",
        "dl", "dt", "dd", "li", "title", "head", "br", "pre", "hr",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self.buffer: list[str] = []
        self.prefix = ""
        self.skip = 0
        self.pre_depth = 0
        self.pre: list[str] = []
        self.quote = 0
        self.ordered: list[int] = []
        self.href: str | None = None

    def flush(self) -> None:
        text = "".join(self.buffer).strip()
        self.buffer.clear()
        prefix, self.prefix = self.prefix, ""
        if not text:
            return
        if self.quote and not prefix:
            prefix = "> " * self.quote
        self.lines.append(prefix + text)

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "pre":
            self.flush()
            self.pre_depth += 1
        elif tag == "br":
            self.flush()
        elif tag == "hr":
            self.flush()
            self.lines.append("---")
        elif tag in self._HEADINGS:
            self.flush()
            self.prefix = "#" * self._HEADINGS[tag] + " "
        elif tag == "blockquote":
            self.flush()
            self.quote += 1
        elif tag == "ul":
            self.flush()
            self.ordered.append(-1)  # -1: lista con viñetas
        elif tag == "ol":
            self.flush()
            self.ordered.append(0)  # 0: lista numerada
        elif tag == "li":
            self.flush()
            if self.ordered and self.ordered[-1] >= 0:
                self.ordered[-1] += 1
                self.prefix = f"{self.ordered[-1]}. "
            else:
                self.prefix = "- "
        elif tag in ("strong", "b"):
            self.buffer.append("**")
        elif tag in ("em", "i"):
            self.buffer.append("*")
        elif tag == "code":
            self.buffer.append("`")
        elif tag == "a":
            self.href = dict(attrs).get("href") or None
            self.buffer.append("[")
        elif tag in self._BLOCKS:
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == "pre":
            self.pre_depth = max(0, self.pre_depth - 1)
            block = "".join(self.pre).strip("\n")
            self.pre.clear()
            if block:
                self.lines.append("```\n" + block + "\n```")
        elif tag in ("strong", "b"):
            self.buffer.append("**")
        elif tag in ("em", "i"):
            self.buffer.append("*")
        elif tag == "code":
            self.buffer.append("`")
        elif tag == "a":
            self.buffer.append(f"]({self.href})" if self.href else "]")
            self.href = None
        elif tag in ("ul", "ol"):
            self.flush()
            if self.ordered:
                self.ordered.pop()
        elif tag == "blockquote":
            self.flush()
            self.quote = max(0, self.quote - 1)
        elif tag in self._BLOCKS or tag in self._HEADINGS:
            self.flush()

    def handle_data(self, data):
        if self.skip:
            return
        if self.pre_depth:
            self.pre.append(data)
            return
        self.buffer.append(re.sub(r"\s+", " ", data))


def html_to_markdown(markup: str) -> str:
    """HTML a Markdown conservando títulos, listas, enlaces y negritas."""
    parser = _MarkdownExtractor()
    parser.feed(markup)
    parser.close()
    parser.flush()
    text = re.sub(r"\n{3,}", "\n\n", "\n\n".join(parser.lines)).strip()
    return text + "\n" if text else ""


# Etiqueta de lenguaje para el bloque de Markdown.
_CODE_LANGUAGES = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript", ".jsx": "jsx",
    ".ts": "typescript", ".tsx": "tsx", ".rb": "ruby", ".cs": "csharp",
    ".sh": "bash", ".ps1": "powershell", ".bat": "batch", ".kt": "kotlin",
    ".php": "php", ".rs": "rust", ".vb": "vbnet", ".pl": "perl", ".yml": "yaml",
    ".toml": "toml", ".ino": "arduino", ".md": "markdown",
}


def code_to_markdown(source: Path, destination: Path) -> list[Path]:
    """Mete el código en un bloque de Markdown, sin cambiar su contenido."""
    extension = extension_of(source)
    text = _normalize(read_text(source)).rstrip("\n")
    fence = _FENCE
    while fence in text:
        fence += "`"
    language = _CODE_LANGUAGES.get(extension, extension.lstrip("."))
    write_text(destination, f"{fence}{language}\n{text}\n{fence}\n")
    return [destination]


# --------------------------------------------------------------------------- #
# PDF (escritura sin dependencias)
# --------------------------------------------------------------------------- #

_PAGE_WIDTH = 595.28
_PAGE_HEIGHT = 841.89
_MARGIN = 56.0
_FONT_SIZE = 11.0
_LINE_HEIGHT = 15.0
_MAX_CHARS = 92
_LINES_PER_PAGE = int((_PAGE_HEIGHT - 2 * _MARGIN) // _LINE_HEIGHT)


def _wrap_text(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for raw in _normalize(text).split("\n"):
        expanded = raw.expandtabs(4).rstrip()
        if not expanded.strip():
            lines.append("")
            continue
        current = ""
        for word in expanded.split(" "):
            while len(word) > width:
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:width])
                word = word[width:]
            candidate = f"{current} {word}".strip() if current else word
            if len(candidate) <= width:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def _pdf_escape(text: str) -> bytes:
    cleaned = "".join(char if char.isprintable() or char == " " else " " for char in text)
    payload = cleaned.encode("cp1252", errors="replace")
    return (
        payload.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    )


class _PdfBuilder:
    """Generador mínimo de PDF con texto en Helvetica."""

    def __init__(self) -> None:
        self.objects: list[bytes] = []

    def add(self, body: bytes) -> int:
        self.objects.append(body)
        return len(self.objects)

    def render(self, root: int) -> bytes:
        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0] * (len(self.objects) + 1)
        for number, body in enumerate(self.objects, start=1):
            offsets[number] = len(output)
            output += f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
        xref_offset = len(output)
        total = len(self.objects) + 1
        output += f"xref\n0 {total}\n".encode("ascii")
        output += b"0000000000 65535 f \n"
        for number in range(1, total):
            output += f"{offsets[number]:010d} 00000 n \n".encode("ascii")
        output += (
            f"trailer\n<< /Size {total} /Root {root} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
        return bytes(output)


def text_to_pdf(source: Path, destination: Path) -> list[Path]:
    text = read_text(source)
    lines = _wrap_text(text, _MAX_CHARS) or [""]
    pages = [
        lines[start:start + _LINES_PER_PAGE]
        for start in range(0, len(lines), _LINES_PER_PAGE)
    ] or [[""]]

    builder = _PdfBuilder()
    catalog = builder.add(b"<< /Type /Catalog /Pages 2 0 R >>")
    pages_object = builder.add(b"")  # se rellena cuando se conocen las páginas
    font = builder.add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )

    page_numbers: list[int] = []
    for page_lines in pages:
        commands = [
            b"BT",
            f"/F1 {_FONT_SIZE:g} Tf".encode("ascii"),
            f"{_LINE_HEIGHT:g} TL".encode("ascii"),
            f"{_MARGIN:g} {_PAGE_HEIGHT - _MARGIN - _FONT_SIZE:.2f} Td".encode("ascii"),
        ]
        for position, line in enumerate(page_lines):
            if position:
                commands.append(b"T*")
            commands.append(b"(" + _pdf_escape(line) + b") Tj")
        commands.append(b"ET")
        stream = b"\n".join(commands) + b"\n"
        content = builder.add(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"endstream"
        )
        page = builder.add(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_WIDTH:g} {_PAGE_HEIGHT:g}] "
                f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>"
            ).encode("ascii")
        )
        page_numbers.append(page)

    builder.objects[pages_object - 1] = (
        f"<< /Type /Pages /Count {len(page_numbers)} /Kids "
        f"[{' '.join(f'{number} 0 R' for number in page_numbers)}] >>"
    ).encode("ascii")

    destination.write_bytes(builder.render(catalog))
    return [destination]


def extract_text_from_pdf(source: Path) -> str:
    """Extrae texto de un PDF usando PyQt6.QtPdf, pypdf o descompresión directa de streams."""
    # 1. PyQt6.QtPdf (rápido y nativo en la instalación)
    try:
        from PyQt6.QtPdf import QPdfDocument
        import gc

        doc = QPdfDocument(None)
        doc.load(str(source))
        count = doc.pageCount()
        chunks: list[str] = []
        for i in range(count):
            page_text = doc.getAllText(i).text()
            if page_text and page_text.strip():
                chunks.append(page_text.strip())
        doc.close()
        del doc
        gc.collect()
        if chunks:
            return "\n\n".join(chunks).strip()
    except Exception:
        pass

    # 2. pypdf (si está disponible)
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(source))
        if reader.is_encrypted:
            raise ConversionError("El PDF está protegido con contraseña.")
        chunks = []
        for page in reader.pages:
            extracted = (page.extract_text() or "").strip()
            if extracted:
                chunks.append(extracted)
        if chunks:
            return "\n\n".join(chunks).strip()
    except ConversionError:
        raise
    except Exception:
        pass

    # 3. FlateDecode / streams regex fallback
    try:
        import zlib

        data = source.read_bytes()
        chunks = []
        for match in re.finditer(b"stream[\r\n]+(.*?)[\r\n]+endstream", data, re.DOTALL):
            raw_stream = match.group(1)
            try:
                decompressed = zlib.decompress(raw_stream)
                text_matches = re.findall(rb"\((.*?)\)\s*T[jJ]", decompressed)
                for tm in text_matches:
                    t_str = tm.decode("latin-1", errors="ignore").strip()
                    if t_str:
                        chunks.append(t_str)
            except Exception:
                continue
        if chunks:
            return "\n".join(chunks).strip()
    except Exception:
        pass

    raise ConversionError(
        "El PDF no contiene texto extraíble (puede ser un documento escaneado o protegido)."
    )


def pdf_to_text(source: Path, destination: Path) -> list[Path]:
    text = extract_text_from_pdf(source)
    write_text(destination, text + "\n")
    return [destination]


def extract_text_from_rtf(source: Path) -> str:
    """Extrae texto limpio de un archivo RTF."""
    raw = read_text(source)

    def _repl_hex(m):
        try:
            return bytes.fromhex(m.group(1)).decode("cp1252")
        except Exception:
            return ""

    raw = re.sub(r"\\\'([0-9a-fA-F]{2})", _repl_hex, raw)

    def _repl_u(m):
        val = int(m.group(1))
        if val < 0:
            val += 65536
        try:
            return chr(val)
        except Exception:
            return ""

    raw = re.sub(r"\\u(-?\d+)\??", _repl_u, raw)

    out: list[str] = []
    i = 0
    n = len(raw)
    skip_depth = 0
    stack: list[bool] = []

    while i < n:
        c = raw[i]
        if c == "{":
            rest = raw[i + 1 : i + 20].lstrip()
            is_skip = any(
                rest.startswith(k)
                for k in (r"\fonttbl", r"\colortbl", r"\stylesheet", r"\info", r"\*")
            )
            stack.append(is_skip)
            if is_skip:
                skip_depth += 1
            i += 1
        elif c == "}":
            if stack:
                if stack.pop():
                    skip_depth -= 1
            i += 1
        elif c == "\\":
            if i + 1 < n and raw[i + 1] in ("{", "}", "\\"):
                if skip_depth == 0:
                    out.append(raw[i + 1])
                i += 2
                continue
            j = i + 1
            while j < n and raw[j].isalpha():
                j += 1
            word = raw[i + 1 : j]
            k = j
            if k < n and (raw[k] == "-" or raw[k].isdigit()):
                k += 1
                while k < n and raw[k].isdigit():
                    k += 1
            if k < n and raw[k] == " ":
                k += 1
            i = k
            if skip_depth == 0:
                if word in ("par", "line"):
                    out.append("\n")
                elif word == "tab":
                    out.append("\t")
        else:
            if skip_depth == 0:
                out.append(c)
            i += 1

    cleaned = "".join(out)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if not cleaned:
        raise ConversionError("El archivo RTF no contiene texto extraíble.")
    return cleaned


def extract_text_from_doc(source: Path) -> str:
    """Extrae texto de documentos binarios de Microsoft Word 97-2003 (.doc)."""
    data = source.read_bytes()
    texts: list[str] = []
    utf16_runs = re.findall(b"(?:[\x20-\x7e\xa0-\xff\n\r\t]\x00){4,}", data)
    for run in utf16_runs:
        try:
            s = run.decode("utf-16le", errors="ignore").strip()
            if len(s) > 3 and not all(c.isalnum() for c in s[:10] if len(s) > 10):
                texts.append(s)
            elif len(s) > 5:
                texts.append(s)
        except Exception:
            pass
    if not texts:
        ascii_runs = re.findall(b"[\x20-\x7e\n\r\t]{8,}", data)
        for run in ascii_runs:
            s = run.decode("latin-1", errors="ignore").strip()
            if s and not s.startswith("Microsoft"):
                texts.append(s)
    result = "\n\n".join(texts).strip()
    if not result:
        raise ConversionError(
            "No se pudo extraer texto legible del documento DOC binario (puede estar protegido o dañado)."
        )
    return result


def text_string_to_pdf(text: str, destination: Path, title: str = "") -> list[Path]:
    """Genera un archivo PDF a partir de una cadena de texto."""
    lines = _wrap_text(text, _MAX_CHARS) or [""]
    pages = [
        lines[start : start + _LINES_PER_PAGE]
        for start in range(0, len(lines), _LINES_PER_PAGE)
    ] or [[""]]

    builder = _PdfBuilder()
    catalog = builder.add(b"<< /Type /Catalog /Pages 2 0 R >>")
    pages_object = builder.add(b"")
    font = builder.add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )

    page_numbers: list[int] = []
    for page_lines in pages:
        commands = [
            b"BT",
            f"/F1 {_FONT_SIZE:g} Tf".encode("ascii"),
            f"{_LINE_HEIGHT:g} TL".encode("ascii"),
            f"{_MARGIN:g} {_PAGE_HEIGHT - _MARGIN - _FONT_SIZE:.2f} Td".encode("ascii"),
        ]
        for position, line in enumerate(page_lines):
            if position:
                commands.append(b"T*")
            commands.append(b"(" + _pdf_escape(line) + b") Tj")
        commands.append(b"ET")
        stream = b"\n".join(commands) + b"\n"
        content = builder.add(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"endstream"
        )
        page = builder.add(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_WIDTH:g} {_PAGE_HEIGHT:g}] "
                f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>"
            ).encode("ascii")
        )
        page_numbers.append(page)

    builder.objects[pages_object - 1] = (
        f"<< /Type /Pages /Count {len(page_numbers)} /Kids "
        f"[{' '.join(f'{number} 0 R' for number in page_numbers)}] >>"
    ).encode("ascii")

    destination.write_bytes(builder.render(catalog))
    return [destination]


def text_string_to_docx(text: str, destination: Path) -> list[Path]:
    """Genera un archivo DOCX a partir de una cadena de texto estructurada."""
    try:
        import docx
    except ImportError as exc:
        raise ConversionError("Requiere el paquete python-docx (pip install python-docx).") from exc

    document = docx.Document()
    for kind, payload in _text_blocks(text):
        if kind == "heading":
            level, title = payload  # type: ignore[misc]
            document.add_heading(title, level=min(max(int(level), 1), 9))
        elif kind == "bullet":
            _add_runs(document.add_paragraph(style="List Bullet"), str(payload))
        elif kind == "number":
            _add_runs(document.add_paragraph(style="List Number"), str(payload))
        elif kind == "code":
            paragraph = document.add_paragraph()
            run = paragraph.add_run(str(payload))
            run.font.name = "Consolas"
        else:
            _add_runs(document.add_paragraph(), str(payload))

    try:
        document.save(str(destination))
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el DOCX: {exc}") from exc
    return [destination]


def text_string_to_odt(text: str, destination: Path, title: str = "") -> list[Path]:
    """Genera un archivo OpenDocument (.odt) en Python puro con estándar ODF 1.3."""
    manifest = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">\n'
        ' <manifest:file-entry manifest:full-path="/" manifest:version="1.3" manifest:media-type="application/vnd.oasis.opendocument.text"/>\n'
        ' <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>\n'
        '</manifest:manifest>'
    )

    body_parts: list[str] = []
    for line in text.splitlines():
        line_s = line.strip()
        if not line_s:
            body_parts.append('<text:p text:style-name="Standard"/>')
        elif line_s.startswith("# "):
            body_parts.append(f'<text:h text:outline-level="1">{html.escape(line_s[2:].strip())}</text:h>')
        elif line_s.startswith("## "):
            body_parts.append(f'<text:h text:outline-level="2">{html.escape(line_s[3:].strip())}</text:h>')
        elif line_s.startswith("### "):
            body_parts.append(f'<text:h text:outline-level="3">{html.escape(line_s[4:].strip())}</text:h>')
        elif line_s.startswith("- ") or line_s.startswith("* "):
            body_parts.append(f'<text:p text:style-name="List_20_1">{html.escape(line_s[2:].strip())}</text:p>')
        else:
            body_parts.append(f'<text:p>{html.escape(line)}</text:p>')

    content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.3">\n'
        ' <office:body>\n'
        '  <office:text>\n'
        + "\n".join(body_parts) + "\n"
        '  </office:text>\n'
        ' </office:body>\n'
        '</office:document-content>'
    )

    try:
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "mimetype",
                b"application/vnd.oasis.opendocument.text",
                compress_type=zipfile.ZIP_STORED,
            )
            zf.writestr("META-INF/manifest.xml", manifest.encode("utf-8"))
            zf.writestr("content.xml", content.encode("utf-8"))
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el archivo ODT: {exc}") from exc
    return [destination]


def text_string_to_rtf(text: str, destination: Path, title: str = "") -> list[Path]:
    """Genera un documento RTF estándar con soporte completo de codificación."""
    lines = [r"{\rtf1\ansi\deff0{\fonttbl{\f0 Segoe UI;}{\f1 Consolas;}}\fs22\f0 "]
    for line in text.splitlines():
        line_s = line.strip()
        if not line_s:
            lines.append(r"\par ")
            continue

        def _rtf_char(c: str) -> str:
            if c == "\\":
                return r"\\"
            if c == "{":
                return r"\{"
            if c == "}":
                return r"\}"
            code = ord(c)
            if code > 127:
                val = code if code < 32768 else code - 65536
                return f"\\u{val}?"
            return c

        escaped = "".join(_rtf_char(c) for c in line)
        if line_s.startswith("# "):
            esc_title = "".join(_rtf_char(c) for c in line_s[2:].strip())
            lines.append(f"\\b\\fs32 {esc_title}\\fs22\\b0\\par ")
        elif line_s.startswith("## "):
            esc_title = "".join(_rtf_char(c) for c in line_s[3:].strip())
            lines.append(f"\\b\\fs28 {esc_title}\\fs22\\b0\\par ")
        elif line_s.startswith("### "):
            esc_title = "".join(_rtf_char(c) for c in line_s[4:].strip())
            lines.append(f"\\b\\fs24 {esc_title}\\fs22\\b0\\par ")
        else:
            lines.append(f"{escaped}\\par ")
    lines.append(r"}")
    try:
        destination.write_text("".join(lines), encoding="ascii", errors="replace")
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el archivo RTF: {exc}") from exc
    return [destination]


def text_string_to_html(text: str, destination: Path, title: str = "") -> list[Path]:
    destination.write_text(
        markdown_to_html(text, title=title or destination.stem),
        encoding="utf-8",
    )
    return [destination]


def text_string_to_markdown(text: str, destination: Path) -> list[Path]:
    write_text(destination, text if text.endswith("\n") else text + "\n")
    return [destination]


def text_string_to_plain(text: str, destination: Path) -> list[Path]:
    clean = markdown_to_text(text) if ("#" in text or "**" in text or "- " in text) else text
    write_text(destination, clean if clean.endswith("\n") else clean + "\n")
    return [destination]


def extract_document_text(source: Path) -> str:
    """Extrae el contenido textual estructurado de cualquier formato de documento admitido."""
    ext = extension_of(source)
    if ext == ".pdf":
        return extract_text_from_pdf(source)
    if ext == ".docx":
        chunks = []
        for kind, payload in _docx_blocks(source):
            if kind == "heading":
                level, title = payload  # type: ignore[misc]
                chunks.append("#" * min(max(int(level), 1), 6) + f" {title}")
            elif kind == "bullet":
                chunks.append(f"- {payload}")
            elif kind == "number":
                chunks.append(f"1. {payload}")
            elif kind == "quote":
                chunks.append(f"> {payload}")
            elif kind == "table":
                for row in payload:  # type: ignore[union-attr]
                    chunks.append(" | ".join(row))
            else:
                chunks.append(str(payload))
            chunks.append("")
        return "\n".join(chunks).strip()
    if ext == ".odt":
        import tempfile
        tmp = Path(tempfile.mktemp(suffix=".txt"))
        odt_to_text(source, tmp)
        t = tmp.read_text(encoding="utf-8")
        try:
            tmp.unlink()
        except OSError:
            pass
        return t
    if ext == ".epub":
        import tempfile
        tmp = Path(tempfile.mktemp(suffix=".txt"))
        epub_to_text(source, tmp)
        t = tmp.read_text(encoding="utf-8")
        try:
            tmp.unlink()
        except OSError:
            pass
        return t
    if ext == ".rtf":
        return extract_text_from_rtf(source)
    if ext == ".doc":
        from . import doc97

        return doc97.to_text(doc97.read(source))
    if ext in (".html", ".htm"):
        return html_to_text(read_text(source))
    if ext in (".md", ".markdown"):
        return read_text(source)
    return read_text(source)


def convert_document(source: Path, destination: Path) -> list[Path]:
    """Conversor universal entre formatos de documento, texto y código."""
    src_ext = extension_of(source)
    dst_ext = extension_of(destination)

    if src_ext == ".doc":
        from . import doc97

        return doc97.convert(source, destination)

    # Delegación rápida para DOCX si se preservan formateos especializados
    if src_ext == ".docx":
        if dst_ext == ".txt":
            return docx_to_text(source, destination)
        if dst_ext in (".md", ".markdown"):
            return docx_to_markdown(source, destination)
        if dst_ext in (".html", ".htm"):
            return docx_to_html(source, destination)

    text = extract_document_text(source)
    if not text.strip():
        raise ConversionError(f"No se pudo extraer contenido del archivo {source.name}.")

    if dst_ext == ".pdf":
        return text_string_to_pdf(text, destination, title=source.stem)
    if dst_ext == ".docx":
        return text_string_to_docx(text, destination)
    if dst_ext == ".odt":
        return text_string_to_odt(text, destination, title=source.stem)
    if dst_ext == ".rtf":
        return text_string_to_rtf(text, destination, title=source.stem)
    if dst_ext in (".html", ".htm"):
        return text_string_to_html(text, destination, title=source.stem)
    if dst_ext in (".md", ".markdown"):
        return text_string_to_markdown(text, destination)
    if dst_ext == ".txt":
        return text_string_to_plain(text, destination)
    if dst_ext == ".epub":
        return text_string_to_epub(text, destination, title=source.stem)

    write_text(destination, text)
    return [destination]


# --------------------------------------------------------------------------- #
# DOCX
# --------------------------------------------------------------------------- #


def _text_blocks(text: str) -> list[tuple[str, object]]:
    """Bloques lógicos de un texto con marcas tipo Markdown."""
    blocks: list[tuple[str, object]] = []
    paragraph: list[str] = []
    index = 0
    lines = _normalize(text).split("\n")

    def flush() -> None:
        if paragraph:
            blocks.append(("para", " ".join(paragraph)))
            paragraph.clear()

    while index < len(lines):
        raw = lines[index]
        stripped = raw.strip()

        if stripped.startswith(_FENCE):
            flush()
            index += 1
            code: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith(_FENCE):
                code.append(lines[index])
                index += 1
            index += 1
            blocks.append(("code", "\n".join(code)))
            continue

        if not stripped:
            flush()
            index += 1
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            flush()
            blocks.append(("heading", (len(heading.group(1)), heading.group(2).strip())))
            index += 1
            continue

        bullet = re.match(r"^[-*+]\s+(.*)$", stripped)
        if bullet:
            flush()
            blocks.append(("bullet", bullet.group(1).strip()))
            index += 1
            continue

        ordered = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if ordered:
            flush()
            blocks.append(("number", ordered.group(1).strip()))
            index += 1
            continue

        paragraph.append(stripped)
        index += 1

    flush()
    return blocks


_INLINE_TOKEN = re.compile(r"(\*\*.+?\*\*|__.+?__|`.+?`|\*[^*]+?\*)")


def _add_runs(paragraph, text: str) -> None:
    for token in _INLINE_TOKEN.split(text):
        if not token:
            continue
        if (token.startswith("**") and token.endswith("**")) or (
            token.startswith("__") and token.endswith("__")
        ):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = None  # hereda del estilo
        elif token.startswith("*") and token.endswith("*"):
            run = paragraph.add_run(token[1:-1])
            run.italic = True
        else:
            paragraph.add_run(token)


def text_to_docx(source: Path, destination: Path) -> list[Path]:
    try:
        import docx
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere el paquete python-docx (pip install python-docx).") from exc

    document = docx.Document()
    for kind, payload in _text_blocks(read_text(source)):
        if kind == "heading":
            level, title = payload  # type: ignore[misc]
            document.add_heading(title, level=min(max(int(level), 1), 9))
        elif kind == "bullet":
            _add_runs(document.add_paragraph(style="List Bullet"), str(payload))
        elif kind == "number":
            _add_runs(document.add_paragraph(style="List Number"), str(payload))
        elif kind == "code":
            paragraph = document.add_paragraph()
            run = paragraph.add_run(str(payload))
            run.font.name = "Consolas"
        else:
            _add_runs(document.add_paragraph(), str(payload))

    try:
        document.save(str(destination))
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el DOCX: {exc}") from exc
    return [destination]


def _docx_blocks(path: Path) -> list[tuple[str, object]]:
    try:
        import docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ConversionError("Requiere el paquete python-docx (pip install python-docx).") from exc

    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise ConversionError(f"No se pudo leer el DOCX: {exc}") from exc

    try:
        content: Iterable[object] = document.iter_inner_content()
    except AttributeError:  # python-docx < 1.1
        content = document.paragraphs

    blocks: list[tuple[str, object]] = []
    for item in content:
        if isinstance(item, Paragraph):
            text = item.text.strip()
            if not text:
                continue
            style = (item.style.name or "").lower()
            heading = re.match(r"heading (\d)$", style) or re.match(r"título (\d)$", style)
            if heading:
                blocks.append(("heading", (int(heading.group(1)), text)))
            elif style == "title" or style == "título":
                blocks.append(("heading", (1, text)))
            elif style.startswith("list bullet") or style.startswith("lista con viñetas"):
                blocks.append(("bullet", text))
            elif style.startswith("list number") or style.startswith("lista numerada"):
                blocks.append(("number", text))
            elif style.startswith("quote") or style.startswith("cita"):
                blocks.append(("quote", text))
            else:
                blocks.append(("para", text))
        elif isinstance(item, Table):
            rows = [[cell.text.strip() for cell in row.cells] for row in item.rows]
            if rows:
                blocks.append(("table", rows))
    return blocks


def docx_to_text(source: Path, destination: Path) -> list[Path]:
    chunks: list[str] = []
    for kind, payload in _docx_blocks(source):
        if kind == "heading":
            _level, title = payload  # type: ignore[misc]
            chunks.append(str(title).upper())
        elif kind == "bullet":
            chunks.append(f"- {payload}")
        elif kind == "number":
            chunks.append(f"1. {payload}")
        elif kind == "quote":
            chunks.append(f"> {payload}")
        elif kind == "table":
            chunks.extend("\t".join(row) for row in payload)  # type: ignore[union-attr]
        else:
            chunks.append(str(payload))
        chunks.append("")
    write_text(destination, "\n".join(chunks).strip() + "\n")
    return [destination]


def docx_to_markdown(source: Path, destination: Path) -> list[Path]:
    chunks: list[str] = []
    for kind, payload in _docx_blocks(source):
        if kind == "heading":
            level, title = payload  # type: ignore[misc]
            chunks.append("#" * min(max(int(level), 1), 6) + f" {title}")
        elif kind == "bullet":
            chunks.append(f"- {payload}")
        elif kind == "number":
            chunks.append(f"1. {payload}")
        elif kind == "quote":
            chunks.append(f"> {payload}")
        elif kind == "table":
            rows = payload  # type: ignore[assignment]
            header = rows[0]
            chunks.append("| " + " | ".join(header) + " |")
            chunks.append("| " + " | ".join("---" for _ in header) + " |")
            for row in rows[1:]:
                chunks.append("| " + " | ".join(row) + " |")
        else:
            chunks.append(str(payload))
        chunks.append("")
    write_text(destination, "\n".join(chunks).strip() + "\n")
    return [destination]


def docx_to_html(source: Path, destination: Path) -> list[Path]:
    body: list[str] = []
    for kind, payload in _docx_blocks(source):
        if kind == "heading":
            level, title = payload  # type: ignore[misc]
            body.append(f"<h{min(max(int(level), 1), 6)}>{html.escape(str(title))}</h{min(max(int(level), 1), 6)}>")
        elif kind == "bullet":
            body.append(f"<ul><li>{html.escape(str(payload))}</li></ul>")
        elif kind == "number":
            body.append(f"<ol><li>{html.escape(str(payload))}</li></ol>")
        elif kind == "quote":
            body.append(f"<blockquote><p>{html.escape(str(payload))}</p></blockquote>")
        elif kind == "table":
            rows = payload  # type: ignore[assignment]
            cells = "".join(
                "<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in row) + "</tr>"
                for row in rows
            )
            body.append(f"<table>{cells}</table>")
        else:
            body.append(f"<p>{html.escape(str(payload))}</p>")
    destination.write_text(
        _HTML_DOCUMENT.format(title=html.escape(source.stem), body="\n".join(body)),
        encoding="utf-8",
    )
    return [destination]


# --------------------------------------------------------------------------- #
# ODT y EPUB (ambos son archivos ZIP con XML/HTML dentro)
# --------------------------------------------------------------------------- #

_TEXT_NS = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"


def _odt_paragraph_text(element) -> str:
    parts: list[str] = []
    if element.text:
        parts.append(element.text)
    for node in element.iter():
        if node is element:
            continue
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "s":
            count = node.attrib.get("{%s}c" % _TEXT_NS, "1")
            parts.append(" " * (int(count) if count.isdigit() else 1))
        elif tag == "tab":
            parts.append("\t")
        elif tag == "line-break":
            parts.append("\n")
        if node.text:
            parts.append(node.text)
        if node.tail:
            parts.append(node.tail)
    return re.sub(r"[ \t]+", " ", "".join(parts)).strip()


def odt_to_text(source: Path, destination: Path) -> list[Path]:
    import xml.etree.ElementTree as ET

    try:
        with zipfile.ZipFile(source) as archive:
            markup = archive.read("content.xml")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise ConversionError(f"No se pudo leer el ODT: {exc}") from exc

    try:
        root = ET.fromstring(markup)
    except ET.ParseError as exc:
        raise ConversionError(f"El ODT contiene XML no válido: {exc}") from exc

    chunks: list[str] = []
    for element in root.iter():
        tag = element.tag
        if not tag.startswith("{" + _TEXT_NS + "}"):
            continue
        local = tag.rsplit("}", 1)[-1]
        if local == "h":
            chunks.append(f"# {_odt_paragraph_text(element)}".rstrip())
            chunks.append("")
        elif local == "p":
            chunks.append(_odt_paragraph_text(element))
            chunks.append("")
    text = "\n".join(chunks)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    write_text(destination, text + "\n")
    return [destination]


def _epub_package_path(archive: zipfile.ZipFile) -> str:
    try:
        container = archive.read("META-INF/container.xml")
    except KeyError:
        return ""
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(container)
    except ET.ParseError:
        return ""
    for element in root.iter():
        if element.tag.endswith("rootfile"):
            return element.attrib.get("full-path", "")
    return ""


def _epub_chapters(archive: zipfile.ZipFile) -> list[str]:
    import posixpath
    import xml.etree.ElementTree as ET

    package_path = _epub_package_path(archive)
    names = archive.namelist()
    if not package_path:
        package_path = next((name for name in names if name.lower().endswith(".opf")), "")
    if not package_path:
        return [name for name in names if name.lower().endswith((".xhtml", ".html", ".htm"))]

    try:
        root = ET.fromstring(archive.read(package_path))
    except (KeyError, ET.ParseError):
        return [name for name in names if name.lower().endswith((".xhtml", ".html", ".htm"))]

    base = posixpath.dirname(package_path)
    manifest: dict[str, str] = {}
    spine: list[str] = []
    for element in root.iter():
        local = element.tag.rsplit("}", 1)[-1]
        if local == "item":
            manifest[element.attrib.get("id", "")] = element.attrib.get("href", "")
        elif local == "itemref":
            spine.append(element.attrib.get("idref", ""))

    chapters: list[str] = []
    for identifier in spine:
        href = manifest.get(identifier)
        if not href:
            continue
        path = posixpath.normpath(posixpath.join(base, href)) if base else posixpath.normpath(href)
        if path in names:
            chapters.append(path)
    if chapters:
        return chapters
    return [name for name in names if name.lower().endswith((".xhtml", ".html", ".htm"))]


def epub_to_text(source: Path, destination: Path) -> list[Path]:
    try:
        with zipfile.ZipFile(source) as archive:
            chapters = _epub_chapters(archive)
            if not chapters:
                raise ConversionError("El EPUB no contiene capítulos legibles.")
            parts: list[str] = []
            for chapter in chapters:
                raw = archive.read(chapter)
                markup = raw.decode("utf-8", errors="replace")
                text = html_to_text(markup)
                if text:
                    parts.append(text)
    except zipfile.BadZipFile as exc:
        raise ConversionError(f"No se pudo leer el EPUB: {exc}") from exc

    if not parts:
        raise ConversionError("El EPUB no contiene texto extraíble.")
    write_text(destination, "\n\n".join(parts) + "\n")
    return [destination]


# --------------------------------------------------------------------------- #
# Registro
# --------------------------------------------------------------------------- #


def text_string_to_epub(text: str, destination: Path, title: str = "Documento") -> list[Path]:
    """Genera un EPUB 3 válido con los bloques del texto recibido."""
    page = markdown_to_html(text, title=title)
    match = re.search(r"<body>(.*)</body>", page, re.DOTALL)
    body = match.group(1) if match else f"<p>{html.escape(text)}</p>"
    safe_title = html.escape(title or destination.stem)
    chapter = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml"><head>'
        f'<meta charset="utf-8"/><title>{safe_title}</title></head>'
        f"<body>{body}</body></html>"
    )
    package = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="id">anymorph-{html.escape(destination.stem)}</dc:identifier>'
        f"<dc:title>{safe_title}</dc:title><dc:language>es</dc:language></metadata>"
        '<manifest><item id="c1" href="cap1.xhtml" media-type="application/xhtml+xml"/></manifest>'
        '<spine><itemref idref="c1"/></spine></package>'
    )
    container = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    try:
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            archive.writestr("META-INF/container.xml", container.encode("utf-8"))
            archive.writestr("OEBPS/content.opf", package.encode("utf-8"))
            archive.writestr("OEBPS/cap1.xhtml", chapter.encode("utf-8"))
    except OSError as exc:
        raise ConversionError(f"No se pudo guardar el EPUB: {exc}") from exc
    return [destination]


def _pdf_to_images(source: Path, destination: Path) -> list[Path]:
    """Exporta cada página del PDF a PNG o JPG."""
    from PyQt6.QtCore import QSize
    from PyQt6.QtPdf import QPdfDocument
    from PyQt6.QtWidgets import QApplication

    if QApplication.instance() is None:
        QApplication([])
    document = QPdfDocument(None)
    document.load(str(source))
    if document.status() != QPdfDocument.Status.Ready:
        raise ConversionError("El PDF no se pudo abrir para exportar sus páginas.")
    extension = extension_of(destination)
    image_format = "PNG" if extension == ".png" else "JPG"
    count = document.pageCount()
    outputs: list[Path] = []
    for page in range(count):
        point = document.pagePointSize(page)
        size = QSize(max(1, int(point.width() * 2)), max(1, int(point.height() * 2)))
        image = document.render(page, size)
        if image.isNull():
            raise ConversionError(f"No se pudo dibujar la página {page + 1} del PDF.")
        target = destination
        if count > 1:
            target = destination.with_name(
                f"{destination.stem}-pagina-{page + 1}{extension}"
            )
        if not image.save(str(target), image_format):
            raise ConversionError(f"No se pudo guardar la página {page + 1} del PDF.")
        outputs.append(target)
    document.close()
    if not outputs:
        raise ConversionError("El PDF no tiene páginas.")
    return outputs


def _epub_file_to_html(source: Path, destination: Path) -> list[Path]:
    """Junta los capítulos de un EPUB en un solo documento HTML."""
    try:
        with zipfile.ZipFile(source) as archive:
            chapters = _epub_chapters(archive)
            parts: list[str] = []
            for chapter in chapters:
                markup = archive.read(chapter).decode("utf-8", errors="replace")
                body = re.search(r"<body[^>]*>(.*?)</body>", markup, re.DOTALL | re.IGNORECASE)
                parts.append(body.group(1) if body else markup)
    except (zipfile.BadZipFile, KeyError) as exc:
        raise ConversionError(f"No se pudo leer el EPUB: {exc}") from exc
    if not parts:
        raise ConversionError("El EPUB no contiene capítulos legibles.")
    destination.write_text(
        _HTML_DOCUMENT.format(title=html.escape(source.stem), body="\n".join(parts)),
        encoding="utf-8",
    )
    return [destination]


def _xhtml_to_html(source: Path, destination: Path) -> list[Path]:
    text = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", read_text(source))
    destination.write_text(text, encoding="utf-8")
    return [destination]


def _xhtml_to_xml(source: Path, destination: Path) -> list[Path]:
    text = read_text(source)
    if not text.lstrip().startswith("<?xml"):
        text = '<?xml version="1.0" encoding="utf-8"?>\n' + text
    destination.write_text(text, encoding="utf-8")
    return [destination]


def register_all() -> None:
    """Registra documentos, texto y código siguiendo la matriz direccional."""
    from .. import compat

    document_sources = (
        ".pdf", ".docx", ".doc", ".odt", ".rtf", ".txt", ".html", ".htm",
        ".md", ".markdown", ".epub",
    )
    for source in document_sources:
        for spec in compat.routes_for(source):
            if source == ".pdf" and spec.target in (".jpg", ".png"):
                handler = _pdf_to_images
            elif source == ".epub" and spec.target == ".html":
                handler = _epub_file_to_html
            elif source in (".html", ".htm") and spec.target == ".md":
                handler = _html_file_to_markdown
            elif source in (".html", ".htm") and spec.target == ".txt":
                handler = _html_file_to_text
            elif source in (".md", ".markdown") and spec.target == ".html":
                handler = _markdown_file_to_html
            elif source in (".md", ".markdown") and spec.target == ".txt":
                handler = _markdown_file_to_text
            else:
                handler = convert_document
            register_spec(source, spec.target, handler)

    # Texto plano en otros formatos (.rst, .log, .nfo, subtítulos).
    from .. import catalog as _catalog

    for extension in _catalog.extensions_for("Texto"):
        if extension in document_sources:
            continue
        for spec in compat.routes_for(extension):
            register_spec(extension, spec.target, convert_document)

    for source in (".xhtml",):
        for spec in compat.routes_for(source):
            register_spec(
                source,
                spec.target,
                _xhtml_to_html if spec.target == ".html" else _xhtml_to_xml,
            )

    # Código: solo texto, Markdown en bloque y documento. Nunca otro lenguaje.
    from .. import catalog

    for extension in catalog.extensions_for("Código"):
        if extension in (".html", ".htm", ".xhtml", ".sql"):
            continue
        for spec in compat.routes_for(extension):
            if spec.target == ".txt":
                handler = convert_plain_text
            elif spec.target == ".md":
                handler = code_to_markdown
            elif spec.target == ".pdf":
                handler = text_to_pdf
            elif spec.target == ".docx":
                handler = text_to_docx
            else:
                continue
            register_spec(extension, spec.target, handler)


def _markdown_file_to_html(source: Path, destination: Path) -> list[Path]:
    destination.write_text(
        markdown_to_html(read_text(source), title=source.stem), encoding="utf-8"
    )
    return [destination]


def _markdown_file_to_text(source: Path, destination: Path) -> list[Path]:
    write_text(destination, markdown_to_text(read_text(source)))
    return [destination]


def _html_file_to_text(source: Path, destination: Path) -> list[Path]:
    write_text(destination, html_to_text(read_text(source)))
    return [destination]


def _html_file_to_markdown(source: Path, destination: Path) -> list[Path]:
    destination.write_text(html_to_markdown(read_text(source)), encoding="utf-8")
    return [destination]
