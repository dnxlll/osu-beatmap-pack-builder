"""Add map panel with song search, drag-and-drop, live difficulty preview, and pattern selector."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from osu_pack_builder.domain.naming import (
    build_version_name,
    detectar_patron_sugerido,
    normalize_pattern,
    parse_osu_filename,
)
from osu_pack_builder.infrastructure.songs_scanner import filter_song_folders
from osu_pack_builder.ui.theme import (
    COLOR_ACCENT_TEXT,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_SECONDARY,
)


class AddMapPanel(QFrame):
    """Panel for searching/dropping song folders, picking difficulty & pattern, and adding."""

    def __init__(
        self,
        get_folders: Callable[[], list[Path]],
        on_add_map: Callable[[Path, Path, str, str], bool],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PanelCard")
        self.setAcceptDrops(True)
        self._get_folders = get_folders
        self._on_add_map = on_add_map
        self._title_words: int | None = 1

        self.carpeta_actual: Path | None = None
        self.archivos_osu: list[Path] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel("Seleccionar canción desde Songs")
        title.setStyleSheet("font-size: 15px; font-weight: 600;")
        layout.addWidget(title)

        sub = QLabel("Busca por artista, título o arrastra la carpeta del mapa aquí")
        sub.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px;")
        layout.addWidget(sub)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.entry_buscar = QLineEdit()
        self.entry_buscar.setPlaceholderText("Buscar canción (ej. Kobaryo, Bookmaker, 2272322)...")
        self.entry_buscar.textChanged.connect(self._on_buscar)
        self.entry_buscar.returnPressed.connect(self._on_enter)
        search_row.addWidget(self.entry_buscar, 1)

        btn_browse = QPushButton("Examinar...")
        btn_browse.clicked.connect(self._seleccionar_manual)
        search_row.addWidget(btn_browse)
        layout.addLayout(search_row)

        self.list_resultados = QListWidget()
        self.list_resultados.setMaximumHeight(150)
        self.list_resultados.hide()
        self.list_resultados.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.list_resultados)

        self.lbl_folder = QLabel("Ninguna canción seleccionada")
        self.lbl_folder.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        self.lbl_folder.setWordWrap(True)
        layout.addWidget(self.lbl_folder)

        lbl_diff = QLabel("Dificultad (.osu)")
        lbl_diff.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(lbl_diff)

        self.combo_osus = QComboBox()
        self.combo_osus.addItem("(Primero busca y selecciona un mapa)")
        self.combo_osus.currentTextChanged.connect(self._on_cambio_osu)
        layout.addWidget(self.combo_osus)

        lbl_pat = QLabel("Tipo de patrón")
        lbl_pat.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(lbl_pat)

        self.pattern_group = QButtonGroup(self)
        self.pattern_group.setExclusive(True)
        self._pattern_buttons: dict[str, QPushButton] = {}
        row_pat = QHBoxLayout()
        row_pat.setSpacing(6)
        for opt in ("DJ", "CJ", "SJ", "ANCHOR", "Ninguno"):
            btn = QPushButton(opt)
            btn.setObjectName("SegmentedBtn")
            btn.setCheckable(True)
            btn.setChecked(opt == "Ninguno")
            btn.clicked.connect(self._update_preview)
            self.pattern_group.addButton(btn)
            self._pattern_buttons[opt] = btn
            row_pat.addWidget(btn)
        layout.addLayout(row_pat)

        lbl_ver = QLabel("Versión parafraseada (opcional)")
        lbl_ver.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(lbl_ver)

        self.entry_custom_version = QLineEdit()
        self.entry_custom_version.setPlaceholderText("Vacío = recorte automático...")
        self.entry_custom_version.textChanged.connect(self._update_preview)
        layout.addWidget(self.entry_custom_version)

        # Live preview pill
        preview_box = QFrame()
        preview_box.setObjectName("PreviewPill")
        p_layout = QVBoxLayout(preview_box)
        p_layout.setContentsMargins(12, 8, 12, 8)
        p_layout.setSpacing(2)
        lbl_p_title = QLabel("Vista previa en el pack")
        lbl_p_title.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 11px;")
        p_layout.addWidget(lbl_p_title)
        self.lbl_preview = QLabel("Selecciona una dificultad para ver el nombre resultante")
        self.lbl_preview.setWordWrap(True)
        self.lbl_preview.setStyleSheet(f"color: {COLOR_ACCENT_TEXT}; font-weight: 600; font-size: 12px;")
        p_layout.addWidget(self.lbl_preview)
        layout.addWidget(preview_box)

        layout.addStretch()

        self.btn_add = QPushButton("+ Añadir dificultad al pack")
        self.btn_add.setObjectName("PrimaryBtn")
        self.btn_add.setMinimumHeight(38)
        self.btn_add.setEnabled(False)
        self.btn_add.clicked.connect(self._handle_add)
        layout.addWidget(self.btn_add)

    def focus_search(self) -> None:
        """Focus and select the search input (used by Ctrl+K)."""
        self.entry_buscar.setFocus()
        self.entry_buscar.selectAll()

    def set_title_words(self, title_words: int | None) -> None:
        """Update title word-cutter setting and refresh live preview."""
        self._title_words = title_words
        self._update_preview()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if Path(url.toLocalFile()).is_dir():
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.is_dir():
                self._cargar_carpeta(path)
                break

    def _on_buscar(self, texto: str) -> None:
        query = texto.strip().lower()
        self.list_resultados.clear()
        if not query:
            self.list_resultados.hide()
            return

        coincidencias = filter_song_folders(self._get_folders(), query, limit=8)
        if not coincidencias:
            item = QListWidgetItem("No se encontraron mapas en Songs")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list_resultados.addItem(item)
        else:
            for carpeta in coincidencias:
                item = QListWidgetItem(carpeta.name)
                item.setData(Qt.ItemDataRole.UserRole, carpeta)
                self.list_resultados.addItem(item)
        self.list_resultados.show()

    def _on_enter(self) -> None:
        coincidencias = filter_song_folders(self._get_folders(), self.entry_buscar.text(), limit=1)
        if coincidencias:
            self._elegir_desde_busqueda(coincidencias[0])

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        carpeta = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(carpeta, Path):
            self._elegir_desde_busqueda(carpeta)

    def _elegir_desde_busqueda(self, carpeta: Path) -> None:
        self.entry_buscar.clear()
        self.list_resultados.hide()
        self._cargar_carpeta(carpeta)

    def _seleccionar_manual(self) -> None:
        ruta = QFileDialog.getExistingDirectory(self, "Selecciona la Carpeta del Mapa")
        if ruta:
            self._cargar_carpeta(Path(ruta))

    def _cargar_carpeta(self, carpeta: Path) -> None:
        archivos_osu = [f for f in carpeta.iterdir() if f.is_file() and f.suffix == ".osu"]
        if not archivos_osu:
            QMessageBox.warning(
                self, "Atención", f"La carpeta '{carpeta.name}' no contiene archivos .osu."
            )
            return

        self.carpeta_actual = carpeta
        self.archivos_osu = archivos_osu
        self.lbl_folder.setText(f"Carpeta: {carpeta.name}")
        self.lbl_folder.setStyleSheet(f"color: {COLOR_ACCENT_TEXT}; font-weight: 600; font-size: 12px;")

        nombres = [f.name for f in archivos_osu]
        self.combo_osus.blockSignals(True)
        self.combo_osus.clear()
        self.combo_osus.addItems(nombres)
        self.combo_osus.blockSignals(False)
        self._on_cambio_osu(nombres[0])
        self.btn_add.setEnabled(True)

    def _on_cambio_osu(self, valor_osu: str) -> None:
        sugerido = detectar_patron_sugerido(valor_osu)
        target = sugerido if sugerido in self._pattern_buttons else "Ninguno"
        self._pattern_buttons[target].setChecked(True)
        self._update_preview()

    def _update_preview(self) -> None:
        if not self.archivos_osu:
            self.lbl_preview.setText("Selecciona una dificultad para ver el nombre resultante")
            return
        osu_name = self.combo_osus.currentText()
        checked = self.pattern_group.checkedButton()
        patron = normalize_pattern(checked.text() if checked else "")
        custom = self.entry_custom_version.text().strip()
        preview = build_version_name(
            parse_osu_filename(osu_name, title_words=self._title_words),
            pattern=patron,
            custom_version=custom,
        )
        self.lbl_preview.setText(preview)

    def _handle_add(self) -> None:
        if not self.carpeta_actual or not self.archivos_osu:
            return

        nombre_elegido = self.combo_osus.currentText()
        osu_elegido = next((f for f in self.archivos_osu if f.name == nombre_elegido), None)
        if not osu_elegido:
            QMessageBox.critical(self, "Error", "No se encontró el archivo .osu seleccionado.")
            return

        checked = self.pattern_group.checkedButton()
        patron = checked.text() if checked else "Ninguno"
        custom_version = self.entry_custom_version.text().strip()

        if self._on_add_map(self.carpeta_actual, osu_elegido, patron, custom_version):
            self.reset_selection()

    def reset_selection(self) -> None:
        """Reset panel inputs after successfully adding a map."""
        self.combo_osus.blockSignals(True)
        self.combo_osus.clear()
        self.combo_osus.addItem("(Busca otra canción arriba para continuar)")
        self.combo_osus.blockSignals(False)
        self._pattern_buttons["Ninguno"].setChecked(True)
        self.entry_custom_version.clear()
        self.btn_add.setEnabled(False)
        self.lbl_folder.setText("Busca arriba para agregar el siguiente mapa...")
        self.lbl_folder.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        self.carpeta_actual = None
        self.archivos_osu = []
        self._update_preview()
