<div align="center">

# AnyMorph

**Convierte archivos sin salir de tu PC.**

![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=flat-square&logo=windows11&logoColor=white)
![64 bits](https://img.shields.io/badge/arquitectura-x64%20%2F%2064%20bits-4B5563?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/Interfaz-PyQt6-41CD52?style=flat-square)
![Sin conexión](https://img.shields.io/badge/Red-no%20usada-2bb3a3?style=flat-square)

Arrastra archivos, elige el formato de salida y listo. Nada sale de tu ordenador.

</div>

---

## ✨ Qué hace

AnyMorph reúne en una sola ventana las conversiones que normalmente obligan a usar varias

webs y programas. Solo ofrece los formatos que puede escribir de verdad y explica el

motivo cuando uno no está disponible.

## 🚀 Características

| Caracteristicas | Descripción |
| --- | --- |
| **Arrastrar y soltar** | Varios archivos a la vez, con familia, tamaño y estado por fila. |
| **Direccional** | Cada pareja indica su nivel (nativa o con dependencias), el motor y el aviso de pérdida. |
| **Contenido real** | Mira la cabecera del archivo: un PNG con extensión JPG se detecta y se explica. |
| **Imágenes** | PNG, JPEG, WebP, GIF, BMP, TIFF, ICO, AVIF, JP2… y PDF. Corrige la orientación EXIF. |
| **Documentos** | PDF, DOCX, DOC, ODT, RTF, EPUB, HTML y MD: Word ↔ PDF, libros, texto y más. |
| **Hojas de cálculo** | XLSX, XLSM y ODS se leen; XLSX, ODS, CSV, TSV, HTML y PDF se generan. |
| **Datos** | JSON, XML, YAML, TOML, INI, Properties, NDJSON, CSV y TSV entre sí. |
| **Texto y código** | TXT, MD, RST, HTML, EPUB, PDF y DOCX. El código va a TXT, MD, PDF o DOCX. |
| **Comprimidos** | ZIP, TAR, TAR.GZ, GZ, BZ2, XZ, con conversión entre ellos (GZ, BZ2 y XZ solo desde un archivo único). |
| **Bases de datos** | SQLite, CSV, TSV, JSON y SQL. |
| **Escritura atómica** | Un fallo no deja archivos a medias. |
| **Cola con progreso** | Cancelación y resumen final con los errores. |
| **Tema claro y oscuro** | Se recuerda entre sesiones. |
| **Sin red** | No hay telemetría ni envío de datos. |

## 🧰 Tecnologías

| Capa | Herramienta |
| --- | --- |
| Lenguaje | Python 3.10+ |
| Interfaz | PyQt6 |
| Imágenes | Pillow |
| Documentos | python-docx |
| Hojas de cálculo | openpyxl y la biblioteca estándar |
| Datos | Biblioteca estándar y PyYAML |
| Comprimidos | Biblioteca estándar; 7-Zip si está instalado |
| Ejecutable | PyInstaller |

## 📖 Uso

1. Abre **AnyMorph**.

2. Añade archivos con el botón o arrastrándolos.

3. Elige el formato de salida y la carpeta de destino.

4. Pulsa **Convertir**.

## 🔄 De qué formato a qué formato

La tabla es direccional: que A pase a B no siempre significa que B pase a A. Aquí están
todas las parejas que la aplicación sabe hacer, agrupadas por familia.

Cada pareja tiene un nivel:

- **Nativa**: usa bibliotecas de Python que ya van dentro del programa. Funciona siempre.
- **Con dependencias**: necesita un programa externo instalado. Si falta, la aplicación no
  ofrece la pareja y explica el motivo.
- **Con pérdidas**: el resultado no conserva todo. **Exportación**: el resultado es una vista
  del original, como una imagen por página. La ventana lo avisa antes de convertir.

Resumen: **544 parejas** entre **130 formatos**. Las que piden
un programa externo solo funcionan si ese programa está instalado.

### Imágenes y vectores

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.png` | `.jpg`, `.webp`, `.bmp`, `.tiff`, `.ico`, `.avif`, `.pdf` | Nada (nativo) |
| `.jpg` | `.png`, `.webp`, `.bmp`, `.tiff`, `.avif`, `.pdf` | Nada (nativo) |
| `.jpeg` | `.png`, `.webp`, `.bmp`, `.tiff`, `.avif`, `.pdf` | Nada (nativo) |
| `.jfif` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.webp` | `.png`, `.jpg`, `.gif`, `.bmp`, `.tiff`, `.pdf` | Nada (nativo) |
| `.bmp` | `.png`, `.jpg`, `.webp`, `.tiff`, `.ico`, `.pdf` | Nada (nativo) |
| `.dib` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.gif` | `.png`, `.jpg`, `.webp`, `.bmp`, `.pdf` | Nada (nativo) |
| `.tif` | `.png`, `.jpg`, `.webp`, `.bmp`, `.pdf` | Nada (nativo) |
| `.tiff` | `.png`, `.jpg`, `.webp`, `.bmp`, `.pdf` | Nada (nativo) |
| `.ico` | `.png`, `.jpg`, `.bmp` | Nada (nativo) |
| `.cur` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.avif` | `.png`, `.jpg`, `.webp`, `.tiff` | Nada (nativo) |
| `.heic` | `.png`, `.jpg`, `.webp`, `.tiff` | Nada (nativo) |
| `.apng` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.jp2` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.j2k` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.jpx` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.tga` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.dds` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.pcx` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.sgi` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.qoi` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.ppm` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.pgm` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.pbm` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.pnm` | `.png`, `.jpg`, `.webp`, `.pdf` | Nada (nativo) |
| `.psd` | `.png`, `.jpg`, `.tiff` | Nada (nativo) |
| `.mpo` | `.png`, `.jpg` | Nada (nativo) |
| `.svg` | `.png`, `.jpg`, `.webp`, `.pdf`, `.eps` | ImageMagick |
| `.eps` | `.pdf`, `.png`, `.jpg` | ImageMagick |
| `.emf` | `.svg`, `.png`, `.pdf` | ImageMagick |
| `.wmf` | `.svg`, `.png`, `.pdf` | ImageMagick |

Avisos: PNG a JPG pierde la transparencia. ICO limita a 256 píxeles. GIF y WebP animados
pierden la animación al pasar a un formato fijo. PSD pierde las capas. SVG, EPS, EMF y WMF
necesitan ImageMagick.

### Documentos

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.pdf` | `.docx`, `.odt`, `.txt`, `.html`, `.jpg`, `.png` | Nada (nativo) |
| `.docx` | `.pdf`, `.doc`, `.odt`, `.rtf`, `.txt`, `.md`, `.html`, `.epub` | LibreOffice (solo para algunas) |
| `.doc` | `.pdf`, `.docx`, `.odt`, `.rtf`, `.txt`, `.html` | LibreOffice |
| `.odt` | `.pdf`, `.docx`, `.doc`, `.rtf`, `.txt`, `.html`, `.epub` | LibreOffice (solo para algunas) |
| `.rtf` | `.pdf`, `.docx`, `.doc`, `.odt`, `.txt`, `.html` | LibreOffice (solo para algunas) |
| `.epub` | `.pdf`, `.txt`, `.html` | Nada (nativo) |
| `.mobi` | — | Los libros MOBI necesitan Kindle o Calibre; no se pueden leer aquí. |
| `.djvu` | — | Los documentos DJVU necesitan un visor externo; no se pueden leer aquí. |

Avisos: PDF a DOCX u ODT extrae el texto, no el diseño. Word a PDF es fiable, pero revisa
las fuentes. DOC y ODT a DOC necesitan LibreOffice.

### Hojas de cálculo

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.xlsx` | `.xls`, `.ods`, `.csv`, `.tsv`, `.pdf`, `.html` | LibreOffice (solo para algunas) |
| `.xls` | `.xlsx`, `.ods`, `.csv`, `.tsv`, `.pdf`, `.html` | LibreOffice |
| `.ods` | `.xlsx`, `.xls`, `.csv`, `.tsv`, `.pdf`, `.html` | LibreOffice (solo para algunas) |
| `.csv` | `.xlsx`, `.xls`, `.ods`, `.tsv`, `.json`, `.xml`, `.html`, `.sqlite`, `.db` | LibreOffice (solo para algunas) |
| `.tsv` | `.csv`, `.xlsx`, `.xls`, `.ods`, `.json`, `.xml`, `.sqlite` | LibreOffice (solo para algunas) |
| `.xlsm` | `.xlsx`, `.xls`, `.ods`, `.pdf`, `.csv` | LibreOffice (solo para algunas) |
| `.xlsb` | `.xlsx`, `.xls`, `.csv`, `.ods` | LibreOffice |

Avisos: una hoja por archivo al pasar a CSV, TSV o JSON. Las fórmulas y el formato se
pierden fuera de XLSX y ODS. XLS y XLSB necesitan LibreOffice.

### Presentaciones

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.pptx` | `.pdf`, `.ppt`, `.odp` | LibreOffice |
| `.ppt` | `.pdf`, `.pptx`, `.odp` | LibreOffice |
| `.odp` | `.pdf`, `.pptx`, `.ppt` | LibreOffice |
| `.ppsx` | `.pdf`, `.pptx`, `.odp` | LibreOffice |

Avisos: las cuatro necesitan LibreOffice. Las animaciones y transiciones pueden cambiar.

### Texto y marcado

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.txt` | `.pdf`, `.docx`, `.odt`, `.rtf`, `.html`, `.md` | Nada (nativo) |
| `.md` | `.pdf`, `.docx`, `.odt`, `.html`, `.txt`, `.epub` | Nada (nativo) |
| `.markdown` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Nada (nativo) |
| `.rst` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Nada (nativo) |
| `.log` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Nada (nativo) |
| `.nfo` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Nada (nativo) |
| `.srt` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Nada (nativo) |
| `.sub` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Nada (nativo) |
| `.tex` | `.pdf`, `.txt` | Pandoc |

Avisos: TXT y MD crean un documento nuevo, sin formato previo. TEX necesita Pandoc.

### Código

Todo el código va a texto, Markdown, PDF o DOCX. No se traduce a otro lenguaje.

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.css`, `.scss`, `.py`, `.js`, `.mjs`, `.jsx`, `.ts`, `.tsx`, `.c`, `.h`, `.cpp`, `.hpp`, `.cs`, `.java`, `.php`, `.rb`, `.go`, `.rs`, `.swift`, `.kt`, `.dart`, `.lua`, `.sh`, `.bat`, `.ps1`, `.vb`, `.asm`, `.pl`, `.r`, `.m`, `.scala`, `.ex`, `.exs`, `.clj`, `.hs`, `.vue`, `.svelte` | `.txt`, `.md`, `.pdf`, `.docx` | Nada (nativo) |
| `.html` | `.pdf`, `.docx`, `.odt`, `.txt`, `.md` | Nada (nativo) |
| `.htm` | `.pdf`, `.docx`, `.odt`, `.txt`, `.md` | Nada (nativo) |
| `.xhtml` | `.html`, `.xml` | Nada (nativo) |
| `.sql` | `.sqlite`, `.db` | Nada (nativo) |

En Markdown el código va en un bloque con su lenguaje, así que se resalta al abrirlo.

### Comprimidos

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.zip` | `.7z`, `.tar`, `.tar.gz`, `.tar.xz` | 7-Zip (solo para algunas) |
| `.7z` | `.zip`, `.tar`, `.tar.gz`, `.tar.xz` | 7-Zip |
| `.rar` | `.zip`, `.7z`, `.tar`, `.tar.gz` | 7-Zip |
| `.tar` | `.zip`, `.7z`, `.tar.gz`, `.tar.bz2`, `.tar.xz` | 7-Zip (solo para algunas) |
| `.gz` | `.zip`, `.7z`, `.tar.gz` | 7-Zip (solo para algunas) |
| `.tar.gz` | `.zip`, `.7z`, `.tar`, `.tar.bz2`, `.tar.xz` | 7-Zip (solo para algunas) |
| `.tgz` | `.zip`, `.7z`, `.tar`, `.tar.bz2`, `.tar.xz` | 7-Zip (solo para algunas) |
| `.bz2` | `.zip`, `.7z`, `.tar.bz2` | 7-Zip (solo para algunas) |
| `.tar.bz2` | `.zip`, `.7z`, `.tar`, `.tar.gz`, `.tar.xz` | 7-Zip (solo para algunas) |
| `.tbz2` | `.zip`, `.7z`, `.tar`, `.tar.gz` | 7-Zip (solo para algunas) |
| `.xz` | `.zip`, `.7z`, `.tar.xz` | 7-Zip (solo para algunas) |
| `.tar.xz` | `.zip`, `.7z`, `.tar`, `.tar.gz`, `.tar.bz2` | 7-Zip (solo para algunas) |
| `.txz` | `.zip`, `.7z`, `.tar`, `.tar.gz` | 7-Zip (solo para algunas) |
| `.zst` | `.zip`, `.7z`, `.tar.zst` | 7-Zip (solo para algunas) |
| `.tar.zst` | `.zip`, `.7z`, `.tar`, `.tar.zst` | 7-Zip (solo para algunas) |
| `.cab` | — | Los archivos CAB solo se pueden extraer; no hay motor para crearlos. |
| `.iso` | — | Las imágenes ISO se montan o se extraen; no se convierten a otro comprimido. |

Avisos: GZ, BZ2 y XZ solo se convierten desde un archivo único, no desde varios. RAR, 7Z
y CAB necesitan 7-Zip. CAB e ISO solo se pueden extraer.

### Datos

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.json` | `.xml`, `.yaml`, `.csv`, `.tsv`, `.toml`, `.txt` | Nada (nativo) |
| `.xml` | `.json`, `.yaml`, `.csv`, `.tsv`, `.txt` | Nada (nativo) |
| `.yaml` | `.json`, `.xml`, `.toml`, `.txt` | Nada (nativo) |
| `.yml` | `.json`, `.xml`, `.toml`, `.txt` | Nada (nativo) |
| `.toml` | `.json`, `.yaml`, `.txt` | Nada (nativo) |
| `.ini` | `.json`, `.yaml`, `.txt` | Nada (nativo) |
| `.properties` | `.json`, `.yaml`, `.txt` | Nada (nativo) |
| `.ndjson` | `.json`, `.csv`, `.tsv` | Nada (nativo) |

Avisos: JSON a CSV solo funciona si el JSON es una lista de objetos o de listas. XML a JSON
aplica reglas fijas para atributos y elementos repetidos.

### Bases de datos

| Origen | Se convierte a | Necesita |
| --- | --- | --- |
| `.db` | `.sqlite`, `.sqlite3`, `.csv`, `.json`, `.sql` | Nada (nativo) |
| `.sqlite` | `.db`, `.sqlite3`, `.csv`, `.json`, `.sql` | Nada (nativo) |
| `.sqlite3` | `.db`, `.sqlite`, `.csv`, `.json`, `.sql` | Nada (nativo) |

Avisos: cada tabla va a un archivo distinto al pasar a CSV.

## 🧩 Programas externos opcionales

AnyMorph funciona sin instalar nada. Estos programas solo añaden parejas:

| Programa | Qué añade |
| --- | --- |
| LibreOffice | DOC, XLS, XLSB y presentaciones (PPTX, PPT, ODP, PPSX) a PDF y otros formatos de oficina. |
| 7-Zip | RAR, 7Z y CAB, y comprimidos a ZIP o TAR. |
| ImageMagick | SVG, EPS, EMF y WMF a imagen o PDF. |
| Pandoc | LaTeX a PDF o TXT. |

La ventana busca estos programas en sus rutas habituales de Windows. Si no están, lo dice al
elegir el formato de salida y no ofrece esa pareja.

## 💡 Ejemplos rápidos

| Quiero… | Origen → destino |
| --- | --- |
| Unir fotos en un PDF | `png` o `jpg` → `pdf` |
| Bajar el peso de una imagen | `png` → `webp` |
| Pasar un Word a PDF | `docx` → `pdf` |
| Sacar el texto de un PDF | `pdf` → `txt` |
| Convertir un Excel en CSV | `xlsx` → `csv` |
| Cambiar un JSON a YAML | `json` → `yaml` |
| Abrir una base SQLite en CSV | `db` → `csv` |
| Descomprimir un RAR a ZIP | `rar` → `zip` (necesita 7-Zip) |


---

<div align="center">

Hecho por [Mayonesa_72](https://github.com/Mayonesa27)

</div>

