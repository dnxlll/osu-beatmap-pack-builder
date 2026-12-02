"""Left navigation sidebar with brand header, Ctrl+K quick search, and view tabs."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from osu_pack_builder.infrastructure.app_paths import get_bundled_resource


class Sidebar(QFrame):
    """Fixed-width left navigation sidebar inspired by modern dark desktop dashboards."""

    def __init__(
        self,
        on_select_page: Callable[[str], None],
        on_quick_search: Callable[[], None],
        on_open_guide: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(225)
        self._on_select_page = on_select_page

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 14)
        layout.setSpacing(6)

        # Brand row
        brand = QHBoxLayout()
        brand.setSpacing(9)
        brand.setContentsMargins(6, 0, 6, 8)
        icon_path = get_bundled_resource("assets/icon.ico")
        if icon_path.exists():
            lbl_icon = QLabel()
            pix = QPixmap(str(icon_path)).scaled(
                24,
                24,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            lbl_icon.setPixmap(pix)
            brand.addWidget(lbl_icon)

        lbl_brand = QLabel("Pack Builder")
        lbl_brand.setStyleSheet("font-size: 15px; font-weight: 700; color: #F1F3F7;")
        brand.addWidget(lbl_brand)
        brand.addStretch()
        layout.addLayout(brand)

        # Quick search trigger button (Ctrl K)
        btn_search = QPushButton()
        btn_search.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_search.setFixedHeight(34)
        btn_search.setStyleSheet(
            "QPushButton { background-color: #13161C; border: 1px solid #232834; "
            "border-radius: 6px; padding: 0 8px; text-align: left; }"
            "QPushButton:hover { border: 1px solid #353D4F; background-color: #181C24; }"
        )
        search_inner = QHBoxLayout(btn_search)
        search_inner.setContentsMargins(6, 0, 4, 0)
        lbl_s = QLabel("Buscar canción...")
        lbl_s.setStyleSheet("color: #5A6273; font-size: 12px;")
        lbl_s.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        search_inner.addWidget(lbl_s)
        search_inner.addStretch()

        lbl_kbd = QLabel("Ctrl K")
        lbl_kbd.setStyleSheet(
            "background-color: #1A1E27; color: #8B93A3; border: 1px solid #282E3B; "
            "border-radius: 4px; padding: 1px 5px; font-family: 'Cascadia Mono', Consolas; "
            "font-size: 10px;"
        )
        lbl_kbd.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        search_inner.addWidget(lbl_kbd)
        btn_search.clicked.connect(on_quick_search)
        layout.addWidget(btn_search)

        layout.addSpacing(8)

        # Navigation buttons
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, QPushButton] = {}

        nav_defs = [
            ("overview", "Resumen"),
            ("maps", "Mapas"),
            ("add", "Añadir mapa"),
            ("base", "Carpeta base"),
        ]
        for key, label in nav_defs:
            btn = QPushButton(label)
            btn.setObjectName("SidebarNavBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._on_select_page(k))
            self._nav_group.addButton(btn)
            self._nav_buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch()

        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color: #1C2029; background-color: #1C2029; max-height: 1px;")
        layout.addWidget(divider)
        layout.addSpacing(4)

        btn_guide = QPushButton("Guía paso a paso")
        btn_guide.setObjectName("SidebarNavBtn")
        btn_guide.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_guide.clicked.connect(on_open_guide)
        layout.addWidget(btn_guide)

        btn_settings = QPushButton("Ajustes")
        btn_settings.setObjectName("SidebarNavBtn")
        btn_settings.setCheckable(True)
        btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_settings.clicked.connect(lambda: self._on_select_page("settings"))
        self._nav_group.addButton(btn_settings)
        self._nav_buttons["settings"] = btn_settings
        layout.addWidget(btn_settings)

    def set_active_page(self, key: str) -> None:
        """Mark the corresponding sidebar item as active."""
        if key in self._nav_buttons:
            self._nav_buttons[key].setChecked(True)

    def set_map_count(self, count: int) -> None:
        """Update the live map counter displayed on the Mapas nav item."""
        if "maps" in self._nav_buttons:
            self._nav_buttons["maps"].setText(f"Mapas ({count})")
