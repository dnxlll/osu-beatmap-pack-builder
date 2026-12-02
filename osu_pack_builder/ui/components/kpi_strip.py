"""Top KPI summary strip showing pack counts, pattern distribution, and base map status."""

from collections import Counter
from pathlib import Path

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from osu_pack_builder.domain.naming import normalize_pattern
from osu_pack_builder.ui.theme import (
    COLOR_SUCCESS,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_WARNING,
    PATTERN_STYLE,
)


class _KpiCell(QWidget):
    """Single KPI metric column inside the horizontal summary strip."""

    def __init__(self, label: str, dot_color: str, subtitle: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.dot = QLabel()
        self.dot.setFixedSize(7, 7)
        self.dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 3px;")
        top.addWidget(self.dot)

        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {COLOR_TEXT_SECONDARY}; font-size: 11px; font-weight: 500;")
        top.addWidget(lbl)
        top.addStretch()
        layout.addLayout(top)

        self.lbl_value = QLabel("0")
        self.lbl_value.setStyleSheet(
            f"color: {COLOR_TEXT_PRIMARY}; font-size: 20px; font-weight: 700;"
        )
        layout.addWidget(self.lbl_value)

        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(self.lbl_sub)

    def set_value(self, value: str, subtitle: str | None = None, dot_color: str | None = None) -> None:
        self.lbl_value.setText(value)
        if subtitle is not None:
            self.lbl_sub.setText(subtitle)
        if dot_color is not None:
            self.dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 3px;")


class KpiStrip(QFrame):
    """Horizontal summary strip displaying live pack statistics."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("KpiStrip")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(0)

        self._cells: dict[str, _KpiCell] = {}
        specs = [
            ("total", "Total mapas", COLOR_TEXT_PRIMARY, "en el pack actual"),
            ("DJ", "DJ", PATTERN_STYLE["DJ"][2], "Dense Jack"),
            ("CJ", "CJ", PATTERN_STYLE["CJ"][2], "Chordjack"),
            ("SJ", "SJ", PATTERN_STYLE["SJ"][2], "Speedjack"),
            ("ANCHOR", "ANCHOR", PATTERN_STYLE["ANCHOR"][2], "Anchor"),
            ("base", "Carpeta base", COLOR_WARNING, "Sin seleccionar"),
        ]

        for idx, (key, title, dot_c, sub) in enumerate(specs):
            if idx > 0:
                sep = QFrame()
                sep.setFrameShape(QFrame.Shape.VLine)
                sep.setStyleSheet("color: #1F242E; background-color: #1F242E; max-width: 1px;")
                sep.setFixedHeight(46)
                layout.addWidget(sep)
            cell = _KpiCell(title, dot_c, sub)
            self._cells[key] = cell
            layout.addWidget(cell, 1)

    def update_stats(self, pack: dict[str, dict], init_file: Path | None) -> None:
        """Refresh all KPI counters from the current pack and base file."""
        valid = [m for m in pack.values() if isinstance(m, dict)]
        counts = Counter(
            normalize_pattern(m.get("__pattern__") or m.get("patron")) for m in valid
        )
        self._cells["total"].set_value(str(len(valid)))
        for pat in ("DJ", "CJ", "SJ", "ANCHOR"):
            self._cells[pat].set_value(str(counts.get(pat, 0)))

        if init_file is not None and init_file.exists():
            short_name = init_file.name if len(init_file.name) <= 22 else f"{init_file.name[:20]}…"
            self._cells["base"].set_value("Lista", subtitle=short_name, dot_color=COLOR_SUCCESS)
        else:
            self._cells["base"].set_value("Pendiente", subtitle="Sin seleccionar", dot_color=COLOR_WARNING)
