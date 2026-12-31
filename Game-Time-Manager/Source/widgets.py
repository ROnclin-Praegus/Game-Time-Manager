"""Painted and animated widgets, and the dialogs that every page uses."""
import math
import time

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QGraphicsDropShadowEffect, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QPushButton, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from stats import dlc_tags, format_clock, format_short
from theme import C, CHART, FONT, ICONS, MONO


def glyph_icon(glyph, color, size=20):
    pixmap = QPixmap(size * 3, size * 3)
    pixmap.setDevicePixelRatio(3)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    font = QFont(ICONS)
    font.setPixelSize(size)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    return QIcon(pixmap)


def label(text="", role=None, wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)  # game names are shown as typed, never read as HTML
    widget.setWordWrap(wrap)
    if role:
        widget.setProperty("role", role)
    return widget


def card(layout_class=QVBoxLayout):
    frame = QFrame()
    frame.setProperty("card", True)
    layout = layout_class(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    return frame, layout


class GlowButton(QPushButton):
    """Neon button; the glow grows on hover and keyboard focus."""

    def __init__(self, text, on_click=None, kind="cyan", big=False):
        super().__init__(text.replace("&", "&&"))
        self.kind = kind
        self.setProperty("kind", kind)
        self.setProperty("big", big)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoDefault(False)
        self.glow = QGraphicsDropShadowEffect(self, blurRadius=0, offset=QPointF(0, 0))
        self.glow.setEnabled(False)
        self.setGraphicsEffect(self.glow)
        self.animation = QPropertyAnimation(self.glow, b"blurRadius", self, duration=180)
        self.animation.finished.connect(lambda: self.glow.setEnabled(self.glow.blurRadius() > 0))
        if on_click:
            self.clicked.connect(lambda: on_click())

    def _glow_to(self, radius):
        self.glow.setColor(QColor(C[self.kind]))
        self.glow.setEnabled(True)
        self.animation.stop()
        self.animation.setEndValue(radius)
        self.animation.start()

    def enterEvent(self, event):
        super().enterEvent(event)
        if self.isEnabled():
            self._glow_to(28)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._glow_to(0)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._glow_to(28)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._glow_to(0)


class Switch(QCheckBox):
    """Check box drawn as a sliding switch."""

    def __init__(self, text, checked, on_change):
        super().__init__(text)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.knob = QVariantAnimation(self, duration=160, startValue=0.0, endValue=1.0)
        self.knob.valueChanged.connect(lambda _: self.update())
        self.toggled.connect(self._slide)
        self.toggled.connect(on_change)

    def _slide(self, checked):
        self.knob.stop()
        self.knob.setDirection(self.knob.Direction.Forward if checked else self.knob.Direction.Backward)
        self.knob.start()

    def sizeHint(self):
        return QSize(60 + self.fontMetrics().horizontalAdvance(self.text()), 30)

    minimumSizeHint = sizeHint

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        running = self.knob.state() == self.knob.State.Running
        position = self.knob.currentValue() if running else float(self.isChecked())
        color = QColor(C["cyan"] if self.isChecked() else C["muted"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(2, self.height() / 2 - 10, 40, 20)
        painter.setPen(QPen(QColor(C["text"]) if self.hasFocus() else color, 2))
        painter.setBrush(QColor(C["field"]))
        painter.drawRoundedRect(track, 10, 10)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(track.left() + 10 + 20 * position, track.center().y()), 6, 6)
        painter.setPen(QColor(C["text"]))
        painter.drawText(self.rect().adjusted(54, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text())


class ComboBox(QComboBox):
    """The style sheet hides the native arrow, so this draws one."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(C["cyan"]), 2))
        x, y = self.width() - 18, self.height() / 2
        painter.drawPolyline([QPointF(x - 5, y - 2), QPointF(x, y + 3), QPointF(x + 5, y - 2)])


class TimerPanel(QWidget):
    """Big clock with a border that glows and pulses while a session runs."""

    def __init__(self, timers):
        super().__init__()
        self.timers = timers
        self.setMinimumSize(360, 150)
        self.ticker = QTimer(self, interval=33, timeout=self.update)
        timers.changed.connect(self._on_change)

    def _on_change(self):
        timer = self.timers.current
        self.ticker.start() if timer and timer.running else self.ticker.stop()
        self.update()

    def paintEvent(self, event):
        timer = self.timers.current
        running, active = bool(timer and timer.running), timer is not None
        color = QColor(C["green"] if running else C["cyan"] if active else C["muted"])
        glow = 0.7 + 0.3 * math.sin(time.time() * 3) if running else 0.35 if active else 0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(16, 16, -16, -16)

        def halo(draw, widths, alpha):
            for width in widths:
                shade = QColor(color)
                shade.setAlphaF(alpha * glow)
                painter.setPen(QPen(shade, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                    Qt.PenJoinStyle.RoundJoin))
                draw()

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(C["bg"]))
        painter.drawRoundedRect(box, 10, 10)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        halo(lambda: painter.drawRoundedRect(box, 10, 10), range(4, 30, 4), 0.09)
        painter.setPen(QPen(color if active else QColor(C["line"]), 2))
        painter.drawRoundedRect(box, 10, 10)

        font = QFont(FONT)
        font.setPixelSize(15)
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(box.adjusted(0, 18, 0, 0), Qt.AlignmentFlag.AlignHCenter,
                         "● TRACKING" if running else "● PAUSED" if active else "● STANDBY")

        font = QFont(MONO)
        font.setBold(True)
        font.setPixelSize(int(min(box.width() / 7.2, box.height() * 0.5)))
        path = QPainterPath()
        path.addText(0, 0, font, format_clock(timer.elapsed if timer else 0))
        bounds = path.boundingRect()
        path.translate(box.center() - bounds.center() + QPointF(0, 14))
        halo(lambda: painter.drawPath(path), (4, 8, 13), 0.10)
        painter.fillPath(path, color)


class TimerRow(QWidget):
    """A timer in the list: click it to show it on the big clock, or pause and resume it directly."""

    def __init__(self, timers, timer):
        super().__init__()
        self.timers, self.timer = timers, timer
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.pick = QPushButton(checkable=True)
        self.pick.setProperty("timer", True)
        self.pick.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pick.setMinimumWidth(120)
        self.pick.setToolTip(f"{timer.game or 'Unnamed session'}\n{timer.tags or 'No tags'}")
        self.pick.clicked.connect(lambda: timers.select(timer))
        self.toggle = GlowButton("", lambda: timers.stop(timer) if timer.running else timers.resume(timer), "green")
        self.toggle.setFixedWidth(92)
        row.addWidget(self.pick, 1)
        row.addWidget(self.toggle)

    def refresh(self):
        timer = self.timer
        self.pick.setChecked(timer is self.timers.current)
        self.toggle.setText("Pause" if timer.running else "Resume")
        room = self.pick.width() - 26
        metrics = self.pick.fontMetrics()
        clock = format_clock(timer.elapsed)[:-3]
        name = metrics.elidedText(timer.name, Qt.TextElideMode.ElideRight, room).replace("&", "&&")
        self.pick.setText(f"{name}\n{'●' if timer.running else 'II'} {clock}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.refresh()


class DonutChart(QWidget):
    """Ring chart with a legend; the ring sweeps in when the data changes."""
    LEGEND_ROWS = 7

    def __init__(self):
        super().__init__()
        self.items = []
        self.setMinimumSize(300, 190)
        self.sweep = QVariantAnimation(self, duration=700, startValue=0.0, endValue=1.0)
        self.sweep.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.sweep.valueChanged.connect(lambda _: self.update())

    def set_data(self, totals):
        self.items = sorted(totals.items(), key=lambda item: item[1], reverse=True)
        self.setAccessibleDescription(", ".join(f"{name}: {format_short(sec)}" for name, sec in self.items))
        self.sweep.stop()
        self.sweep.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(FONT)
        font.setPixelSize(13)
        painter.setFont(font)
        total = sum(seconds for _, seconds in self.items)
        if not total:
            painter.setPen(QColor(C["muted"]))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No data available")
            return

        size = min(self.height() - 20, self.width() * 0.45)
        ring = QRectF(10, (self.height() - size) / 2, size, size)
        thick = size * 0.17
        arc = ring.adjusted(thick / 2, thick / 2, -thick / 2, -thick / 2)
        angle, progress = 90.0, self.sweep.currentValue()
        for i, (_, seconds) in enumerate(self.items):
            span = 360 * seconds / total * progress
            gap = 1.5 if span > 4 else 0
            painter.setPen(QPen(QColor(CHART[i % len(CHART)]), thick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            painter.drawArc(arc, round(angle * 16), -max(1, round((span - gap) * 16)))
            angle -= span
        painter.setPen(QColor(C["text"]))
        painter.drawText(ring, Qt.AlignmentFlag.AlignCenter, f"{int(total) // 3600}h {int(total) // 60 % 60}m")

        shown = self.items[:self.LEGEND_ROWS]
        extra = len(self.items) - len(shown)
        left, row = ring.right() + 20, 23
        top = (self.height() - row * (len(shown) + bool(extra))) / 2
        width = self.width() - left - 22
        for i, (name, seconds) in enumerate(shown):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(CHART[i]))
            painter.drawRoundedRect(QRectF(left, top + 5, 12, 12), 3, 3)
            painter.setPen(QColor(C["text"]))
            spent = format_short(seconds)
            room = width - painter.fontMetrics().horizontalAdvance(spent) - 10
            line = QRectF(left + 20, top, width, row)
            painter.drawText(line, Qt.AlignmentFlag.AlignVCenter,
                             painter.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, int(room)))
            painter.setPen(QColor(C["muted"]))
            painter.drawText(line, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, spent)
            top += row
        if extra:
            painter.drawText(QRectF(left + 20, top, width, row), Qt.AlignmentFlag.AlignVCenter, f"...and {extra} more")


class Table(QTableWidget):
    """Read-only table; each row keeps its database id."""

    def __init__(self, headers, widths):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.horizontalHeader().setHighlightSections(False)
        for column, width in enumerate(widths):
            if width:
                self.setColumnWidth(column, width)
            else:
                self.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(36)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setTabKeyNavigation(False)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

    def fill(self, rows):
        """rows: (id, cell, cell, ...)"""
        self.clearSelection()
        self.setRowCount(len(rows))
        for y, (row_id, *cells) in enumerate(rows):
            for x, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                item.setData(Qt.ItemDataRole.UserRole, row_id)
                self.setItem(y, x, item)

    def selected_id(self):
        items = self.selectedItems()
        return items[0].data(Qt.ItemDataRole.UserRole) if items else None


class GamePicker(QFrame):
    """Searchable list of games."""
    picked = Signal(str)

    def __init__(self):
        super().__init__()
        self.setProperty("card", True)
        self.setFixedWidth(270)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        self.search = QLineEdit(placeholderText="Search games...")
        self.list = QListWidget()
        layout.addWidget(self.search)
        layout.addWidget(self.list)
        self.search.textChanged.connect(self._filter)
        self.list.currentTextChanged.connect(self.picked)

    def _filter(self, text):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def current(self):
        item = self.list.currentItem()
        return item.text() if item else ""

    def select(self, game):
        for item in self.list.findItems(game, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchCaseSensitive):
            self.list.setCurrentItem(item)

    def set_games(self, games):
        keep = self.current()
        self.list.blockSignals(True)
        self.list.clear()
        self.list.addItems(games)
        if games:
            self.list.setCurrentRow(games.index(keep) if keep in games else 0)
        self.list.blockSignals(False)
        self._filter(self.search.text())
        self.picked.emit(self.current())


class TagPicker(QScrollArea):
    """Tags as buttons that switch on and off, and a row with any% and 100% for each DLC."""

    def __init__(self, tags, selected=(), dlcs=(), max_rows=4):
        super().__init__()
        self.setWidgetResizable(True)
        self.max_rows = max_rows
        self.fill(tags, selected, dlcs)

    def fill(self, tags, selected=(), dlcs=()):
        self.dlcs, self.buttons = list(dlcs), []
        of_dlcs = {tag for name in dlcs for tag in dlc_tags(name)}
        tags = [tag for tag in tags if tag not in of_dlcs]
        longest = max(map(len, tags), default=0)
        columns = 3 if longest < 18 else 2 if longest < 30 else 1
        inner = QWidget(objectName="scrolled")
        box = QVBoxLayout(inner)
        box.setContentsMargins(0, 0, 8, 0)
        grid = QGridLayout()
        for i, tag in enumerate(tags):
            grid.addWidget(self._button(tag, tag, selected), i // columns, i % columns)
        if not tags and not dlcs:
            grid.addWidget(label("No tags yet. Add them in Settings.", "muted"), 0, 0)
        box.addLayout(grid)
        for name in dlcs:
            row = QHBoxLayout()
            row.addWidget(label(name, wrap=True), 1)
            for tag, text in zip(dlc_tags(name), ("any%", "100%")):
                row.addWidget(self._button(tag, text, selected))
            box.addLayout(row)
        box.addStretch()
        self.setWidget(inner)
        rows = max(1, math.ceil(len(tags) / columns) + len(dlcs))
        self.setFixedHeight(min(rows, self.max_rows) * 42)

    def _button(self, tag, text, selected):
        button = QPushButton(text.replace("&", "&&"), checkable=True, checked=tag in selected)
        button.setProperty("chip", True)
        button.setAutoDefault(False)
        button.setAccessibleName(tag)
        button.tag = tag
        self.buttons.append(button)
        return button

    def selected(self):
        return [b.tag for b in self.buttons if b.isChecked()]

    def text(self):
        return ", ".join(self.selected())


class GamerDialog(QDialog):
    """Frameless neon dialog. Add content to .body; it can be dragged anywhere outside its controls."""

    def __init__(self, parent, title, width=480):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowTitle(title)
        self.setFixedWidth(width)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 24)
        outer.setSpacing(16)
        heading = label(title.upper())
        heading.setObjectName("dialogTitle")
        outer.addWidget(heading)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        outer.addLayout(self.body)
        self.error = label("", "error", wrap=True)
        self.error.hide()
        outer.addWidget(self.error)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(12)
        self.buttons.addStretch()
        outer.addLayout(self.buttons)

    def add_button(self, text, on_click, kind="cyan", default=False):
        button = GlowButton(text, on_click, kind)
        button.setDefault(default)
        self.buttons.addWidget(button)
        return button

    def add_field(self, title, value="", placeholder=""):
        self.body.addWidget(label(title, "muted"))
        field = QLineEdit(value, placeholderText=placeholder)
        self.body.addWidget(field)
        return field

    def show_error(self, text):
        self.error.setText(text)
        self.error.show()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.windowHandle().startSystemMove()


def choose(parent, title, text, options):
    """Ask with one button per (key, text, kind); returns the key, or None when dismissed."""
    dialog = GamerDialog(parent, title)
    dialog.body.addWidget(label(text, wrap=True))
    answer = []
    for key, caption, kind in options:
        dialog.add_button(caption, lambda key=key: (answer.append(key), dialog.accept()), kind)
    dialog.exec()
    return answer[0] if answer else None


def confirm(parent, title, text, action="Delete"):
    return choose(parent, title, text, [("no", "Cancel", "muted"), ("yes", action, "red")]) == "yes"


def inform(parent, title, text):
    choose(parent, title, text, [("ok", "OK", "cyan")])


def ask_name(parent, title, prompt, save, value=""):
    """Ask for a name and pass it to save(name), which returns an error text or None."""
    dialog = GamerDialog(parent, title)
    field = dialog.add_field(prompt, value)

    def submit():
        name = field.text().strip()
        error = save(name) if name else "The name cannot be empty."
        dialog.show_error(error) if error else dialog.accept()

    dialog.add_button("Cancel", dialog.reject, "muted")
    dialog.add_button("Save", submit, "green", default=True)
    field.setFocus()
    return dialog.exec() == QDialog.DialogCode.Accepted
