"""Pack card gallery panel supporting both full responsive grid and compact live-preview modes."""

from collections import Counter
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from osu_pack_builder.domain.models import AUDIO_EXTENSIONS, IMAGE_EXTENSIONS
from osu_pack_builder.domain.naming import (
    build_version_name,
    limpiar_bpm_od,
    normalize_pattern,
    parse_osu_filename,
)
from osu_pack_builder.domain.osu_file import extract_background_filename
from osu_pack_builder.infrastructure.media_processor import load_thumbnail
from osu_pack_builder.ui.theme import (
    COLOR_ACCENT,
    COLOR_ACCENT_SOFT,
    COLOR_ACCENT_TEXT,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_SECONDARY,
    PATTERN_STYLE,
)

_THUMB_FULL = (96, 60)
_THUMB_COMPACT = (72, 48)


def _pil_to_qpixmap(pil_img) -> QPixmap:
    """Convert a PIL Image to an owned QPixmap."""
    rgb = pil_img.convert("RGB")
    w, h = rgb.size
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, w, h, w * 3, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class PackListPanel(QFrame):
    """Interactive responsive grid (or compact live list) of maps registered in pack.json."""

    def __init__(
        self,
        on_remove_map: Callable[[str], None],
        on_clear_pack: Callable[[], None] | None = None,
        on_edit_map: Callable[[str], None] | None = None,
        get_songs_dir: Callable[[], Path] | None = None,
        compact_mode: bool = False,
        on_view_all: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PanelCard")
        self._on_remove_map = on_remove_map
        self._on_clear_pack = on_clear_pack
        self._on_edit_map = on_edit_map
        self._get_songs_dir = get_songs_dir
        self._compact_mode = compact_mode
        self._thumb_size = _THUMB_COMPACT if compact_mode else _THUMB_FULL
        self._thumb_cache: dict[str, QPixmap | None] = {}

        self._last_pack: dict[str, dict] = {}
        self._active_filter: str = ""
        self._title_words: int | None = 1
        self._cards: list[QFrame] = []
        self._current_cols: int = 1

        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(80)
        self._resize_timer.timeout.connect(self._relayout_if_needed)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        self.lbl_title = QLabel("Pack en curso" if compact_mode else "Mapas del pack (0)")
        self.lbl_title.setStyleSheet("font-size: 15px; font-weight: 600;")
        title_col.addWidget(self.lbl_title)

        self.lbl_sub = QLabel(
            "Últimos mapas añadidos" if compact_mode else "Edita, filtra o quita mapas del pack"
        )
        self.lbl_sub.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 12px;")
        title_col.addWidget(self.lbl_sub)
        header.addLayout(title_col, 1)

        if compact_mode and on_view_all is not None:
            btn_all = QPushButton("Ver todos")
            btn_all.setObjectName("LinkBtn")
            btn_all.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_all.clicked.connect(on_view_all)
            header.addWidget(btn_all, 0, Qt.AlignmentFlag.AlignTop)

        self.btn_clear: QPushButton | None = None
        if not compact_mode and on_clear_pack is not None:
            self.btn_clear = QPushButton("Vaciar pack")
            self.btn_clear.setObjectName("DangerBtn")
            self.btn_clear.clicked.connect(on_clear_pack)
            header.addWidget(self.btn_clear, 0, Qt.AlignmentFlag.AlignTop)

        root.addLayout(header)

        self.filter_container = QWidget()
        self.filter_layout = QHBoxLayout(self.filter_container)
        self.filter_layout.setContentsMargins(0, 0, 0, 0)
        self.filter_layout.setSpacing(6)
        if compact_mode:
            self.filter_container.hide()
        root.addWidget(self.filter_container)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background: transparent;")
        self.grid_layout = QGridLayout(self.grid_host)
        self.grid_layout.setContentsMargins(0, 0, 4, 0)
        self.grid_layout.setSpacing(8)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_area.setWidget(self.grid_host)
        root.addWidget(self.scroll_area, 1)

    def _compute_columns(self, width: int) -> int:
        if self._compact_mode:
            return 1
        if width >= 1060:
            return 3
        if width >= 680:
            return 2
        return 1

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._resize_timer.start()

    def _relayout_if_needed(self) -> None:
        if not self._cards:
            return
        new_cols = self._compute_columns(self.scroll_area.viewport().width())
        if new_cols != self._current_cols:
            self._current_cols = new_cols
            self._relayout_cards()

    def _relayout_cards(self) -> None:
        while self.grid_layout.count():
            self.grid_layout.takeAt(0)

        for col in range(3):
            self.grid_layout.setColumnStretch(col, 1 if col < self._current_cols else 0)

        for idx, card in enumerate(self._cards):
            row = idx // self._current_cols
            col = idx % self._current_cols
            self.grid_layout.addWidget(card, row, col)

    def set_title_words(self, title_words: int | None) -> None:
        """Update the title word-count setting and refresh difficulty previews."""
        self._title_words = title_words
        if self._last_pack:
            self.render_pack(self._last_pack)

    def _toggle_filter(self, pattern: str) -> None:
        self._active_filter = "" if self._active_filter == pattern else pattern
        self.render_pack(self._last_pack)

    def _render_filter_bar(self, valid_entries: list[tuple[str, dict]]) -> None:
        if self._compact_mode:
            return
        while self.filter_layout.count():
            item = self.filter_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not valid_entries:
            return

        counts = Counter(
            normalize_pattern(m.get("__pattern__") or m.get("patron"))
            for _, m in valid_entries
        )

        is_all = self._active_filter == ""
        btn_all = QPushButton(f"Todos ({len(valid_entries)})")
        btn_all.setStyleSheet(
            f"background-color: {COLOR_ACCENT_SOFT if is_all else '#161922'}; "
            f"color: {COLOR_ACCENT_TEXT if is_all else COLOR_TEXT_SECONDARY}; "
            f"border: 1px solid {COLOR_ACCENT if is_all else '#262C38'}; "
            "padding: 4px 10px; font-size: 11px; border-radius: 5px;"
        )
        btn_all.clicked.connect(lambda: self._toggle_filter(""))
        self.filter_layout.addWidget(btn_all)

        for pattern, (_, pill_bg, pill_text) in PATTERN_STYLE.items():
            cnt = counts.get(pattern, 0)
            if cnt == 0:
                continue
            active = self._active_filter == pattern
            bg = pill_bg if (active or is_all) else "#161922"
            tc = pill_text if (active or is_all) else COLOR_TEXT_MUTED
            bd = pill_text if active else "#262C38"
            btn = QPushButton(f"{pattern}: {cnt}")
            btn.setStyleSheet(
                f"background-color: {bg}; color: {tc}; border: 1px solid {bd}; "
                "padding: 4px 10px; font-size: 11px; border-radius: 5px;"
            )
            btn.clicked.connect(lambda _=False, p=pattern: self._toggle_filter(p))
            self.filter_layout.addWidget(btn)

        self.filter_layout.addStretch()

    def render_pack(self, pack: dict[str, dict]) -> None:
        """Rebuild the card grid from the current pack dictionary."""
        self._last_pack = pack
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards.clear()

        valid_entries = [(idx, m) for idx, m in pack.items() if isinstance(m, dict)]
        count = len(valid_entries)
        label_word = "mapa" if count == 1 else "mapas"

        if self._compact_mode:
            self.lbl_title.setText("Pack en curso")
            self.lbl_sub.setText(f"{count} {label_word} en el pack (más recientes arriba)")
        else:
            self.lbl_title.setText(f"Mapas del pack ({count})")
            self.lbl_sub.setText("Haz clic en editar o filtrar para organizar tu pack")

        if self.btn_clear is not None:
            self.btn_clear.setEnabled(count > 0)

        if self._active_filter and not any(
            normalize_pattern(m.get("__pattern__") or m.get("patron")) == self._active_filter
            for _, m in valid_entries
        ):
            self._active_filter = ""

        self._render_filter_bar(valid_entries)

        if count == 0:
            empty = QLabel("Aún no has añadido mapas.\nEmpieza buscando una canción.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; padding: 40px;")
            self.grid_layout.setColumnStretch(0, 1)
            self.grid_layout.addWidget(empty, 0, 0)
            return

        if self._compact_mode:
            entries_to_show = list(reversed(valid_entries))
        else:
            entries_to_show = [
                (idx, m)
                for idx, m in valid_entries
                if not self._active_filter
                or normalize_pattern(m.get("__pattern__") or m.get("patron")) == self._active_filter
            ]

        self._current_cols = self._compute_columns(self.scroll_area.viewport().width())
        for indice, mapa in entries_to_show:
            self._cards.append(self._create_map_card(indice, mapa))
        self._relayout_cards()

    def _resolve_image_path(self, mapa: dict) -> Path | None:
        image_keys = [k for k in mapa if k.lower().endswith(IMAGE_EXTENSIONS)]
        if not image_keys:
            return None

        chosen_key = image_keys[0]
        if len(image_keys) > 1:
            osu_key = next((k for k in mapa if k.endswith(".osu")), None)
            if osu_key:
                osu_path = Path(mapa[osu_key])
                if osu_path.exists():
                    declared = extract_background_filename(
                        osu_path.read_text(encoding="utf-8", errors="ignore")
                    )
                    if declared and declared in mapa:
                        chosen_key = declared

        candidate = Path(mapa[chosen_key])
        if not candidate.exists() and self._get_songs_dir is not None:
            fallback = self._get_songs_dir() / candidate.parent.name / candidate.name
            if fallback.exists():
                return fallback
        return candidate

    def _get_pixmap(self, image_path: Path | None) -> QPixmap | None:
        if not image_path:
            return None
        key = f"{image_path}:{self._thumb_size[0]}x{self._thumb_size[1]}"
        if key not in self._thumb_cache:
            pil_img = load_thumbnail(image_path, size=self._thumb_size)
            self._thumb_cache[key] = _pil_to_qpixmap(pil_img) if pil_img is not None else None
        return self._thumb_cache[key]

    def _create_map_card(self, indice: str, mapa: dict) -> QFrame:
        card = QFrame()
        card.setObjectName("MapCard")

        body = QHBoxLayout(card)
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(10)

        img_path = self._resolve_image_path(mapa)
        pixmap = self._get_pixmap(img_path)

        thumb = QLabel()
        thumb.setFixedSize(*self._thumb_size)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if pixmap is not None:
            thumb.setPixmap(pixmap)
            thumb.setStyleSheet("border-radius: 6px;")
        else:
            thumb.setText("No hallada" if img_path is not None else "Sin BG")
            thumb.setStyleSheet(
                "background-color: #0E1015; color: #5A6273; "
                "border: 1px solid #1F242E; border-radius: 6px; font-size: 10px;"
            )
        body.addWidget(thumb, 0, Qt.AlignmentFlag.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        lbl_idx = QLabel(f"#{indice}")
        lbl_idx.setStyleSheet(
            f"color: {COLOR_TEXT_MUTED}; font-size: 11px; font-weight: 600; "
            "font-family: 'Cascadia Mono', Consolas;"
        )
        top_row.addWidget(lbl_idx)

        patron = normalize_pattern(mapa.get("__pattern__") or mapa.get("patron"))
        if patron:
            _, pill_bg, pill_text = PATTERN_STYLE.get(patron, ("", "#232834", "#D1D5DB"))
            badge = QLabel(patron)
            badge.setStyleSheet(
                f"background-color: {pill_bg}; color: {pill_text}; font-size: 10px; "
                "font-weight: 700; padding: 2px 7px; border-radius: 4px;"
            )
            top_row.addWidget(badge)

        top_row.addStretch()

        if self._on_edit_map is not None:
            btn_edit = QPushButton("✎")
            btn_edit.setObjectName("IconBtn")
            btn_edit.setToolTip("Editar dificultad, patrón o versión")
            btn_edit.setFixedSize(24, 22)
            btn_edit.clicked.connect(lambda _=False, i=indice: self._on_edit_map(i))
            top_row.addWidget(btn_edit)

        btn_del = QPushButton("✕")
        btn_del.setObjectName("IconDangerBtn")
        btn_del.setToolTip("Quitar del pack")
        btn_del.setFixedSize(24, 22)
        btn_del.clicked.connect(lambda _=False, i=indice: self._on_remove_map(i))
        top_row.addWidget(btn_del)
        info.addLayout(top_row)

        osu_name = next((k for k in mapa if k.endswith(".osu")), "Desconocido")
        lbl_title = QLabel(limpiar_bpm_od(osu_name))
        lbl_title.setWordWrap(True)
        lbl_title.setStyleSheet("font-size: 12px; font-weight: 600; color: #F1F3F7;")
        info.addWidget(lbl_title)

        custom_v = mapa.get("__custom_version__")
        if custom_v:
            preview_text = f"✎ {custom_v}"
            preview_color = COLOR_ACCENT_TEXT
        else:
            auto_v = build_version_name(
                parse_osu_filename(osu_name, title_words=self._title_words),
                pattern=patron,
            )
            preview_text = auto_v
            preview_color = COLOR_TEXT_SECONDARY

        lbl_preview = QLabel(preview_text)
        lbl_preview.setWordWrap(True)
        lbl_preview.setStyleSheet(f"color: {preview_color}; font-size: 11px;")
        info.addWidget(lbl_preview)

        audio_name = next(
            (k for k in mapa if k.lower().endswith(AUDIO_EXTENSIONS)),
            "Sin audio",
        )
        lbl_audio = QLabel(audio_name)
        lbl_audio.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 11px;")
        info.addWidget(lbl_audio)

        body.addLayout(info, 1)
        return card
