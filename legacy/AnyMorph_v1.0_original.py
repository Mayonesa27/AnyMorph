import sys
import subprocess
import pkg_resources
import os

def install_dependencies():
    required = {
        'PyQt6', 
        'Pillow',      # Para imágenes
    }
    
    installed = {pkg.key for pkg in pkg_resources.working_set}
    missing = required - installed
    
    if (missing):
        print("Instalando dependencias faltantes...")
        python = sys.executable
        for package in missing:
            try:
                print(f"Instalando {package}...")
                subprocess.check_call([python, '-m', 'pip', 'install', package])
            except subprocess.CalledProcessError:
                print(f"Error instalando {package}")
                sys.exit(1)
        print("Dependencias instaladas correctamente!")

# Install dependencies first
install_dependencies()

from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QLabel, 
                           QVBoxLayout, QHBoxLayout, QWidget, QFileDialog, 
                           QProgressBar, QComboBox, QListWidget, QMessageBox,
                           QListWidgetItem, QSizePolicy, QListView)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QDropEvent, QDragEnterEvent, QPixmap, QPainter, QTransform
from PIL import Image
import sys
import os

class ItemWidget(QWidget):
    def __init__(self, text, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(1, 3, 1, 3)
        layout.setSpacing(8)

        # Rectángulo del nombre
        self.label = QLabel(text)
        self.label.setStyleSheet("""
            QLabel {
                background-color: #444444;
                color: white;
                font-size: 14px;
                padding: 8px 14px;
                border-radius: 4px;
                margin: 1px;
            }
            QLabel:hover {
                background-color: #505050;
            }
        """)
        self.label.setFixedHeight(40)

        # Botón de eliminar
        self.delete_button = QPushButton("×")
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.setFixedSize(40, 40)
        self.delete_button.setStyleSheet("""
            QPushButton {
                background-color: #444444;
                color: #ff4444;
                border: none;
                font-weight: bold;
                font-size: 26px;
                border-radius: 4px;
                margin: 1px;
                padding: 0px;
                line-height: 40px;
                text-align: center;
                qproperty-alignment: AlignCenter;
            }
            QPushButton:hover {
                background-color: #505050;
                color: #ff0000;
            }
        """)

        # Añadir widgets al layout
        layout.addWidget(self.label)
        layout.addWidget(self.delete_button)

class ModernImageConverter(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DropLoad")
        self.setMinimumSize(1000, 600)
        self.resize(1000, 600)
        self.archivos_seleccionados = []
        
        # Diccionario con tipos de archivo y sus formatos
        self.tipos_archivo = {
            "Todos": [],  # Se llenará automáticamente
            "Imagen": [
                '.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tiff', '.gif',
                '.ico', '.svg', '.psd', '.raw', '.heic', '.jfif', '.avif'
            ],
            "Documento": [
                '.pdf', '.docx', '.doc', '.txt', '.rtf', '.odt', '.tex',
                '.epub', '.mobi', '.djvu', '.xls', '.xlsx', '.ppt', '.pptx'
            ],
            "Código": [
                '.py', '.js', '.html', '.css', '.cpp', '.java', '.jsx',
                '.ts', '.php', '.rb', '.go', '.rs', '.swift', '.kt',
                '.dart', '.lua', '.sql', '.sh', '.bat', '.ps1',
                '.vb', '.cs', '.m', '.h', '.asm', '.pl', '.r'
            ],
            "Texto": [
                '.txt', '.md', '.csv', '.json', '.xml', '.yaml', '.yml',
                '.ini', '.cfg', '.conf', '.log', '.env', '.gitignore',
                '.htaccess', '.properties', '.toml', '.rst', '.tex',
                '.nfo', '.srt', '.sub'
            ],
            "Comprimido": [
                '.zip', '.rar', '.7z', '.tar', '.gz', '.bz2',
                '.xz', '.iso', '.tgz'
            ],
            "Base de datos": [
                '.db', '.sqlite', '.sqlite3', '.mdb', '.accdb',
                '.csv', '.tsv', '.sql', '.mdf', '.bak'
            ]
        }
        
        # Llenar la categoría "Todos" con todos los formatos disponibles
        todos_formatos = set()
        for formatos in self.tipos_archivo.values():
            todos_formatos.update(formatos)
        self.tipos_archivo["Todos"] = sorted(list(todos_formatos))
        
        self.setup_theme()
        self.setup_ui()
        
        # Inicializar los formatos para "Todos" al inicio
        self.actualizar_formatos("Todos")

    def setup_theme(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #2b2b2b;
            }
            QListWidget {
                background-color: #363636;
                color: white;
                border: 1px solid #404040;
                border-radius: 5px;
                padding: 5px;
                font-size: 14px;
                outline: none;
            }
            QListWidget::item {
                background: transparent;
                padding: 2px;
            }
            QListWidget::item:selected {
                background: transparent;
                border: none;
            }
            QListWidget::item:focus {
                border: none;
                outline: none;
            }
            QLabel {
                color: #ffffff;
                font-size: 14px;
            }
            QPushButton {
                background-color: #0d6efd;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #0b5ed7;
            }
            QPushButton:pressed {
                background-color: #0a58ca;
            }
            QProgressBar {
                border: 2px solid #404040;
                border-radius: 5px;
                text-align: center;
                background-color: #363636;
            }
            QProgressBar::chunk {
                background-color: #0d6efd;
                border-radius: 3px;
            }
            QComboBox {
                background-color: #363636;
                color: white;
                padding: 6px 12px;
                border: 1px solid #404040;
                border-radius: 4px;
                min-width: 100px;
                font-size: 14px;
            }
            QComboBox:hover {
                background-color: #404040;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
                padding-right: 5px;
            }
            QComboBox::down-arrow {
                color: white;
                font-weight: bold;
                font-size: 14px;
            }
            QComboBox QAbstractItemView {
                background-color: #363636;
                color: white;
                selection-background-color: #404040;
                border: 1px solid #404040;
                border-radius: 4px;
                padding: 4px;
            }
        """)

    def setup_ui(self):
        # Widget principal
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        
        # Layout principal
        layout = QVBoxLayout()
        main_widget.setLayout(layout)
        
        # Área de arrastrar y soltar
        self.list_widget = DragDropListWidget()
        self.list_widget.dropped.connect(self.procesar_archivos_soltados)
        self.list_widget.setMinimumHeight(350)
        self.list_widget.setMinimumWidth(800)
        
        # Botón seleccionar archivos
        self.select_button = QPushButton("Seleccionar Imágenes")
        self.select_button.clicked.connect(self.seleccionar_archivos)
        
        # Selector de tipo y formato
        format_layout = QHBoxLayout()
        
        # Combo para tipo de archivo
        type_label = QLabel("Tipo de archivo:")
        self.type_combo = CustomComboBox()
        self.type_combo.addItems(self.tipos_archivo.keys())
        self.type_combo.currentTextChanged.connect(self.actualizar_formatos)
        
        # Combo para formato
        format_label = QLabel("Formato de salida:")
        self.format_combo = CustomComboBox()
        
        # Barra de progreso
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar.setFormat("Esperando...")
        self.progress_bar.setValue(0)  # Añadido para asegurar la inicialización
        self.progress_bar.setMaximum(100)  # Añadido para establecer el rango inicial
        
        # Botón convertir
        convert_button = QPushButton("Convertir")
        convert_button.clicked.connect(self.convertir_archivos)  # Actualizado el nombre del método
        
        # Añadir widgets al layout
        format_layout.addWidget(type_label)
        format_layout.addWidget(self.type_combo)
        format_layout.addSpacing(20)
        format_layout.addWidget(format_label)
        format_layout.addWidget(self.format_combo)
        format_layout.addStretch()
        
        # Agregar todo al layout principal
        layout.addWidget(self.select_button)
        layout.addWidget(self.list_widget)
        layout.addLayout(format_layout)
        layout.addWidget(self.progress_bar)
        layout.addWidget(convert_button)

    def procesar_archivos_soltados(self, files):
        # Simplemente añadir los archivos sin verificación
        for archivo in files:
            if archivo not in self.archivos_seleccionados:
                self.archivos_seleccionados.append(archivo)
        
        # Actualizar la interfaz
        self.actualizar_lista()

    def eliminar_archivo(self, archivo):
        self.archivos_seleccionados.remove(archivo)
        # Actualizar la lista
        self.list_widget.clear()
        for archivo in self.archivos_seleccionados:
            item = QListWidgetItem()
            item_widget = ItemWidget(os.path.basename(archivo))
            item.setSizeHint(item_widget.sizeHint())
            item_widget.delete_button.clicked.connect(
                lambda checked, f=archivo: self.eliminar_archivo(f))
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, item_widget)

    def actualizar_lista(self):
        self.list_widget.clear()
        for archivo in self.archivos_seleccionados:
            item = QListWidgetItem()
            item_widget = ItemWidget(os.path.basename(archivo))
            item.setSizeHint(item_widget.sizeHint())
            item_widget.delete_button.clicked.connect(
                lambda checked, f=archivo: self.eliminar_archivo(f))
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, item_widget)

    def convertir_archivos(self):
        if not self.archivos_seleccionados:
            QMessageBox.warning(self, "Advertencia", "Por favor, seleccione al menos un archivo")
            return
            
        tipo_seleccionado = self.type_combo.currentText()
        formato_salida = self.format_combo.currentText()
        
        # Almacenar el tipo real de cada archivo
        tipos_reales = {}
        
        # Verificar todos los archivos primero
        for archivo in self.archivos_seleccionados:
            extension = os.path.splitext(archivo)[1].lower()
            
            # Si no estamos en "Todos", verificar que el archivo corresponda al tipo
            if tipo_seleccionado != "Todos":
                if extension not in self.tipos_archivo[tipo_seleccionado]:
                    QMessageBox.warning(self, "Error", 
                        f"El archivo {os.path.basename(archivo)} no es un archivo de tipo {tipo_seleccionado}.\n"
                        f"Extensión detectada: {extension}")
                    return
            
            # Encontrar a qué tipo pertenece realmente el archivo
            tipo_real = None
            for tipo, extensiones in self.tipos_archivo.items():
                if tipo != "Todos" and extension in extensiones:
                    tipo_real = tipo
                    break
            
            if tipo_real is None:
                QMessageBox.warning(self, "Error",
                    f"No se reconoce el tipo de archivo para {os.path.basename(archivo)}\n"
                    f"Extensión detectada: {extension}")
                return
                
            tipos_reales[archivo] = tipo_real
            
            # Verificar que el formato de salida sea compatible con el tipo real del archivo
            if tipo_real not in ["Código", "Texto"]:
                if formato_salida not in self.tipos_archivo[tipo_real]:
                    QMessageBox.warning(self, "Error",
                        f"No se puede convertir el archivo {os.path.basename(archivo)} a {formato_salida}.\n"
                        f"El archivo es de tipo {tipo_real} y solo permite las siguientes extensiones:\n"
                        f"{', '.join(self.tipos_archivo[tipo_real])}")
                    return
            else:
                # Para Código y Texto, permitir conversión entre ambos
                if formato_salida not in self.tipos_archivo["Código"] + self.tipos_archivo["Texto"]:
                    QMessageBox.warning(self, "Error",
                        f"El archivo {os.path.basename(archivo)} es de tipo {tipo_real}.\n"
                        "Solo se permite la conversión entre formatos de Código y Texto")
                    return
        
        # Si llegamos aquí, proceder con la conversión
        output_dir = QFileDialog.getExistingDirectory(self, "Seleccione carpeta de destino")
        if not output_dir:
            return
        
        total_archivos = len(self.archivos_seleccionados)
        self.progress_bar.setMaximum(total_archivos)
        
        for i, archivo in enumerate(self.archivos_seleccionados):
            try:
                nombre_base = os.path.splitext(os.path.basename(archivo))[0]
                nuevo_nombre = os.path.join(output_dir, nombre_base + formato_salida)
                
                # Usar el tipo real del archivo para la conversión
                tipo_real = tipos_reales[archivo]
                
                if tipo_real == "Imagen":
                    imagen = Image.open(archivo)
                    if formato_salida in ['.jpg', '.jpeg']:
                        if imagen.mode in ('RGBA', 'LA'):
                            imagen = imagen.convert('RGB')
                    imagen.save(nuevo_nombre)
                        
                elif tipo_real == "Comprimido":
                    import shutil
                    import zipfile
                    import tarfile
                    
                    if formato_salida in ['.zip', '.tar', '.gz']:
                        try:
                            # Usar el archivo original como fuente
                            archivo_origen = archivo
                            # Determinar el nombre del archivo comprimido
                            nuevo_archivo = os.path.join(output_dir, nombre_base + formato_salida)
                            
                            # Comprimir según el formato
                            if formato_salida == '.zip':
                                with zipfile.ZipFile(nuevo_archivo, 'w', compression=zipfile.ZIP_DEFLATED) as zipf:
                                    # Agregar el archivo con su nombre original
                                    zipf.write(archivo_origen, arcname=os.path.basename(archivo_origen))
                                    
                            elif formato_salida == '.tar':
                                with tarfile.open(nuevo_archivo, 'w') as tarf:
                                    # Agregar el archivo con su nombre original
                                    tarf.add(archivo_origen, arcname=os.path.basename(archivo_origen))
                                    
                            elif formato_salida == '.gz':
                                with tarfile.open(nuevo_archivo, 'w:gz') as tarf:
                                    # Agregar el archivo con su nombre original
                                    tarf.add(archivo_origen, arcname=os.path.basename(archivo_origen))
                            
                            # Verificar que el archivo se creó
                            if not os.path.exists(nuevo_archivo):
                                raise Exception("No se pudo crear el archivo comprimido")
                                
                        except (zipfile.BadZipFile, tarfile.TarError) as e:
                            raise Exception(f"Error de compresión: {str(e)}")
                        
                elif tipo_real == "Base de datos":
                    if formato_salida in ['.sqlite', '.db']:
                        shutil.copy2(archivo, nuevo_nombre)
                        
                elif tipo_real in ["Código", "Texto"]:
                    with open(archivo, 'r', encoding='utf-8') as f_in:
                        contenido = f_in.read()
                    with open(nuevo_nombre, 'w', encoding='utf-8', newline='') as f_out:
                        f_out.write(contenido)
                
                # Actualizar la barra de progreso
                porcentaje = int(((i + 1) / total_archivos) * 100)
                self.progress_bar.setValue(i + 1)
                self.progress_bar.setFormat(f"{porcentaje}%")
                QApplication.processEvents()
                
            except Exception as e:
                QMessageBox.critical(self, "Error", 
                                   f"Error al convertir {os.path.basename(archivo)}: {str(e)}")
        
        QMessageBox.information(self, "Éxito", "Conversión completada")
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("Esperando...")

    def actualizar_formatos(self, tipo_seleccionado):
        self.format_combo.clear()
        if tipo_seleccionado in self.tipos_archivo:
            self.format_combo.addItems(self.tipos_archivo[tipo_seleccionado])
            # Actualizar el título del botón según el tipo
            self.select_button.setText(f"Seleccionar {tipo_seleccionado}s")

    def seleccionar_archivos(self):
        tipo_actual = self.type_combo.currentText()
        formatos = self.tipos_archivo[tipo_actual]
        files, _ = QFileDialog.getOpenFileNames(
            self,
            f"Seleccionar {tipo_actual}s",
            "",
            f"{tipo_actual}s (*{' *'.join(formatos)})"
        )
        if files:
            self.procesar_archivos_soltados(files)

class DragDropListWidget(QListWidget):
    dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        files = [url.toLocalFile() for url in event.mimeData().urls()]
        self.dropped.emit(files)  # Emit the signal

class CustomComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setView(QListView())
        self.view().window().setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.view().window().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Crear la etiqueta que contiene el símbolo +
        self.arrow_label = QLabel(self)
        self.arrow_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.arrow_label.setFixedSize(30, 30)
        self.set_plus_icon(rotated=False)

    def set_plus_icon(self, rotated=False):
        size = 30
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.GlobalColor.white)
        # Configurar una fuente más grande
        font = self.font()
        font.setPixelSize(24)  # Aumentado para mejor visibilidad
        font.setBold(True)
        painter.setFont(font)
        # Dibujar + o -
        symbol = "-" if rotated else "+"
        rect = pixmap.rect()
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, symbol)
        painter.end()
        self.arrow_label.setPixmap(pixmap)

    def showPopup(self):
        self.set_plus_icon(rotated=True)
        super().showPopup()

    def hidePopup(self):
        self.set_plus_icon(rotated=False)
        super().hidePopup()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        arrow_size = 30  # Aumentado para coincidir
        x = self.width() - arrow_size - 5
        y = (self.height() - arrow_size) // 2
        self.arrow_label.setGeometry(x, y, arrow_size, arrow_size)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ModernImageConverter()
    window.show()
    sys.exit(app.exec())