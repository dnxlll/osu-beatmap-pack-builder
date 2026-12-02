"""Centralized Obsidian Dark + Rosa osu! design tokens and QSS stylesheet."""

COLOR_BG_CANVAS = "#0B0D11"
COLOR_BG_SIDEBAR = "#0E1015"
COLOR_BG_SURFACE = "#13161C"
COLOR_BG_ELEVATED = "#1A1E27"

COLOR_BORDER_SUBTLE = "#1C2029"
COLOR_BORDER_CARD = "#1F242E"
COLOR_BORDER_INPUT = "#262C38"

COLOR_TEXT_PRIMARY = "#F1F3F7"
COLOR_TEXT_SECONDARY = "#8B93A3"
COLOR_TEXT_MUTED = "#5A6273"

COLOR_ACCENT = "#E65C9C"
COLOR_ACCENT_HOVER = "#F272AE"
COLOR_ACCENT_SOFT = "#331626"
COLOR_ACCENT_TEXT = "#F472B6"

COLOR_PRIMARY = COLOR_ACCENT
COLOR_PRIMARY_HOVER = COLOR_ACCENT_HOVER
COLOR_ACCENT_BLUE = "#5CB2F5"

COLOR_SUCCESS = "#22C55E"
COLOR_SUCCESS_HOVER = "#16A34A"
COLOR_WARNING = "#F59E0B"
COLOR_DANGER = "#EF4444"
COLOR_DANGER_HOVER = "#DC2626"
COLOR_ERROR_TEXT = "#F87171"

# Soft-pill pattern styles: (display_name, pill_bg, pill_text)
PATTERN_STYLE: dict[str, tuple[str, str, str]] = {
    "DJ": ("Dense Jack", "#16293D", "#5CB2F5"),
    "CJ": ("Chordjack", "#2A1B38", "#C084FC"),
    "SJ": ("Speedjack", "#382214", "#FB923C"),
    "ANCHOR": ("Anchor", "#143125", "#4ADE80"),
}

# Backwards-compatible map: (display_name, accent_color)
PATTERN_META: dict[str, tuple[str, str]] = {
    k: (desc, text_c) for k, (desc, _bg, text_c) in PATTERN_STYLE.items()
}

APP_QSS = """
QMainWindow, QDialog {
    background-color: #0B0D11;
    color: #F1F3F7;
    font-family: "Inter", "Segoe UI", sans-serif;
    font-size: 13px;
}

QLabel {
    color: #F1F3F7;
    background: transparent;
}

QFrame#Sidebar {
    background-color: #0E1015;
    border-right: 1px solid #1C2029;
}

QFrame#StatusBar {
    background-color: #0E1015;
    border-top: 1px solid #1C2029;
}

QFrame#PanelCard, QFrame#KpiStrip {
    background-color: #13161C;
    border: 1px solid #1F242E;
    border-radius: 10px;
}

QFrame#MapCard {
    background-color: #161A22;
    border: 1px solid #222733;
    border-radius: 8px;
}

QFrame#MapCard:hover {
    border: 1px solid #353D4F;
    background-color: #1A1F29;
}

QFrame#PreviewPill {
    background-color: #0E1015;
    border: 1px solid #1F242E;
    border-radius: 8px;
}

QLineEdit, QComboBox {
    background-color: #0B0D11;
    color: #F1F3F7;
    border: 1px solid #262C38;
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 22px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #E65C9C;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #13161C;
    color: #F1F3F7;
    border: 1px solid #262C38;
    selection-background-color: #331626;
    selection-color: #F472B6;
}

QListWidget {
    background-color: #0E1015;
    color: #F1F3F7;
    border: 1px solid #262C38;
    border-radius: 6px;
    padding: 4px;
}

QListWidget::item {
    padding: 6px 8px;
    border-radius: 5px;
}

QListWidget::item:hover, QListWidget::item:selected {
    background-color: #331626;
    color: #FFFFFF;
}

QPushButton {
    background-color: #161922;
    color: #D1D5DB;
    border: 1px solid #262C38;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #1E222E;
    border: 1px solid #353D4F;
    color: #F1F3F7;
}

QPushButton:disabled {
    background-color: #12151B;
    color: #4B5563;
    border: 1px solid #1C2029;
}

QPushButton#PrimaryBtn {
    background-color: #E65C9C;
    color: #FFFFFF;
    border: none;
}

QPushButton#PrimaryBtn:hover {
    background-color: #F272AE;
}

QPushButton#PrimaryBtn:disabled {
    background-color: #3A2230;
    color: #7D5E70;
    border: none;
}

QPushButton#SuccessBtn {
    background-color: #16A34A;
    color: #FFFFFF;
    border: none;
}

QPushButton#SuccessBtn:hover {
    background-color: #22C55E;
}

QPushButton#DangerBtn {
    background-color: #1F1418;
    color: #F87171;
    border: 1px solid #4A2028;
}

QPushButton#DangerBtn:hover {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #EF4444;
}

QPushButton#SidebarNavBtn {
    background-color: transparent;
    color: #8B93A3;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 6px;
    padding: 8px 12px;
    text-align: left;
    font-weight: 500;
}

QPushButton#SidebarNavBtn:hover {
    background-color: #151821;
    color: #F1F3F7;
}

QPushButton#SidebarNavBtn:checked {
    background-color: #1A1E27;
    color: #F1F3F7;
    border-left: 3px solid #E65C9C;
    font-weight: 600;
}

QPushButton#SegmentedBtn {
    background-color: #161922;
    color: #8B93A3;
    border: 1px solid #262C38;
    padding: 6px 8px;
}

QPushButton#SegmentedBtn:hover {
    color: #F1F3F7;
    border: 1px solid #353D4F;
}

QPushButton#SegmentedBtn:checked {
    background-color: #331626;
    color: #F472B6;
    border: 1px solid #E65C9C;
}

QPushButton#IconBtn {
    background-color: transparent;
    color: #8B93A3;
    border: none;
    padding: 2px 5px;
    border-radius: 4px;
}

QPushButton#IconBtn:hover {
    background-color: #262C38;
    color: #F1F3F7;
}

QPushButton#IconDangerBtn {
    background-color: transparent;
    color: #8B93A3;
    border: none;
    padding: 2px 5px;
    border-radius: 4px;
}

QPushButton#IconDangerBtn:hover {
    background-color: #3B1820;
    color: #F87171;
}

QPushButton#LinkBtn {
    background-color: transparent;
    color: #F472B6;
    border: none;
    padding: 2px 4px;
    font-weight: 600;
}

QPushButton#LinkBtn:hover {
    color: #F9A8D4;
}

QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    background: #0B0D11;
    width: 7px;
    border-radius: 3px;
}

QScrollBar::handle:vertical {
    background: #2A303D;
    min-height: 28px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: #3C4456;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QProgressBar {
    background-color: #13161C;
    border: 1px solid #1F242E;
    border-radius: 5px;
    text-align: center;
    color: #F1F3F7;
    height: 16px;
    font-size: 11px;
}

QProgressBar::chunk {
    background-color: #E65C9C;
    border-radius: 4px;
}
"""
