"""Neon colors and the Qt style sheet, for dark and light mode."""
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont

DARK = dict(bg="#090a14", side="#0d0f20", panel="#11132a", field="#1a1d3a", line="#2e3366", text="#e8eaff",
            muted="#8a90c0", cyan="#00e5ff", pink="#ff2e97", green="#2bff88", red="#ff4d5e")
LIGHT = dict(bg="#e8eaf6", side="#f6f7fd", panel="#ffffff", field="#eff1fa", line="#b9bee0", text="#15172e",
             muted="#5d6288", cyan="#006a86", pink="#b3136b", green="#0b7a3b", red="#c01f35")
CHART = ["#00c8e0", "#ff2e97", "#8b5cff", "#1fd977", "#ffb020", "#3d8bff", "#ff6a3d", "#d14bff", "#b6d912", "#ff4d5e"]
FONT, MONO, ICONS = "Bahnschrift", "Consolas", "Segoe MDL2 Assets"

C = dict(DARK)  # colors of the current mode; painted widgets read it on every paint

BASE = Template("""
* { font-family: "$font"; font-size: 14px; color: $text; outline: none; }
QMainWindow, QDialog, #page, #scrolled { background: $bg; }
#timers { background: $panel; }
QLabel, QScrollArea { background: transparent; border: none; }
#sidebar { background: $side; border-right: 1px solid $line; }
QFrame[card="true"] { background: $panel; border: 1px solid $line; border-radius: 8px; }
QDialog { border: 2px solid $cyan; }
#dialogTitle { font-size: 20px; font-weight: 700; }
QLabel[role="title"] { font-size: 26px; font-weight: 700; }
QLabel[role="heading"] { font-size: 16px; font-weight: 700; }
QLabel[role="value"] { font-size: 24px; font-weight: 700; color: $cyan; }
QLabel[role="muted"] { color: $muted; }
QLabel[role="game"] { font-size: 22px; font-weight: 700; color: $cyan; }
QLabel[role="pink"] { color: $pink; }
QLabel[role="error"] { color: $red; }
QLabel[role="mono"] { font-family: "$mono"; color: $muted; }
QLineEdit, QComboBox, QPlainTextEdit, QListWidget {
    background: $field; border: 1px solid $line; border-radius: 5px; padding: 7px 9px;
    selection-background-color: $cyan_hover; selection-color: $text; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QListWidget:focus { border: 1px solid $cyan; }
QPlainTextEdit { font-family: "$mono"; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView { background: $panel; border: 1px solid $cyan; selection-background-color: $cyan_hover;
    selection-color: $text; padding: 4px; }
QListWidget { padding: 4px; }
QListWidget::item { padding: 7px; border-radius: 4px; }
QListWidget::item:hover { background: $cyan_fill; }
QListWidget::item:selected { background: $cyan_hover; color: $text; }
QTableWidget { background: $panel; alternate-background-color: $side; border: 1px solid $line; border-radius: 8px;
    selection-background-color: $cyan_hover; selection-color: $text; }
QTableWidget:focus { border: 1px solid $cyan; }
QTableWidget::item { padding: 0 10px; border: none; }
QHeaderView, QHeaderView::section { background: $field; border: none; }
QHeaderView::section { color: $cyan; font-weight: 700; padding: 9px 10px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $line; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $cyan; }
QScrollBar:horizontal { height: 0; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; }
QPushButton { border-radius: 5px; padding: 9px 18px; font-weight: 600; }
QPushButton[big="true"] { font-size: 17px; font-weight: 700; padding: 13px 18px; }
QPushButton[nav="true"] { background: transparent; border: none; border-left: 3px solid transparent; border-radius: 0;
    color: $muted; font-size: 15px; text-align: left; padding: 13px 18px; }
QPushButton[nav="true"]:hover, QPushButton[nav="true"]:focus { color: $text; background: $panel; }
QPushButton[nav="true"]:checked { color: $cyan; background: $cyan_fill; border-left: 3px solid $cyan; }
QPushButton[timer="true"] { background: $field; border: 1px solid $line; color: $muted; text-align: left;
    padding: 7px 12px; }
QPushButton[timer="true"]:hover, QPushButton[timer="true"]:focus { border-color: $cyan; }
QPushButton[timer="true"]:checked { background: $cyan_fill; border-color: $cyan; color: $text; }
QPushButton[chip="true"] { background: $field; border: 1px solid $line; color: $muted; padding: 7px 12px; }
QPushButton[chip="true"]:hover, QPushButton[chip="true"]:focus { border-color: $pink; }
QPushButton[chip="true"]:checked { background: $pink_hover; border-color: $pink; color: $text; }
QMenu { background: $panel; border: 1px solid $cyan; padding: 6px; }
QMenu::item { padding: 8px 26px; border-radius: 4px; }
QMenu::item:selected { background: $cyan_hover; }
QMenu::item:checked { color: $green; }
QMenu::separator { height: 1px; background: $line; margin: 5px 8px; }
#toast { background: $panel; border: 2px solid $green; border-radius: 6px; padding: 12px 18px; font-size: 16px;
    font-weight: 700; }
QProgressBar { background: $field; border: 1px solid $line; border-radius: 4px; }
QProgressBar::chunk { background: $cyan; border-radius: 3px; }
QProgressBar[over="true"]::chunk { background: $red; }
QToolTip { background: $panel; color: $text; border: 1px solid $cyan; }
""")
BUTTON = Template("""
QPushButton[kind="$kind"] { background: $fill; border: 2px solid $color; color: $color; }
QPushButton[kind="$kind"]:hover, QPushButton[kind="$kind"]:focus { background: $hover; }
QPushButton[kind="$kind"]:pressed { background: $color; color: $bg; }
QPushButton[kind="$kind"]:disabled { background: transparent; border-color: $line; color: $line; }
""")


def mix(color, base, amount):
    a, b = QColor(color), QColor(base)
    return QColor(*(round(x * amount + y * (1 - amount)) for x, y in
                    zip((a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue())))).name()


def apply(app, mode):
    """mode is Dark, Light or System."""
    hints = app.styleHints()
    hints.setColorScheme({"Dark": Qt.ColorScheme.Dark, "Light": Qt.ColorScheme.Light}.get(mode,
                                                                                          Qt.ColorScheme.Unknown))
    dark = mode == "Dark" or (mode != "Light" and hints.colorScheme() != Qt.ColorScheme.Light)
    C.update(DARK if dark else LIGHT)
    tints = {}
    for kind in ("cyan", "pink", "green", "red", "muted"):
        tints[f"{kind}_fill"] = mix(C[kind], C["panel"], 0.12)
        tints[f"{kind}_hover"] = mix(C[kind], C["panel"], 0.30)
    sheet = BASE.substitute(C, **tints, font=FONT, mono=MONO)
    for kind in ("cyan", "pink", "green", "red", "muted"):
        sheet += BUTTON.substitute(kind=kind, color=C[kind], fill=tints[f"{kind}_fill"], hover=tints[f"{kind}_hover"],
                                   bg=C["bg"], line=C["line"])
    app.setFont(QFont(FONT, 10))
    app.setStyleSheet(sheet)
