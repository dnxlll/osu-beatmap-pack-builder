"""Main PySide6 window using the Obsidian Dark + Rosa osu! sidebar dashboard layout."""

import logging
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from osu_pack_builder.application.add_map import add_map_to_pack
from osu_pack_builder.application.remove_map import remove_map_from_pack
from osu_pack_builder.application.update_map import clear_custom_versions, update_map_in_pack
from osu_pack_builder.domain.models import APP_VERSION, MAX_OSU_FILENAME_LEN
from osu_pack_builder.domain.naming import (
    build_version_name,
    detectar_patron_sugerido,
    normalize_pattern,
    parse_osu_filename,
)
from osu_pack_builder.infrastructure.pack_repository import PackRepository
from osu_pack_builder.infrastructure.songs_scanner import detect_songs_dir, list_song_folders
from osu_pack_builder.infrastructure.updater import ReleaseInfo, launch_windows_self_replace
from osu_pack_builder.ui.components.add_map_panel import AddMapPanel
from osu_pack_builder.ui.components.base_map_panel import BaseMapPanel
from osu_pack_builder.ui.components.kpi_strip import KpiStrip
from osu_pack_builder.ui.components.pack_list_panel import PackListPanel
from osu_pack_builder.ui.components.sidebar import Sidebar
from osu_pack_builder.ui.dialogs import (
    EditMapDialog,
    GuideDialog,
    ParafraseoDialog,
    PatronModalDialog,
    TitleCutterScopeDialog,
)
from osu_pack_builder.ui.theme import (
    COLOR_ACCENT_TEXT,
    COLOR_SUCCESS,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_SECONDARY,
    COLOR_WARNING,
)
from osu_pack_builder.ui.workers import (
    CheckUpdateWorker,
    DownloadUpdateWorker,
    GeneratePackWorker,
)

logger = logging.getLogger(__name__)

_TITLE_WORD_OPTIONS: dict[str, int | None] = {
    "1 palabra": 1,
    "2 palabras": 2,
    "3 palabras": 3,
    "Completo": None,
}

_PAGE_META: dict[str, tuple[str, str]] = {
    "overview": ("Resumen", "Estado general de tu beatmap pack"),
    "maps": ("Mapas del pack", "Galería completa con filtros, edición y vista previa"),
    "add": ("Añadir mapa", "Busca canciones y mira crecer tu pack en tiempo real"),
    "base": ("Carpeta base", "Selecciona tu plantilla init_file o descarga MARATHON.mp3"),
    "settings": ("Ajustes", "Carpeta Songs, cortador de nombres y actualizaciones"),
}


class BeatmapPackApp(QMainWindow):
    """Main PySide6 window with Obsidian Dark sidebar navigation and live pack preview."""

    def __init__(self, repository: PackRepository, default_creator: str = "") -> None:
        super().__init__()
        self.repository = repository
        self.default_creator = default_creator

        self.setWindowTitle("osu! BeatmapPack Builder")
        self.resize(1200, 760)
        self.setMinimumSize(980, 640)

        self.songs_dir: Path = detect_songs_dir()
        self.carpetas_songs: list[Path] = []
        self._current_title_words_label: str = "1 palabra"
        self._worker: GeneratePackWorker | None = None
        self._available_release: ReleaseInfo | None = None
        self._update_check_worker: CheckUpdateWorker | None = None
        self._update_dl_worker: DownloadUpdateWorker | None = None

        self._cargar_indice_songs()
        self._build_layout()
        self._setup_shortcuts()
        self._select_page("add")
        self._refresh_all_views()
        QTimer.singleShot(1200, lambda: self._start_update_check(interactive=False))

    def _cargar_indice_songs(self) -> None:
        try:
            self.carpetas_songs = list_song_folders(self.songs_dir)
        except OSError as exc:
            logger.error("No se pudo leer el directorio Songs: %s", exc)
            QMessageBox.warning(
                self,
                "Error al leer Songs",
                f"No se pudo leer el directorio Songs:\n{exc}\n\n"
                "Ve a Ajustes para seleccionar otra carpeta.",
            )
            self.carpetas_songs = []

    def _setup_shortcuts(self) -> None:
        shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        shortcut.activated.connect(self._on_quick_search)

    def _build_layout(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = Sidebar(
            on_select_page=self._select_page,
            on_quick_search=self._on_quick_search,
            on_open_guide=lambda: GuideDialog(self).exec(),
        )
        body.addWidget(self.sidebar)

        main_host = QWidget()
        main_layout = QVBoxLayout(main_host)
        main_layout.setContentsMargins(24, 18, 24, 14)
        main_layout.setSpacing(14)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        self.lbl_page_title = QLabel("Añadir mapa")
        self.lbl_page_title.setStyleSheet("font-size: 20px; font-weight: 700;")
        top_bar.addWidget(self.lbl_page_title)

        self.lbl_page_sub = QLabel("")
        self.lbl_page_sub.setStyleSheet(
            f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px; padding-left: 6px;"
        )
        top_bar.addWidget(self.lbl_page_sub, 0, Qt.AlignmentFlag.AlignVCenter)
        top_bar.addStretch()

        self.btn_update = QPushButton("Buscar actualización")
        self.btn_update.setToolTip("Comprobar si hay una nueva versión en GitHub")
        self.btn_update.clicked.connect(self._on_update_button_clicked)
        top_bar.addWidget(self.btn_update)

        self.btn_generate = QPushButton("Generar Pack")
        self.btn_generate.setObjectName("PrimaryBtn")
        self.btn_generate.setMinimumHeight(34)
        self.btn_generate.setMinimumWidth(130)
        self.btn_generate.clicked.connect(self._generar_pack_final)
        top_bar.addWidget(self.btn_generate)
        main_layout.addLayout(top_bar)

        self.kpi_strip = KpiStrip()
        main_layout.addWidget(self.kpi_strip)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.hide()
        main_layout.addWidget(self.progress_bar)

        self.stack = QStackedWidget()
        self._page_indices: dict[str, int] = {}
        self._build_pages()
        main_layout.addWidget(self.stack, 1)

        body.addWidget(main_host, 1)
        outer.addLayout(body, 1)

        status_bar = QFrame()
        status_bar.setObjectName("StatusBar")
        status_bar.setFixedHeight(28)
        sb_layout = QHBoxLayout(status_bar)
        sb_layout.setContentsMargins(16, 0, 16, 0)

        self.lbl_status_left = QLabel("")
        self.lbl_status_left.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 11px;")
        sb_layout.addWidget(self.lbl_status_left)
        sb_layout.addStretch()

        lbl_credit = QLabel(f"Creado por DanExl  ·  v{APP_VERSION}")
        lbl_credit.setStyleSheet(
            f"color: {COLOR_TEXT_MUTED}; font-size: 11px; font-family: 'Cascadia Mono', Consolas;"
        )
        sb_layout.addWidget(lbl_credit)
        outer.addWidget(status_bar)

    def _build_pages(self) -> None:
        # 1. Overview
        overview = QWidget()
        ov_layout = QVBoxLayout(overview)
        ov_layout.setContentsMargins(0, 0, 0, 0)
        ov_layout.setSpacing(14)

        top_cards = QHBoxLayout()
        top_cards.setSpacing(14)

        card_ready = QFrame()
        card_ready.setObjectName("PanelCard")
        cr_layout = QVBoxLayout(card_ready)
        cr_layout.setContentsMargins(18, 16, 18, 16)
        cr_layout.setSpacing(8)
        lbl_r = QLabel("Estado de preparación")
        lbl_r.setStyleSheet("font-size: 15px; font-weight: 600;")
        cr_layout.addWidget(lbl_r)
        self.lbl_overview_base = QLabel("")
        self.lbl_overview_base.setWordWrap(True)
        cr_layout.addWidget(self.lbl_overview_base)
        self.lbl_overview_songs = QLabel("")
        self.lbl_overview_songs.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px;")
        self.lbl_overview_songs.setWordWrap(True)
        cr_layout.addWidget(self.lbl_overview_songs)
        cr_layout.addStretch()

        row_ov = QHBoxLayout()
        btn_go_base = QPushButton("Configurar carpeta base")
        btn_go_base.clicked.connect(lambda: self._select_page("base"))
        row_ov.addWidget(btn_go_base)
        btn_go_add = QPushButton("+ Añadir mapa")
        btn_go_add.setObjectName("PrimaryBtn")
        btn_go_add.clicked.connect(lambda: self._select_page("add"))
        row_ov.addWidget(btn_go_add)
        cr_layout.addLayout(row_ov)
        top_cards.addWidget(card_ready, 1)

        card_actions = QFrame()
        card_actions.setObjectName("PanelCard")
        ca_layout = QVBoxLayout(card_actions)
        ca_layout.setContentsMargins(18, 16, 18, 16)
        ca_layout.setSpacing(8)
        lbl_a = QLabel("Cortador de nombre activo")
        lbl_a.setStyleSheet("font-size: 15px; font-weight: 600;")
        ca_layout.addWidget(lbl_a)
        self.lbl_overview_cutter = QLabel(
            "Recorte actual: 1 palabra. Puedes ajustarlo en Ajustes para cambiar los nombres."
        )
        self.lbl_overview_cutter.setWordWrap(True)
        self.lbl_overview_cutter.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px;")
        ca_layout.addWidget(self.lbl_overview_cutter)
        ca_layout.addStretch()
        btn_go_set = QPushButton("Abrir ajustes")
        btn_go_set.clicked.connect(lambda: self._select_page("settings"))
        ca_layout.addWidget(btn_go_set, 0, Qt.AlignmentFlag.AlignLeft)
        top_cards.addWidget(card_actions, 1)
        ov_layout.addLayout(top_cards)

        self.overview_pack_panel = PackListPanel(
            on_remove_map=self._handle_remove_map,
            on_edit_map=self._handle_edit_map,
            get_songs_dir=lambda: self.songs_dir,
            compact_mode=True,
            on_view_all=lambda: self._select_page("maps"),
        )
        ov_layout.addWidget(self.overview_pack_panel, 1)
        self._page_indices["overview"] = self.stack.addWidget(overview)

        # 2. Full Maps Gallery
        self.pack_panel = PackListPanel(
            on_remove_map=self._handle_remove_map,
            on_clear_pack=self._handle_clear_pack,
            on_edit_map=self._handle_edit_map,
            get_songs_dir=lambda: self.songs_dir,
            compact_mode=False,
        )
        self._page_indices["maps"] = self.stack.addWidget(self.pack_panel)

        # 3. Add Map (Split: Form + Live Pack en curso)
        add_page = QWidget()
        add_layout = QHBoxLayout(add_page)
        add_layout.setContentsMargins(0, 0, 0, 0)
        add_layout.setSpacing(14)

        self.add_panel = AddMapPanel(
            get_folders=lambda: self.carpetas_songs,
            on_add_map=self._handle_add_map,
        )
        add_layout.addWidget(self.add_panel, 55)

        self.live_pack_panel = PackListPanel(
            on_remove_map=self._handle_remove_map,
            on_edit_map=self._handle_edit_map,
            get_songs_dir=lambda: self.songs_dir,
            compact_mode=True,
            on_view_all=lambda: self._select_page("maps"),
        )
        add_layout.addWidget(self.live_pack_panel, 45)
        self._page_indices["add"] = self.stack.addWidget(add_page)

        # 4. Base Folder
        base_page = QWidget()
        base_layout = QVBoxLayout(base_page)
        base_layout.setContentsMargins(0, 0, 0, 0)
        self.base_panel = BaseMapPanel(
            get_folders=lambda: self.carpetas_songs,
            on_base_changed=lambda _p: self._update_status_and_kpi(),
        )
        base_layout.addWidget(self.base_panel)
        base_layout.addStretch()
        self._page_indices["base"] = self.stack.addWidget(base_page)

        # 5. Settings
        settings_page = QWidget()
        set_layout = QVBoxLayout(settings_page)
        set_layout.setContentsMargins(0, 0, 0, 0)
        set_layout.setSpacing(14)

        songs_card = QFrame()
        songs_card.setObjectName("PanelCard")
        sc_layout = QVBoxLayout(songs_card)
        sc_layout.setContentsMargins(18, 16, 18, 16)
        sc_layout.setSpacing(8)
        lbl_sc = QLabel("Directorio Songs de osu!")
        lbl_sc.setStyleSheet("font-size: 15px; font-weight: 600;")
        sc_layout.addWidget(lbl_sc)
        self.lbl_settings_songs = QLabel("")
        self.lbl_settings_songs.setStyleSheet(f"color: {COLOR_ACCENT_TEXT}; font-size: 12px;")
        self.lbl_settings_songs.setWordWrap(True)
        sc_layout.addWidget(self.lbl_settings_songs)
        btn_change_songs = QPushButton("Cambiar carpeta Songs...")
        btn_change_songs.clicked.connect(self._cambiar_directorio_songs)
        sc_layout.addWidget(btn_change_songs, 0, Qt.AlignmentFlag.AlignLeft)
        set_layout.addWidget(songs_card)

        cutter_card = QFrame()
        cutter_card.setObjectName("PanelCard")
        cc_layout = QVBoxLayout(cutter_card)
        cc_layout.setContentsMargins(18, 16, 18, 16)
        cc_layout.setSpacing(8)
        lbl_cc = QLabel("Cortador de nombre de dificultad")
        lbl_cc.setStyleSheet("font-size: 15px; font-weight: 600;")
        cc_layout.addWidget(lbl_cc)
        lbl_cc_sub = QLabel(
            "Elige cuántas palabras del título conservar al nombrar automáticamente cada dificultad."
        )
        lbl_cc_sub.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px;")
        cc_layout.addWidget(lbl_cc_sub)

        self.title_words_group = QButtonGroup(self)
        self.title_words_group.setExclusive(True)
        self._title_word_buttons: dict[str, QPushButton] = {}
        row_cutter = QHBoxLayout()
        row_cutter.setSpacing(8)
        for label in _TITLE_WORD_OPTIONS:
            btn = QPushButton(label)
            btn.setObjectName("SegmentedBtn")
            btn.setCheckable(True)
            btn.setChecked(label == "1 palabra")
            btn.clicked.connect(lambda _=False, lbl=label: self._on_title_words_change(lbl))
            self.title_words_group.addButton(btn)
            self._title_word_buttons[label] = btn
            row_cutter.addWidget(btn)
        cc_layout.addLayout(row_cutter)
        set_layout.addWidget(cutter_card)

        set_layout.addStretch()
        self._page_indices["settings"] = self.stack.addWidget(settings_page)

    def _select_page(self, key: str) -> None:
        if key not in self._page_indices:
            return
        self.stack.setCurrentIndex(self._page_indices[key])
        self.sidebar.set_active_page(key)
        title, sub = _PAGE_META[key]
        self.lbl_page_title.setText(title)
        self.lbl_page_sub.setText(sub)

    def _on_quick_search(self) -> None:
        self._select_page("add")
        self.add_panel.focus_search()

    def _refresh_all_views(self, pack: dict[str, dict] | None = None) -> None:
        current_pack = pack if pack is not None else self.repository.load()
        self.pack_panel.render_pack(current_pack)
        self.live_pack_panel.render_pack(current_pack)
        self.overview_pack_panel.render_pack(current_pack)
        self._update_status_and_kpi(current_pack)

    def _update_status_and_kpi(self, pack: dict[str, dict] | None = None) -> None:
        current_pack = pack if pack is not None else self.repository.load()
        valid_count = sum(1 for m in current_pack.values() if isinstance(m, dict))
        init_file = self.base_panel.init_file

        self.sidebar.set_map_count(valid_count)
        self.kpi_strip.update_stats(current_pack, init_file)

        base_str = init_file.name if (init_file and init_file.exists()) else "Sin seleccionar"
        self.lbl_status_left.setText(
            f"Base: {base_str}  ·  Songs: {len(self.carpetas_songs)} carpetas  ·  {valid_count} mapas"
        )
        self.lbl_settings_songs.setText(f"{self.songs_dir} ({len(self.carpetas_songs)} carpetas)")
        self.lbl_overview_songs.setText(
            f"Songs activo: {self.songs_dir} ({len(self.carpetas_songs)} carpetas)"
        )
        if init_file and init_file.exists():
            self.lbl_overview_base.setText(f"Carpeta base lista: {init_file.name}")
            self.lbl_overview_base.setStyleSheet(f"color: {COLOR_SUCCESS}; font-weight: 600;")
        else:
            self.lbl_overview_base.setText(
                "Falta seleccionar una carpeta base (init_file) antes de generar."
            )
            self.lbl_overview_base.setStyleSheet(f"color: {COLOR_WARNING}; font-weight: 600;")

    def _on_title_words_change(self, selection: str) -> None:
        if selection == self._current_title_words_label:
            return

        pack = self.repository.load()
        manual_count = sum(
            1 for m in pack.values() if isinstance(m, dict) and m.get("__custom_version__")
        )
        if manual_count > 0:
            dialogo = TitleCutterScopeDialog(self, selection_label=selection, manual_count=manual_count)
            if dialogo.exec() != TitleCutterScopeDialog.DialogCode.Accepted or not dialogo.resultado:
                self._title_word_buttons[self._current_title_words_label].setChecked(True)
                return
            if dialogo.resultado == "all":
                pack = clear_custom_versions(self.repository)

        self._current_title_words_label = selection
        words = _TITLE_WORD_OPTIONS.get(selection, 1)
        self.pack_panel.set_title_words(words)
        self.live_pack_panel.set_title_words(words)
        self.overview_pack_panel.set_title_words(words)
        self.add_panel.set_title_words(words)
        self.lbl_overview_cutter.setText(
            f"Recorte actual: {selection}. Puedes ajustarlo en Ajustes para cambiar los nombres."
        )
        if pack:
            self._refresh_all_views(pack)

    def _cambiar_directorio_songs(self) -> None:
        nueva_ruta = QFileDialog.getExistingDirectory(self, "Selecciona tu carpeta Songs de osu!")
        if nueva_ruta:
            self.songs_dir = Path(nueva_ruta)
            self._cargar_indice_songs()
            self._update_status_and_kpi()

    def _handle_add_map(
        self,
        carpeta: Path,
        osu_elegido: Path,
        patron_actual: str,
        version_personalizada: str,
    ) -> bool:
        if not patron_actual or patron_actual == "Ninguno":
            sugerido = detectar_patron_sugerido(osu_elegido.name)
            dialogo = PatronModalDialog(self, map_name=osu_elegido.name, sugerido=sugerido)
            if dialogo.exec() != PatronModalDialog.DialogCode.Accepted or dialogo.resultado is None:
                return False
            patron_actual = dialogo.resultado

        patron_para_guardar = normalize_pattern(patron_actual)

        try:
            _, pack = add_map_to_pack(
                carpeta,
                osu_elegido,
                repository=self.repository,
                patron=patron_para_guardar,
                custom_version=version_personalizada,
            )
            tag_msg = f" [{patron_para_guardar}]" if patron_para_guardar else ""
            QMessageBox.information(self, "Éxito", f"Dificultad{tag_msg} agregada al pack.")
            self._refresh_all_views(pack)
            return True
        except Exception as exc:
            logger.exception("Error al agregar mapa al pack")
            QMessageBox.critical(
                self, "Error al guardar", f"Ocurrió un error al procesar el mapa:\n{exc}"
            )
            return False

    def _handle_edit_map(self, indice: str) -> None:
        pack = self.repository.load()
        mapa = pack.get(indice)
        if not isinstance(mapa, dict):
            return

        osu_key = next((k for k in mapa if k.endswith(".osu")), "")
        available_osus: list[Path] = []
        folder: Path | None = None

        if osu_key:
            candidate_dir = Path(mapa[osu_key]).parent
            if not candidate_dir.exists():
                fallback_dir = self.songs_dir / candidate_dir.name
                if fallback_dir.exists():
                    candidate_dir = fallback_dir
            if candidate_dir.exists() and candidate_dir.is_dir():
                folder = candidate_dir
                available_osus = [
                    f for f in candidate_dir.iterdir() if f.is_file() and f.suffix == ".osu"
                ]

        current_pattern = normalize_pattern(mapa.get("__pattern__") or mapa.get("patron"))
        current_custom = mapa.get("__custom_version__") or ""
        title_words = _TITLE_WORD_OPTIONS.get(self._current_title_words_label, 1)
        suggested_version = (
            build_version_name(
                parse_osu_filename(osu_key, title_words=title_words),
                pattern=current_pattern,
            )
            if osu_key and not current_custom
            else ""
        )

        dialogo = EditMapDialog(
            self,
            indice=indice,
            current_osu_name=osu_key,
            available_osus=available_osus,
            current_pattern=current_pattern,
            current_custom_version=current_custom,
            suggested_version=suggested_version,
        )
        if dialogo.exec() != EditMapDialog.DialogCode.Accepted or dialogo.resultado is None:
            return

        selected_osu, new_pattern, new_custom = dialogo.resultado
        try:
            updated_pack = update_map_in_pack(
                index=indice,
                repository=self.repository,
                patron=new_pattern,
                custom_version=new_custom,
                folder=folder if selected_osu is not None else None,
                selected_osu=selected_osu,
            )
            self._refresh_all_views(updated_pack)
        except Exception as exc:
            logger.exception("Error al editar mapa #%s", indice)
            QMessageBox.critical(self, "Error al editar", f"No se pudo actualizar el mapa:\n{exc}")

    def _handle_remove_map(self, indice: str) -> None:
        try:
            pack = remove_map_from_pack(indice, self.repository)
            self._refresh_all_views(pack)
        except OSError as exc:
            logger.exception("Error al eliminar mapa #%s", indice)
            QMessageBox.critical(self, "Error", f"No se pudo eliminar el mapa:\n{exc}")

    def _handle_clear_pack(self) -> None:
        reply = QMessageBox.question(self, "Confirmar", "¿Seguro que deseas vaciar el pack actual?")
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repository.clear()
            self._refresh_all_views({})
            QMessageBox.information(self, "Listo", "El pack ha sido vaciado.")
        except OSError as exc:
            QMessageBox.critical(self, "Error", f"No se pudo vaciar el pack:\n{exc}")

    def _on_worker_paraphrase(
        self,
        indice: str,
        clave_osu: str,
        version_original: str,
        prefix_base: str,
    ) -> None:
        dialogo = ParafraseoDialog(
            self,
            prefix_base=prefix_base,
            version_original=version_original,
            max_len=MAX_OSU_FILENAME_LEN,
        )
        if dialogo.exec() == ParafraseoDialog.DialogCode.Accepted and dialogo.resultado:
            reply = dialogo.resultado
        else:
            reply = version_original
        if self._worker is not None:
            self._worker.provide_paraphrase_reply(reply)

    def _on_worker_finished(self, carpeta_generada: Path, cantidad: int) -> None:
        self.progress_bar.hide()
        self.btn_generate.setEnabled(True)
        self.btn_generate.setText("Generar Pack")
        self._worker = None
        QMessageBox.information(
            self,
            "Pack generado con éxito",
            f"Se generaron {cantidad} archivo(s) .osu correctamente en:\n"
            f"{carpeta_generada.resolve()}",
        )
        self._refresh_all_views()

    def _on_worker_failed(self, error_msg: str) -> None:
        self.progress_bar.hide()
        self.btn_generate.setEnabled(True)
        self.btn_generate.setText("Generar Pack")
        self._worker = None
        QMessageBox.critical(
            self, "Error al generar", f"Ocurrió un error inesperado al generar el pack:\n{error_msg}"
        )

    def _generar_pack_final(self) -> None:
        init_file = self.base_panel.init_file
        if not init_file or not init_file.exists():
            QMessageBox.critical(
                self,
                "Falta carpeta base",
                "Debes seleccionar una carpeta base válida (init_file) en la pestaña 'Carpeta base'.",
            )
            self._select_page("base")
            return

        if not self.repository.load():
            QMessageBox.critical(
                self,
                "Pack vacío",
                "Debes agregar al menos un mapa antes de generar el pack.",
            )
            self._select_page("add")
            return

        self.btn_generate.setEnabled(False)
        self.btn_generate.setText("Generando...")
        self.progress_bar.setRange(0, 0)
        self.progress_bar.show()

        title_words = _TITLE_WORD_OPTIONS.get(self._current_title_words_label, 1)
        self._worker = GeneratePackWorker(
            init_file=init_file,
            repository=self.repository,
            default_creator=self.default_creator,
            title_words=title_words,
        )
        self._worker.paraphrase_requested.connect(self._on_worker_paraphrase)
        self._worker.finished_ok.connect(self._on_worker_finished)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.start()

    def _set_update_button_available(self, version: str) -> None:
        self.btn_update.setObjectName("SuccessBtn")
        self.btn_update.setText(f"Instalar v{version}")
        self.btn_update.setToolTip(f"Nueva versión v{version} disponible. Haz clic para instalar.")
        self.btn_update.style().unpolish(self.btn_update)
        self.btn_update.style().polish(self.btn_update)

    def _start_update_check(self, interactive: bool) -> None:
        if self._update_check_worker is not None and self._update_check_worker.isRunning():
            return
        if interactive:
            self.btn_update.setEnabled(False)
            self.btn_update.setText("Buscando...")
        self._update_check_worker = CheckUpdateWorker(interactive=interactive)
        self._update_check_worker.result_ready.connect(self._on_update_check_done)
        self._update_check_worker.start()

    def _on_update_check_done(
        self,
        info: ReleaseInfo | None,
        interactive: bool,
        error_msg: str,
    ) -> None:
        self.btn_update.setEnabled(True)
        if info is not None:
            self._available_release = info
            self._set_update_button_available(info.version)
            if interactive:
                self._prompt_install_update(info)
            return

        self.btn_update.setText("Buscar actualización")
        if interactive:
            if error_msg:
                QMessageBox.warning(
                    self,
                    "Error al buscar actualización",
                    f"No se pudo conectar con GitHub:\n{error_msg}",
                )
            else:
                QMessageBox.information(
                    self,
                    "Sin actualizaciones",
                    f"Ya tienes la versión más reciente (v{APP_VERSION}).",
                )

    def _on_update_button_clicked(self) -> None:
        if self._available_release is not None:
            self._prompt_install_update(self._available_release)
        else:
            self._start_update_check(interactive=True)

    def _prompt_install_update(self, info: ReleaseInfo) -> None:
        notes_preview = f"\n\nNotas:\n{info.notes[:400]}" if info.notes else ""
        reply = QMessageBox.question(
            self,
            f"Nueva versión v{info.version}",
            f"Está disponible la versión v{info.version} (tienes v{APP_VERSION}).{notes_preview}\n\n"
            "¿Deseas descargar e instalar la actualización ahora?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if not getattr(sys, "frozen", False) or not info.download_url:
            QDesktopServices.openUrl(QUrl(info.html_url))
            return

        dest = Path(tempfile.gettempdir()) / "osu-beatmap-pack-builder-update.exe"
        self.btn_update.setEnabled(False)
        self.btn_update.setText("Descargando...")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.show()

        self._update_dl_worker = DownloadUpdateWorker(info.download_url, dest)
        self._update_dl_worker.progress_changed.connect(self._on_update_download_progress)
        self._update_dl_worker.finished_ok.connect(self._on_update_download_finished)
        self._update_dl_worker.failed.connect(self._on_update_download_failed)
        self._update_dl_worker.start()

    def _on_update_download_progress(self, downloaded: int, total: int) -> None:
        if total > 0:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(int(downloaded * 100 / total))
        else:
            self.progress_bar.setRange(0, 0)

    def _on_update_download_finished(self, new_exe: Path) -> None:
        self.progress_bar.hide()
        self.progress_bar.setRange(0, 0)
        launch_windows_self_replace(new_exe)
        QApplication.quit()

    def _on_update_download_failed(self, error_msg: str) -> None:
        self.progress_bar.hide()
        self.progress_bar.setRange(0, 0)
        self.btn_update.setEnabled(True)
        if self._available_release is not None:
            self._set_update_button_available(self._available_release.version)
        QMessageBox.critical(
            self,
            "Error al descargar actualización",
            f"No se pudo descargar la nueva versión:\n{error_msg}",
        )
