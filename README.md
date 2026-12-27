<div align="center">

<img src="assets/logo.png" alt="AnyMorph" width="140">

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
| **Direccional** | Cada pareja indica su nivel, el motor y el aviso de pérdida. |
| **Contenido real** | Mira la cabecera del archivo: un PNG con extensión JPG se detecta y se explica. |
| **Imágenes** | PNG, JPEG, WebP, GIF, BMP, TIFF, ICO, AVIF, JP2… y PDF. Corrige la orientación EXIF. |
| **Audio** | MP3, WAV, FLAC, OGG, Opus, M4A, AAC, WMA, AIFF, AC3, MKA y AMR entre sí, con remuestreo y ajuste de canales. |
| **Vídeo** | MP4, MKV, AVI, MOV, WebM, FLV, WMV, MPG, MPEG, M4V y 3GP entre sí, sacar el audio, crear GIF animado y GIF a vídeo. |
| **Documentos** | PDF, DOC, DOCX, ODT, RTF, EPUB, HTML y MD: Word ↔ PDF, tablas, imágenes, libros y más. |
| **Hojas de cálculo** | XLSX, XLSM, XLS, XLSB y ODS se leen; XLSX, ODS, CSV, TSV, HTML y PDF se generan. |
| **Datos** | JSON, XML, YAML, TOML, INI, Properties, NDJSON, CSV y TSV entre sí. |
| **Texto y código** | TXT, MD, RST, HTML, EPUB, PDF y DOCX. El código va a TXT, MD, PDF o DOCX. |
| **Comprimidos** | ZIP, 7Z, RAR, TAR, TAR.GZ, GZ, BZ2, XZ, con conversión entre ellos. RAR se abre y el 7Z se crea con 7-Zip, que va dentro. |
| **Bases de datos** | SQLite, CSV, TSV, JSON y SQL. |
| **Escritura atómica** | Un fallo no deja archivos a medias. |
| **Cola con progreso** | Cancelación y resumen final con los errores. |
| **Presentaciones** | PPTX, PPSX y ODP a PDF, texto, Markdown o HTML, con el diseño y las imágenes en su sitio. |
| **Tema claro y oscuro** | Se recuerda entre sesiones. |
| **Sin red** | No hay telemetría ni envío de datos. |

## 🧰 Tecnologías

| Capa | Herramienta |
| --- | --- |
| Lenguaje | Python 3.10+ |
| Interfaz | PyQt6 |
| Imágenes | Pillow |
| Audio y vídeo | PyAV 17.0.0 (FFmpeg dentro del ejecutable) |
| Documentos | python-docx, olefile y Pandoc |
| Hojas de cálculo | openpyxl, xlrd, pyxlsb y la biblioteca estándar |
| Datos | Biblioteca estándar y PyYAML |
| Comprimidos | Biblioteca estándar y py7zr |
| Presentaciones | python-pptx |
| Vectorial | svglib, ReportLab y lector propio de EMF y WMF |
| Programas incluidos | 7-Zip 23.01, Pandoc 3.14 y PyAV 17.0.0 (con FFmpeg): viajan dentro del ejecutable |
| Ejecutable | PyInstaller |

## 📖 Uso

1. Abre **AnyMorph**.

2. Añade archivos con el botón o arrastrándolos.

3. Elige el formato de salida y la carpeta de destino.

4. Pulsa **Convertir**.

## 🔄 De qué formato a qué formato

La tabla es direccional: que A pase a B no siempre significa que B pase a A. Aquí están
todas las parejas que la aplicación sabe hacer, agrupadas por familia.

Cada pareja usa una biblioteca de Python que ya va dentro del programa (en audio y vídeo,
PyAV con FFmpeg), así que no hay que instalar nada. **Con pérdidas** significa que el resultado no conserva todo. **Exportación**
significa que el resultado es una vista del original, como una imagen por página. La ventana
lo avisa antes de convertir.

Resumen: **909 parejas** entre **153 formatos**. 895 funcionan en este equipo sin
instalar nada y unos pocos formatos no tienen ninguna conversión; la tabla dice por qué.
HEIC, MPO, ZST y TAR.ZST dependen de lo que traiga cada equipo.

### Imágenes y vectores

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.png` | `.jpg`, `.webp`, `.bmp`, `.tiff`, `.ico`, `.avif`, `.pdf` | Pillow |
| `.jpg` | `.png`, `.webp`, `.bmp`, `.tiff`, `.avif`, `.pdf` | Pillow |
| `.jpeg` | `.png`, `.webp`, `.bmp`, `.tiff`, `.avif`, `.pdf` | Pillow |
| `.jfif` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.webp` | `.png`, `.jpg`, `.gif`, `.bmp`, `.tiff`, `.pdf` | Pillow |
| `.bmp` | `.png`, `.jpg`, `.webp`, `.tiff`, `.ico`, `.pdf` | Pillow |
| `.dib` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.gif` | `.png`, `.jpg`, `.webp`, `.bmp`, `.pdf` | Pillow |
| `.tif` | `.png`, `.jpg`, `.webp`, `.bmp`, `.pdf` | Pillow |
| `.tiff` | `.png`, `.jpg`, `.webp`, `.bmp`, `.pdf` | Pillow |
| `.ico` | `.png`, `.jpg`, `.bmp` | Pillow |
| `.cur` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.avif` | `.png`, `.jpg`, `.webp`, `.tiff` | Pillow |
| `.heic` | `.png`, `.jpg`, `.webp`, `.tiff` | Pillow |
| `.apng` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.jp2` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.j2k` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.jpx` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.tga` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.dds` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.pcx` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.sgi` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.qoi` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.ppm` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.pgm` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.pbm` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.pnm` | `.png`, `.jpg`, `.webp`, `.pdf` | Pillow |
| `.psd` | `.png`, `.jpg`, `.tiff` | Pillow |
| `.mpo` | `.png`, `.jpg` | Pillow |
| `.svg` | `.pdf` | svglib |
| `.emf` | `.pdf`, `.png` | Lector vectorial propio |
| `.wmf` | `.pdf`, `.png` | Lector vectorial propio |

### Audio

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.mp3` | `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.wav` | `.mp3`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.flac` | `.mp3`, `.wav`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.ogg` | `.mp3`, `.wav`, `.flac`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.opus` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.m4a` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.aac` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.wma`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.wma` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.aiff`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.aiff` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.ac3`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.ac3` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.mka`, `.amr` | PyAV (FFmpeg) |
| `.mka` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.amr` | PyAV (FFmpeg) |
| `.amr` | `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.m4a`, `.aac`, `.wma`, `.aiff`, `.ac3`, `.mka` | PyAV (FFmpeg) |

### Vídeo

Cada vídeo se convierte a los demás formatos de vídeo, saca su audio a cualquier
formato de audio y crea un GIF animado.

| Origen | Vídeo destino | Audio destino | GIF | Motor |
| --- | --- | --- | --- | --- |
| `.mp4` | `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.mkv` | `.mp4`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.avi` | `.mp4`, `.mkv`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.mov` | `.mp4`, `.mkv`, `.avi`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.webm` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.flv` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.wmv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.wmv` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.mpg`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.mpg` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpeg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.mpeg` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.m4v`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.m4v` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.3gp` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |
| `.3gp` | `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.mpg`, `.mpeg`, `.m4v` | todos los formatos de audio | `.gif` | PyAV (FFmpeg) |

Un `.gif` animado se convierte a `.mp4`, `.webm`, `.mkv` o `.mov`, además de las
conversiones de imagen que ya había. El GIF no lleva audio.

### Documentos

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.pdf` | `.docx`, `.odt`, `.txt`, `.html`, `.jpg`, `.png` | pypdf / Python / Qt PDF |
| `.docx` | `.pdf`, `.odt`, `.rtf`, `.txt`, `.md`, `.html`, `.epub` | python-docx |
| `.doc` | `.pdf`, `.docx`, `.odt`, `.rtf`, `.txt`, `.html`, `.md` | olefile / ReportLab |
| `.odt` | `.pdf`, `.docx`, `.rtf`, `.txt`, `.html`, `.epub` | Python / python-docx |
| `.rtf` | `.pdf`, `.docx`, `.odt`, `.txt`, `.html` | Python / python-docx |
| `.epub` | `.pdf`, `.txt`, `.html` | Python |
| `.mobi` | — | Los libros MOBI necesitan Kindle o Calibre; no se pueden leer aquí. |
| `.djvu` | — | Los documentos DJVU necesitan un visor externo; no se pueden leer aquí. |

### Hojas de cálculo

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.xlsx` | `.ods`, `.csv`, `.tsv`, `.pdf`, `.html` | openpyxl |
| `.xls` | `.xlsx`, `.ods`, `.csv`, `.tsv`, `.pdf`, `.html` | xlrd |
| `.ods` | `.xlsx`, `.csv`, `.tsv`, `.pdf`, `.html` | openpyxl / Python |
| `.csv` | `.xlsx`, `.ods`, `.tsv`, `.json`, `.xml`, `.html`, `.sqlite`, `.db` | openpyxl / Python |
| `.tsv` | `.csv`, `.xlsx`, `.ods`, `.json`, `.xml`, `.sqlite` | Python / openpyxl |
| `.xlsm` | `.xlsx`, `.ods`, `.pdf`, `.csv` | openpyxl |
| `.xlsb` | `.xlsx`, `.ods`, `.csv`, `.tsv`, `.pdf` | pyxlsb |

### Presentaciones

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.pptx` | `.pdf`, `.txt`, `.md`, `.html` | python-pptx (con diseño e imágenes) |
| `.odp` | `.pdf`, `.txt`, `.md`, `.html` | Python (con diseño e imágenes) |
| `.ppsx` | `.pdf`, `.txt`, `.md`, `.html` | python-pptx (con diseño e imágenes) |

### Texto y marcado

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.txt` | `.pdf`, `.docx`, `.odt`, `.rtf`, `.html`, `.md` | Python / python-docx |
| `.md` | `.pdf`, `.docx`, `.odt`, `.html`, `.txt`, `.epub` | Python / python-docx |
| `.markdown` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Python / python-docx |
| `.rst` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Python / python-docx |
| `.log` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Python / python-docx |
| `.nfo` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Python / python-docx |
| `.srt` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Python / python-docx |
| `.sub` | `.txt`, `.md`, `.html`, `.pdf`, `.docx` | Python / python-docx |
| `.tex` | `.docx`, `.txt`, `.md`, `.html` | Pandoc (dentro del programa) |

### Código

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.html` | `.pdf`, `.docx`, `.odt`, `.txt`, `.md` | Python / python-docx |
| `.htm` | `.pdf`, `.docx`, `.odt`, `.txt`, `.md` | Python / python-docx |
| `.xhtml` | `.html`, `.xml` | Python |
| `.css` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.scss` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.py` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.js` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.mjs` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.jsx` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.ts` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.tsx` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.c` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.h` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.cpp` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.hpp` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.cs` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.java` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.php` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.rb` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.go` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.rs` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.swift` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.kt` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.dart` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.lua` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.sql` | `.sqlite`, `.db` | Python |
| `.sh` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.bat` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.ps1` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.vb` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.asm` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.pl` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.r` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.m` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.scala` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.ex` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.exs` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.clj` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.hs` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.vue` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |
| `.svelte` | `.txt`, `.md`, `.pdf`, `.docx` | Python / python-docx |

### Comprimidos

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.zip` | `.7z`, `.tar`, `.tar.gz`, `.tar.xz` | Python y 7-Zip (para crear el 7Z) |
| `.7z` | `.zip`, `.tar`, `.tar.gz`, `.tar.xz` | py7zr (leer) y 7-Zip (crear desde ZIP, TAR o RAR) |
| `.rar` | `.zip`, `.7z`, `.tar`, `.tar.gz` | 7-Zip (dentro del programa) |
| `.tar` | `.7z`, `.zip`, `.tar.gz`, `.tar.bz2`, `.tar.xz` | Python y 7-Zip (para crear el 7Z) |
| `.gz` | `.zip`, `.tar.gz` | Python |
| `.tar.gz` | `.zip`, `.tar`, `.tar.bz2`, `.tar.xz` | Python |
| `.tgz` | `.zip`, `.tar`, `.tar.bz2`, `.tar.xz` | Python |
| `.bz2` | `.zip`, `.tar.bz2` | Python |
| `.tar.bz2` | `.zip`, `.tar`, `.tar.gz`, `.tar.xz` | Python |
| `.tbz2` | `.zip`, `.tar`, `.tar.gz` | Python |
| `.xz` | `.zip`, `.tar.xz` | Python |
| `.tar.xz` | `.zip`, `.tar`, `.tar.gz`, `.tar.bz2` | Python |
| `.txz` | `.zip`, `.tar`, `.tar.gz` | Python |
| `.zst` | `.zip`, `.tar.zst` | zstandard |
| `.tar.zst` | `.zip`, `.tar`, `.tar.zst` | zstandard |
| `.cab` | — | Los archivos CAB solo se pueden extraer; no hay motor para crearlos. |
| `.iso` | — | Las imágenes ISO se montan o se extraen; no se convierten a otro comprimido. |

### Datos

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.json` | `.xml`, `.yaml`, `.csv`, `.tsv`, `.toml`, `.txt` | Python / PyYAML |
| `.xml` | `.json`, `.yaml`, `.csv`, `.tsv`, `.txt` | Python / PyYAML |
| `.yaml` | `.json`, `.xml`, `.toml`, `.txt` | PyYAML |
| `.yml` | `.json`, `.xml`, `.toml`, `.txt` | PyYAML |
| `.toml` | `.json`, `.yaml`, `.txt` | Python / PyYAML |
| `.ini` | `.json`, `.yaml`, `.txt` | Python / PyYAML |
| `.properties` | `.json`, `.yaml`, `.txt` | Python / PyYAML |
| `.ndjson` | `.json`, `.csv`, `.tsv` | Python |

### Bases de datos

| Origen | Se convierte a | Motor |
| --- | --- | --- |
| `.db` | `.sqlite`, `.sqlite3`, `.csv`, `.json`, `.sql` | Python |
| `.sqlite` | `.db`, `.sqlite3`, `.csv`, `.json`, `.sql` | Python |
| `.sqlite3` | `.db`, `.sqlite`, `.csv`, `.json`, `.sql` | Python |

## 💡 Ejemplos rápidos

| Quiero… | Origen → destino |
| --- | --- |
| Unir fotos en un PDF | `png` o `jpg` → `pdf` |
| Bajar el peso de una imagen | `png` → `webp` |
| Pasar una canción a MP3 | `wav` → `mp3` |
| Sacar el audio de un vídeo | `mp4` → `mp3` |
| Convertir un vídeo a GIF | `mp4` → `gif` |
| Pasar un Word a PDF | `docx` → `pdf` |
| Sacar el texto de un PDF | `pdf` → `txt` |
| Convertir un Excel en CSV | `xlsx` → `csv` |
| Cambiar un JSON a YAML | `json` → `yaml` |
| Abrir una base SQLite en CSV | `db` → `csv` |
| Cambiar un ZIP a TAR | `zip` → `tar` |


---

<div align="center">

Hecho por [Mayonesa_72](https://github.com/Mayonesa27)

</div>

