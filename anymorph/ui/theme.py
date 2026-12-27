"""Temas visuales de AnyMorph 2.0.

Acento jade/turquesa sobre grafito verdoso en oscuro y sobre papel frío en claro.
La barra superior es más oscura que el lienzo para separar marca y acciones del
área de trabajo; las tarjetas usan bordes suaves en lugar de sombras.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    name: str
    background: str
    topbar: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    border_soft: str
    text: str
    text_secondary: str
    muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    danger: str
    danger_bg: str
    success: str
    success_bg: str
    warning: str
    warning_bg: str
    track: str


DARK = Palette(
    name="dark",
    background="#0a100f",
    topbar="#0d1513",
    surface="#111a18",
    surface_alt="#172320",
    surface_hover="#1d2b27",
    border="#263632",
    border_soft="#1c2a26",
    text="#e9f5f1",
    text_secondary="#94a8a1",
    muted="#647a73",
    accent="#2ee0b4",
    accent_hover="#57f0c9",
    accent_soft="#0f3a31",
    accent_text="#032019",
    danger="#ff6b6b",
    danger_bg="#2c1514",
    success="#4ade80",
    success_bg="#123024",
    warning="#f5c451",
    warning_bg="#2d2410",
    track="#22302c",
)

LIGHT = Palette(
    name="light",
    background="#f3f8f6",
    topbar="#ffffff",
    surface="#ffffff",
    surface_alt="#eef5f2",
    surface_hover="#e3eeea",
    border="#d3e2dc",
    border_soft="#e4eee9",
    text="#0d1f1a",
    text_secondary="#4d635c",
    muted="#7f938d",
    accent="#0c9c7c",
    accent_hover="#0a8166",
    accent_soft="#d9f4ec",
    accent_text="#ffffff",
    danger="#dc2626",
    danger_bg="#fef2f2",
    success="#128a5c",
    success_bg="#e8f7ef",
    warning="#a86a12",
    warning_bg="#fdf5df",
    track="#e2ece8",
)

PALETTES = {"dark": DARK, "light": LIGHT}


def stylesheet(palette: Palette, check_icon: str = "") -> str:
    """Hoja de estilos completa; *check_icon* es la marca de las casillas."""
    check_rule = f'image: url("{check_icon}");' if check_icon else ""
    return """
    QMainWindow, QDialog {{
        background-color: {background};
    }}
    QWidget {{
        color: {text};
        font-family: 'Segoe UI Variable Display', 'Segoe UI Variable', 'Segoe UI', sans-serif;
        font-size: 13px;
    }}
    QLabel {{
        background: transparent;
    }}
    QFrame#TopBar {{
        background-color: {topbar};
        border: none;
        border-bottom: 1px solid {border_soft};
    }}
    QLabel#Brand {{
        font-size: 15px;
        font-weight: 700;
        letter-spacing: -0.2px;
    }}
    QLabel#BrandSub {{
        color: {muted};
        font-size: 10px;
        letter-spacing: 0.4px;
    }}
    QLabel#PageTitle {{
        font-size: 23px;
        font-weight: 700;
        letter-spacing: -0.5px;
    }}
    QLabel#PageSubtitle {{
        color: {text_secondary};
        font-size: 12px;
    }}
    QLabel#Section {{
        color: {muted};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.4px;
    }}
    QLabel#Subtle {{
        color: {text_secondary};
        font-size: 11px;
    }}
    QLabel#Muted {{
        color: {muted};
        font-size: 11px;
    }}
    QLabel#Chip {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 7px;
        padding: 4px 9px;
        color: {text_secondary};
        font-size: 11px;
        font-weight: 600;
    }}
    QLabel#ChipAccent {{
        background-color: {accent_soft};
        border: 1px solid {accent};
        border-radius: 7px;
        padding: 4px 9px;
        color: {accent};
        font-size: 11px;
        font-weight: 700;
    }}
    QLabel#Path {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 8px;
        padding: 7px 10px;
        color: {text};
        font-size: 11px;
    }}
    QFrame#Card {{
        background-color: {surface};
        border: 1px solid {border_soft};
        border-radius: 14px;
    }}
    QFrame#DropZone {{
        background-color: {surface};
        border: 1px dashed {border};
        border-radius: 12px;
    }}
    QFrame#Divider {{
        background-color: {border_soft};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QLabel#RowName {{
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#RowDetail {{
        color: {text_secondary};
        font-size: 11px;
    }}
    QLabel#Badge {{
        border-radius: 9px;
        font-size: 8px;
        font-weight: 800;
        letter-spacing: 0.4px;
    }}
    QPushButton {{
        background-color: {surface_alt};
        color: {text};
        border: 1px solid {border};
        border-radius: 9px;
        padding: 8px 14px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {surface_hover};
        border-color: {muted};
    }}
    QPushButton:pressed {{
        background-color: {surface};
    }}
    QPushButton:disabled {{
        color: {muted};
        background-color: {surface};
        border-color: {border_soft};
    }}
    QPushButton#Primary {{
        background-color: {accent};
        border: 1px solid {accent};
        color: {accent_text};
        font-weight: 700;
    }}
    QPushButton#Primary:hover {{
        background-color: {accent_hover};
        border-color: {accent_hover};
    }}
    QPushButton#Primary:disabled {{
        background-color: {surface_alt};
        border-color: {border_soft};
        color: {muted};
    }}
    QPushButton#Convert {{
        background-color: {accent};
        border: 1px solid {accent};
        color: {accent_text};
        border-radius: 11px;
        padding: 13px 18px;
        font-size: 14px;
        font-weight: 800;
        letter-spacing: 0.2px;
    }}
    QPushButton#Convert:hover {{
        background-color: {accent_hover};
        border-color: {accent_hover};
    }}
    QPushButton#Convert:disabled {{
        background-color: {surface_alt};
        border-color: {border_soft};
        color: {muted};
    }}
    QPushButton#Ghost {{
        background-color: transparent;
        border: 1px solid transparent;
        color: {text_secondary};
        font-weight: 500;
        padding: 7px 10px;
    }}
    QPushButton#Ghost:hover {{
        color: {text};
        background-color: {surface_alt};
        border-color: {border_soft};
    }}
    QPushButton#IconButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 4px;
    }}
    QPushButton#IconButton:hover {{
        background-color: {surface_alt};
        border-color: {border_soft};
    }}
    QPushButton#Danger {{
        background-color: transparent;
        border: 1px solid {danger};
        color: {danger};
        font-weight: 600;
    }}
    QPushButton#Danger:hover {{
        background-color: {danger};
        color: #ffffff;
    }}
    QComboBox {{
        background-color: {surface_alt};
        color: {text};
        border: 1px solid {border_soft};
        border-radius: 8px;
        padding: 7px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QComboBox:hover {{
        border-color: {border};
    }}
    QComboBox:focus {{
        border-color: {accent};
    }}
    QComboBox:disabled {{
        color: {muted};
        background-color: {surface};
        border-color: {border_soft};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 26px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {surface};
        color: {text};
        border: 1px solid {border};
        border-radius: 8px;
        selection-background-color: {accent_soft};
        selection-color: {text};
        padding: 4px;
        outline: none;
    }}
    QComboBox#Target {{
        border-radius: 10px;
        padding: 11px 12px;
        font-size: 15px;
        font-weight: 700;
        background-color: {accent_soft};
        border: 1px solid {accent};
        color: {text};
    }}
    QComboBox#Target:disabled {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        color: {muted};
    }}
    QCheckBox {{
        color: {text_secondary};
        spacing: 8px;
        font-size: 12px;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {border};
        background-color: {surface_alt};
    }}
    QCheckBox::indicator:hover {{
        border-color: {accent};
    }}
    QCheckBox::indicator:checked {{
        background-color: {accent};
        border-color: {accent};
        {check_rule}
    }}
    QListWidget#FilesList {{
        background-color: transparent;
        border: none;
        outline: none;
        padding: 0px;
    }}
    QListWidget#FilesList::item {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 10px;
        margin: 2px 0px;
    }}
    QListWidget#FilesList::item:hover {{
        background-color: {surface_alt};
        border-color: {border_soft};
    }}
    QListWidget#FilesList::item:selected {{
        background-color: {accent_soft};
        border-color: {accent};
    }}
    QProgressBar {{
        background-color: {track};
        border: none;
        border-radius: 3px;
        min-height: 6px;
        max-height: 6px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background-color: {accent};
        border-radius: 3px;
    }}
    QPlainTextEdit {{
        background-color: {surface_alt};
        color: {text};
        border: 1px solid {border_soft};
        border-radius: 10px;
        padding: 10px;
        selection-background-color: {accent};
        selection-color: {accent_text};
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {border};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {border};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {muted};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}
    QToolTip {{
        background-color: {surface};
        color: {text};
        border: 1px solid {border};
        padding: 5px 8px;
        border-radius: 6px;
        font-size: 11px;
    }}
    QSplitter::handle:horizontal {{
        background: transparent;
        width: 12px;
    }}
    QMessageBox {{
        background-color: {surface};
    }}
    """.format(check_rule=check_rule, **palette.__dict__)


def palette_for(name: str) -> Palette:
    """Paleta por nombre; cualquier valor desconocido cae en oscuro."""
    return PALETTES.get(name, DARK)
