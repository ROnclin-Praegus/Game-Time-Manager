"""The pages behind the side menu. Each page has refresh(), called whenever it is shown or data changes."""
import os
import sqlite3
import time
import webbrowser
from datetime import datetime, timedelta
from urllib.parse import quote_plus

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QApplication, QCompleter, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QKeySequenceEdit,
                               QLineEdit, QListWidget, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget)

import api
import hltb
import stats
from database import BASE_DIR
from widgets import (ComboBox, DonutChart, GamePicker, GamerDialog, GlowButton, Switch, Table, TagPicker,
                     TimerPanel, TimerRow, ask_name, card, confirm, inform, label)

ENTRY_HEADERS = ["Game", "Tags", "Start", "End", "Total"]
ENTRY_WIDTHS = [0, 0, 170, 170, 120]
STATUSES = ["Backlog", "Playing", "Finished", "Dropped"]
HLTB = (("Main", "main story"), ("Extras", "main story and extras"), ("100%", "100%"))


def game_field(dialog, db, title, value=""):
    field = dialog.add_field(title, value)
    completer = QCompleter(db.all_games(), field)
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    completer.setFilterMode(Qt.MatchFlag.MatchContains)
    field.setCompleter(completer)
    return field


def tag_field(dialog, db, game, current=()):
    """Tag picker that shows the DLCs of the game in the given field."""
    dialog.body.addWidget(label("Tags", "muted"))
    known = db.tags()
    # Tags that were renamed or deleted in Settings stay on the entry until they are switched off here
    tags = known + [t for t in current if t not in known]
    picker = TagPicker(tags, current, db.dlcs(game.text().strip()), max_rows=6)

    def show_dlcs(name):
        dlcs = db.dlcs(name.strip())
        if dlcs != picker.dlcs:
            picker.fill(tags, picker.selected(), dlcs)
            dialog.adjustSize()

    game.textChanged.connect(show_dlcs)
    dialog.body.addWidget(picker)
    return picker


class Page(QWidget):
    def __init__(self, window, title):
        super().__init__(objectName="page")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.window_, self.db, self.timers = window, window.db, window.timers
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(28, 22, 28, 12)
        self.layout_.setSpacing(16)
        self.layout_.addWidget(label(title, "title"))

    def refresh(self):
        pass


class DashboardPage(Page):
    def __init__(self, window):
        super().__init__(window, "Dashboard")
        top = QHBoxLayout()
        top.setSpacing(16)
        frame, box = card()
        box.addWidget(TimerPanel(self.timers), 1)
        self.game = label("", "game", wrap=True)
        self.tags = label("", "pink", wrap=True)
        self.times = label("", "mono")
        for widget in (self.game, self.tags, self.times):
            widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(widget)
        controls = QHBoxLayout()
        self.start = GlowButton("START", self.on_start, "green", big=True)
        self.stop = GlowButton("PAUSE", lambda: self.timers.stop(self.timers.current), "red", big=True)
        self.save = GlowButton("SAVE", lambda: self.timers.save([self.timers.current]), "cyan", big=True)
        self.reset = GlowButton("RESET", self.on_reset, "muted", big=True)
        for button in (self.start, self.stop, self.save, self.reset):
            controls.addWidget(button)
        box.addLayout(controls)
        top.addWidget(frame, 3)

        frame, box = card()
        box.addWidget(label("Timers", "heading"))
        area = QScrollArea(widgetResizable=True)
        inner = QWidget(objectName="timers")
        self.row_box = QVBoxLayout(inner)
        self.row_box.setContentsMargins(0, 0, 4, 0)
        self.rows = []
        self.no_timers = label("No open timers. Start one for the story and another for a DLC, each with its own tags.",
                               "muted", wrap=True)
        self.row_box.addWidget(self.no_timers)
        self.row_box.addStretch()
        area.setWidget(inner)
        box.addWidget(area, 1)
        self.single = Switch("One at a time", self.timers.one_at_a_time, self.timers.set_one_at_a_time)
        self.single.setToolTip("Starting or resuming a timer pauses the others")
        box.addWidget(self.single)
        self.save_all = GlowButton("Save all", lambda: self.timers.save(self.timers.items))
        row = QHBoxLayout()
        row.addWidget(GlowButton("+ New timer", self.new_timer, "green"), 1)
        row.addWidget(self.save_all)
        box.addLayout(row)
        top.addWidget(frame, 2)
        self.layout_.addLayout(top)

        tiles = QHBoxLayout()
        tiles.setSpacing(16)
        self.tiles = []
        for title in ("Today", "Last 7 days", "All time"):
            frame, box = card()
            box.addWidget(label(title, "muted"))
            value = label("", "value")
            box.addWidget(value)
            self.tiles.append(value)
            tiles.addWidget(frame)
        self.layout_.addLayout(tiles)

        self.layout_.addWidget(label("Recent sessions", "heading"))
        self.recent = Table(ENTRY_HEADERS, ENTRY_WIDTHS)
        self.recent.setMinimumHeight(80)
        self.layout_.addWidget(self.recent, 1)
        self.ticker = QTimer(self, interval=250, timeout=self.show_rows)
        self.timers.changed.connect(self.show_session)
        self.show_session()

    def show_session(self):
        t = self.timers.current
        self.game.setText((t.game or "Unnamed session") if t else "Ready to play")
        self.tags.setText(t.tags if t else "")
        self.tags.setVisible(bool(t and t.tags))
        self.times.setText(f"Started: {t.started if t else '--/--/---- --:--:--'}")
        self.start.setText("RESUME" if t and not t.running else "START")
        self.start.setEnabled(not (t and t.running))
        self.stop.setEnabled(bool(t and t.running))
        self.save.setEnabled(bool(t))
        self.reset.setEnabled(bool(t))
        self.save_all.setEnabled(len(self.timers.items) > 1)

        if [row.timer for row in self.rows] != self.timers.items:
            for row in self.rows:
                row.hide()
                row.deleteLater()
            self.rows = [TimerRow(self.timers, timer) for timer in self.timers.items]
            for i, row in enumerate(self.rows):
                self.row_box.insertWidget(i, row)
            self.no_timers.setVisible(not self.rows)
        self.show_rows()
        self.ticker.start() if self.timers.running else self.ticker.stop()

    def show_rows(self):
        for row in self.rows:
            row.refresh()

    def on_start(self):
        if self.timers.current:
            self.timers.resume(self.timers.current)
        else:
            self.new_timer()

    def new_timer(self):
        dialog = GamerDialog(self.window_, "New timer")
        current = self.timers.current
        game = game_field(dialog, self.db, "Game name (optional)", current.game if current else "")
        tags = tag_field(dialog, self.db, game)
        dialog.add_button("Cancel", dialog.reject, "muted")
        dialog.add_button("Start", dialog.accept, "green", default=True)
        game.setFocus()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.timers.start(game.text().strip(), tags.text())

    def on_reset(self):
        self.timers.discard(self.timers.current)
        self.window_.notify("Timer discarded.")

    def refresh(self):
        rows = self.db.history()
        midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        periods = (stats.filter_history(rows, midnight), stats.filter_history(rows, midnight - timedelta(days=6)), rows)
        for tile, period in zip(self.tiles, periods):
            tile.setText(stats.format_short(stats.total_seconds(period)))
        self.recent.fill(rows[:10])


class HistoryPage(Page):
    def __init__(self, window):
        super().__init__(window, "History")
        self.table = Table(ENTRY_HEADERS, ENTRY_WIDTHS)
        self.table.doubleClicked.connect(lambda _: self.edit())
        self.layout_.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(GlowButton("Export", self.export))
        row.addStretch()
        row.addWidget(GlowButton("Add", self.entry_dialog, "green"))
        row.addWidget(GlowButton("Edit", self.edit))
        row.addWidget(GlowButton("Delete", self.delete, "red"))
        self.layout_.addLayout(row)

    def refresh(self):
        self.table.fill(self.db.history())

    def export(self):
        path = os.path.join(BASE_DIR, "Game_Time_Export.txt")
        try:
            exported = self.db.export(path)
        except OSError as error:
            self.window_.notify(f"Export failed: {error}", "red")
            return
        self.window_.notify(*((f"Exported to {path}", "green") if exported else ("Nothing to export.", "red")))

    def edit(self):
        entry_id = self.table.selected_id()
        if entry_id is None:
            self.window_.notify("Select an entry to edit first.", "red")
            return
        self.entry_dialog(next(row for row in self.db.history() if row[0] == entry_id))

    def entry_dialog(self, entry=None):
        entry_id, game, tags, start, end, total = entry or (None, "", "", time.strftime(stats.STAMP), "", "")
        dialog = GamerDialog(self.window_, "Edit entry" if entry else "Add entry", 520)
        game_input = game_field(dialog, self.db, "Game name (optional)", game)
        picker = tag_field(dialog, self.db, game_input, stats.split_tags(tags))
        start_input = dialog.add_field("Start time", start, "DD/MM/YYYY HH:MM:SS")
        end_input = dialog.add_field("End time", end, "DD/MM/YYYY HH:MM:SS")
        total_input = dialog.add_field("Total time (calculated, you can change it)", total, "HH:MM:SS")

        def calculate():
            first, last = stats.parse_stamp(start_input.text()), stats.parse_stamp(end_input.text())
            if first and last and last >= first:
                total_input.setText(stats.format_clock((last - first).total_seconds()))

        def submit():
            if not stats.parse_stamp(start_input.text().strip()):
                dialog.show_error("Start time must look like 31/12/2026 20:15:00.")
                return
            if stats.parse_seconds(total_input.text()) is None:
                dialog.show_error("Total time must look like 01:30:00.")
                return
            values = (game_input.text().strip(), picker.text(), start_input.text().strip(), end_input.text().strip(),
                      total_input.text().strip())
            self.db.update_entry(entry_id, *values) if entry else self.db.add_entry(*values)
            dialog.accept()

        start_input.textEdited.connect(calculate)
        end_input.textEdited.connect(calculate)
        dialog.add_button("Cancel", dialog.reject, "muted")
        dialog.add_button("Save", submit, "green", default=True)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.window_.refresh()
            self.window_.notify("Entry updated!" if entry else "Entry added!", "green")

    def delete(self):
        entry_id = self.table.selected_id()
        if entry_id is None:
            self.window_.notify("Select an entry to delete first.", "red")
        elif confirm(self.window_, "Delete entry", "Are you sure you want to delete this entry?"):
            self.db.delete_entry(entry_id)
            self.window_.refresh()
            self.window_.notify("Entry deleted.", "green")


class StatsPage(Page):
    def __init__(self, window):
        super().__init__(window, "Statistics")
        frame, row = card(QHBoxLayout)
        self.start = QLineEdit(placeholderText="DD/MM/YYYY")
        self.end = QLineEdit(placeholderText="DD/MM/YYYY")
        self.game, self.tag = ComboBox(), ComboBox()
        for title, field in (("From", self.start), ("To", self.end), ("Game", self.game), ("Tag", self.tag)):
            row.addWidget(label(title, "muted"))
            row.addWidget(field, 1)
        self.game.activated.connect(self.show_tags)
        for field in (self.start, self.end):
            field.returnPressed.connect(self.show_stats)
        row.addWidget(GlowButton("Apply", self.show_stats, "green"))
        self.layout_.addWidget(frame)

        self.total = label("", "value")
        self.layout_.addWidget(self.total)
        charts = QHBoxLayout()
        charts.setSpacing(16)
        self.by_game, self.by_tag = DonutChart(), DonutChart()
        for title, chart in (("Time per game", self.by_game), ("Time per tag", self.by_tag)):
            frame, box = card()
            box.addWidget(label(title, "heading"))
            box.addWidget(chart, 1)
            charts.addWidget(frame)
        self.layout_.addLayout(charts, 3)
        self.layout_.addWidget(label("Matching sessions (latest 20)", "heading"))
        self.table = Table(ENTRY_HEADERS, ENTRY_WIDTHS)
        self.table.setMinimumHeight(80)
        self.layout_.addWidget(self.table, 2)

    def refresh(self):
        self._fill(self.game, self.db.games())
        self.show_tags()
        self.show_stats()

    def show_tags(self):
        dlcs = self.db.dlcs(self.game.currentText()) if self.game.currentIndex() > 0 else []
        of_dlcs = [tag for name in dlcs for tag in stats.dlc_tags(name)]
        self._fill(self.tag, dict.fromkeys(self.db.tags() + of_dlcs))

    @staticmethod
    def _fill(box, values):
        keep = box.currentText()
        box.clear()
        box.addItems(["All", *values])
        box.setCurrentIndex(max(0, box.findText(keep)))

    def show_stats(self):
        try:
            start, end = (datetime.strptime(field.text().strip(), "%d/%m/%Y") if field.text().strip() else None
                          for field in (self.start, self.end))
        except ValueError:
            self.window_.notify("Invalid date. Use DD/MM/YYYY.", "red")
            return
        if end:
            end = end.replace(hour=23, minute=59, second=59)
        # Index 0 is "All", so a game or tag that is really called All still works
        game = self.game.currentText() if self.game.currentIndex() > 0 else None
        tag = self.tag.currentText() if self.tag.currentIndex() > 0 else None
        rows = stats.filter_history(self.db.history(), start, end, game, tag)
        by_game, by_tag = stats.totals_by_game_and_tag(rows, tag)
        self.total.setText(f"Total time: {stats.format_clock(stats.total_seconds(rows))}")
        self.by_game.set_data(by_game)
        self.by_tag.set_data(by_tag)
        self.table.fill(rows[:20])


class GamesPage(Page):
    times_found = Signal(str, object)  # game, what hltb.fetch returned

    def __init__(self, window):
        super().__init__(window, "Games & DLC")
        row = QHBoxLayout()
        row.setSpacing(16)
        self.picker = GamePicker()
        self.picker.picked.connect(self.show_game)
        self.filter = ComboBox()
        self.filter.addItems(["All games", *STATUSES])
        self.filter.activated.connect(self.refresh)
        side = QVBoxLayout()
        side.addWidget(self.filter)
        side.addWidget(self.picker, 1)
        side.addWidget(GlowButton("+ Add to backlog", self.add_game, "green"))
        row.addLayout(side)
        frame, box = card()
        self.status = ComboBox()
        self.status.addItems(["No status", *STATUSES])
        self.status.setMinimumWidth(130)
        self.status.activated.connect(self.set_status)
        self.hours = [QLineEdit(placeholderText="-") for _ in HLTB]
        hours = QHBoxLayout()
        hours.addWidget(label("Hours", "muted"))
        for (title, _), field in zip(HLTB, self.hours):
            field.setFixedWidth(62)
            field.setAccessibleName(f"Hours to beat: {title}")
            field.editingFinished.connect(self.save_hours)
            hours.addWidget(label(title, "muted"))
            hours.addWidget(field)
        hours.addStretch()
        self.progress = label("", "pink", wrap=True)
        self.title = label("", "heading", wrap=True)
        self.list = QListWidget()
        self.find = GlowButton("Get from Steam", self.find_dlcs)
        self.window_.steam.dlcs_found.connect(self.pick_dlcs)
        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.status)
        box.addLayout(top)
        box.addLayout(hours)
        look_up = QHBoxLayout()
        look_up.addWidget(self.progress, 1)
        self.look_up = GlowButton("HowLongToBeat", self.ask_hltb, "pink")
        self.times_found.connect(self.fill_hours)
        look_up.addWidget(self.look_up)
        box.addLayout(look_up)
        dlc_row = QHBoxLayout()
        dlc_row.addWidget(label("DLCs", "heading"), 1)
        dlc_row.addWidget(self.find)
        box.addLayout(dlc_row)
        box.addWidget(self.list, 1)
        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        for text, name, step in (("▲", "Move up", -1), ("▼", "Move down", 1)):
            button = GlowButton(text, lambda step=step: self.move(step), "muted")
            button.setToolTip(name)
            button.setAccessibleName(name)
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(GlowButton("Add", self.add, "green"))
        buttons.addWidget(GlowButton("Edit", self.edit))
        buttons.addWidget(GlowButton("Delete", self.delete, "red"))
        box.addLayout(buttons)
        row.addWidget(frame, 1)
        self.layout_.addLayout(row, 1)

    def refresh(self):
        statuses, wanted = self.db.game_statuses(), self.filter.currentText()
        self.picker.set_games([game for game in self.db.all_games()
                               if self.filter.currentIndex() == 0 or statuses.get(game) == wanted])

    def show_game(self, game):
        self.title.setText(game or "No games here yet")
        status, *hours = self.db.game_info(game)
        self.status.setCurrentText(status or "No status")
        for field, value in zip(self.hours, hours):
            field.setText("" if value is None else f"{value:g}")
        for widget in (self.status, *self.hours):
            widget.setEnabled(bool(game))
        self.show_progress(game, hours)
        self.show_dlcs(game)

    def show_progress(self, game, hours):
        played = stats.total_seconds(row for row in self.db.history() if row[1] == game) / 3600
        parts = [f"{100 * played / value:.0f}% of {title}" for (_, title), value in zip(HLTB, hours) if value]
        self.progress.setText(" · ".join([f"Played {played:.1f} h", *parts]) if game else "")

    def show_dlcs(self, game):
        self.list.clear()
        self.list.addItems(self.db.dlcs(game))

    def set_status(self):
        chosen = self.status.currentText() if self.status.currentIndex() else ""
        self.db.set_status(self.picker.current(), chosen)
        self.refresh()

    def save_hours(self):
        game = self.picker.current()
        try:
            hours = [stats.parse_hours(field.text()) for field in self.hours]
        except ValueError as error:
            self.window_.notify(str(error), "red")
            return
        if game and hours != list(self.db.game_info(game)[1:]):
            self.db.set_hours(game, *hours)
            self.show_progress(game, hours)

    def ask_hltb(self):
        game = self.picker.current()
        if not game:
            return
        dialog = GamerDialog(self.window_, "HowLongToBeat", 560)
        dialog.body.addWidget(label(f"Open the site, go to the page of {game} and copy its address. "
                                    "The link then appears here.", "muted", wrap=True))
        link = dialog.add_field("Link of the game page", "", "https://howlongtobeat.com/game/...")
        clipboard = QApplication.clipboard()

        def paste():
            if hltb.game_id(clipboard.text()):
                link.setText(clipboard.text().strip())

        def get():
            if hltb.game_id(link.text()):
                dialog.accept()
            else:
                dialog.show_error("This is not the link of a HowLongToBeat game page.")

        dialog.add_button("Cancel", dialog.reject, "muted")
        dialog.add_button("Open site", lambda: webbrowser.open(f"https://howlongtobeat.com/?q={quote_plus(game)}"),
                          "pink")
        dialog.add_button("Get times", get, "green", default=True)
        clipboard.dataChanged.connect(paste)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        clipboard.dataChanged.disconnect(paste)
        if accepted:
            number = hltb.game_id(link.text())
            self.look_up.setEnabled(False)
            self.look_up.setText("Searching...")
            self.window_.steam.in_background(self.times_found, game, lambda: hltb.fetch(number))

    def fill_hours(self, game, result):
        self.look_up.setEnabled(True)
        self.look_up.setText("HowLongToBeat")
        if isinstance(result, str):
            self.window_.notify(result, "red")
            return
        name, found = result
        if not any(found):
            self.window_.notify(f"HowLongToBeat has no times for '{name}'.", "red")
            return
        # A time the site does not have leaves the typed one alone
        self.db.set_hours(game, *(new or old for new, old in zip(found, self.db.game_info(game)[1:])))
        if game == self.picker.current():
            self.show_game(game)
        self.window_.notify(f"Saved the times of '{name}' for {game}.", "green")

    def add_game(self):
        added = []

        def save(name):
            if name in self.db.all_games():
                return "This game is already in the list."
            self.db.set_status(name, "Backlog")
            added.append(name)

        if ask_name(self.window_, "Add to backlog", "Game name", save):
            self.filter.setCurrentIndex(0)
            self.picker.search.clear()
            self.refresh()
            self.picker.select(added[0])

    def find_dlcs(self):
        game = self.picker.current()
        appid = self.db.steam_appid(game)
        if appid is None:
            inform(self.window_, "No Steam ID yet", f"The Steam ID of '{game}' is not known yet.\n\nTurn on Steam "
                                                    "detection in Settings and start the game once from Steam. The ID "
                                                    "is then saved." if game else "Add a game first.")
            return
        self.find.setEnabled(False)
        self.find.setText("Searching...")
        self.window_.steam.find_dlcs(game, appid)

    def pick_dlcs(self, game, names):
        self.find.setEnabled(True)
        self.find.setText("Get from Steam")
        if self.window_.stack.currentWidget() is not self or game != self.picker.current():
            return  # the user went on to something else
        if names is None:
            self.window_.notify("Steam did not answer. Check your connection and try again.", "red")
            return
        known = {name.lower() for name in self.db.dlcs(game)}
        new = [name for name in dict.fromkeys(map(self.db.dlc_name, names)) if name.lower() not in known]
        if not new:
            self.window_.notify(f"All DLCs of {game} are already in the list." if names
                                else f"Steam lists no DLCs for {game}.")
            return
        dialog = GamerDialog(self.window_, "DLCs on Steam", 640)
        dialog.body.addWidget(label(f"Choose the DLCs of {game} to add, oldest first. Steam also lists soundtracks "
                                    "and bundles.", "muted", wrap=True))
        picker = TagPicker(new, max_rows=8)
        dialog.body.addWidget(picker)
        dialog.add_button("Cancel", dialog.reject, "muted")
        dialog.add_button("Add selected", dialog.accept, "green", default=True)
        if dialog.exec() == QDialog.DialogCode.Accepted and picker.selected():
            for name in picker.selected():
                self.db.add_dlc(game, name)
            self.show_dlcs(game)
            self.window_.notify(f"{len(picker.selected())} DLC(s) added!", "green")

    def selected(self):
        item = self.list.currentItem()
        if not item:
            self.window_.notify("Select a DLC first.", "red")
        return item and item.text()

    def move(self, step):
        row = self.list.currentRow()
        if row < 0 or not 0 <= row + step < self.list.count():
            return
        game = self.picker.current()
        self.db.swap_dlcs(game, self.list.item(row).text(), self.list.item(row + step).text())
        self.show_dlcs(game)
        self.list.setCurrentRow(row + step)

    def _save(self, action, *args):
        try:
            action(self.picker.current(), *args)
        except sqlite3.IntegrityError:
            return "This DLC already exists for this game."

    def add(self):
        game = self.picker.current()
        if not game:
            self.window_.notify("Add a game first, then its DLCs.", "red")
        elif ask_name(self.window_, "Add DLC", f"DLC name for {game}", lambda name: self._save(self.db.add_dlc, name)):
            self.show_dlcs(game)

    def edit(self):
        old = self.selected()
        if old and ask_name(self.window_, "Edit DLC", "DLC name",
                            lambda name: self._rename(old, name), old):
            self.show_dlcs(self.picker.current())

    def _rename(self, old, name):
        error = self._save(self.db.rename_dlc, old, name)
        if not error:
            self.timers.rename_dlc(self.picker.current(), old, self.db.dlc_name(name))
        return error

    def delete(self):
        name, game = self.selected(), self.picker.current()
        if name and confirm(self.window_, "Delete DLC", f"Delete '{name}' from '{game}'?"):
            self.db.delete_dlc(game, name)
            self.show_dlcs(game)


class ReportPage(Page):
    def __init__(self, window):
        super().__init__(window, "Timeline report")
        row = QHBoxLayout()
        row.setSpacing(16)
        self.picker = GamePicker()
        self.picker.picked.connect(self.show_report)
        self.text = QPlainTextEdit(readOnly=True)
        row.addWidget(self.picker)
        row.addWidget(self.text, 1)
        self.layout_.addLayout(row, 1)

    def refresh(self):
        self.picker.set_games(self.db.games())

    def show_report(self, game):
        self.text.setPlainText(stats.build_report(game, self.db.history(), self.db.dlcs(game)) if game
                               else "No games in your history yet.")


class SettingsPage(Page):
    MODES = {"prompt": "Ask with the Pre-Game Tracker", "auto": "Start the timer automatically"}

    def __init__(self, window):
        super().__init__(window, "Settings")
        area = QScrollArea(widgetResizable=True)
        inner = QWidget(objectName="scrolled")
        grid = QGridLayout(inner)
        grid.setContentsMargins(0, 0, 8, 0)
        grid.setSpacing(16)
        grid.addWidget(self._tags_card(), 0, 0)
        grid.addWidget(self._backup_card(), 0, 1)
        grid.addWidget(self._steam_card(), 1, 0)
        grid.addWidget(self._tray_card(), 1, 1)
        grid.addWidget(self._phone_card(), 2, 0)
        grid.addWidget(self._appearance_card(), 2, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        area.setWidget(inner)
        self.layout_.addWidget(area, 1)

    def refresh(self):
        self.tag_list.clear()
        self.tag_list.addItems(self.db.tags())
        self.interval.setCurrentText(self.db.setting("backup_interval", "none"))
        self.keep.setText(self.db.setting("max_backups", "5"))
        self.path.setText(self.db.setting("backup_path", ""))
        self.last_backup.setText(f"Last successful backup: {self.db.setting('last_backup', 'Never')}")
        for switch, on in ((self.detect, self.db.setting("steam_detection") == "1"),
                           (self.auto_stop, self.db.setting("steam_auto_stop", "1") != "0"),
                           (self.to_tray, self.db.setting("close_to_tray") == "1"),
                           (self.phone, self.db.setting("api_enabled") == "1")):
            switch.blockSignals(True)
            switch.setChecked(on)
            switch.blockSignals(False)
        self.mode.setCurrentText(self.MODES[self.window_.steam_mode()])
        self.theme.setCurrentText(self.db.setting("theme", "Dark"))
        for name, field in self.keys.items():
            field.setKeySequence(QKeySequence(self.window_.hotkey(name)))
        self.show_phone()
        self.show_steam_status()

    # --- Tags ---
    def _tags_card(self):
        frame, box = card()
        box.addWidget(label("Tags", "heading"))
        self.tag_list = QListWidget()
        self.tag_list.setMinimumHeight(180)
        box.addWidget(self.tag_list, 1)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(GlowButton("Add", self.add_tag, "green"))
        row.addWidget(GlowButton("Edit", self.edit_tag))
        row.addWidget(GlowButton("Delete", self.delete_tag, "red"))
        box.addLayout(row)
        return frame

    def _save_tag(self, action, *args):
        if "," in args[-1]:  # an entry stores its tags separated by commas
            return "A tag cannot contain a comma."
        if stats.NUMBERED_DLC.fullmatch(args[-1]):
            return "Add the DLC on the Games page. Its any% and 100% tags then appear by themselves."
        try:
            action(*args)
        except sqlite3.IntegrityError:
            return "This tag already exists."

    def _selected_tag(self):
        item = self.tag_list.currentItem()
        if not item:
            self.window_.notify("Select a tag first.", "red")
        return item and item.text()

    def add_tag(self):
        if ask_name(self.window_, "Add tag", "Tag name", lambda name: self._save_tag(self.db.add_tag, name)):
            self.refresh()

    def edit_tag(self):
        old = self._selected_tag()
        if old and ask_name(self.window_, "Edit tag", "Tag name",
                            lambda name: self._save_tag(self.db.rename_tag, old, name), old):
            self.refresh()

    def delete_tag(self):
        tag = self._selected_tag()
        if tag and confirm(self.window_, "Delete tag", f"Delete tag '{tag}'?"):
            self.db.delete_tag(tag)
            self.refresh()

    # --- Backup ---
    def _backup_card(self):
        frame, box = card()
        box.addWidget(label("Backup", "heading"))
        self.interval = ComboBox()
        self.interval.addItems(["none", "daily", "weekly", "monthly"])
        self.keep, self.path = QLineEdit(), QLineEdit(placeholderText="No location set")
        path_row = QHBoxLayout()
        path_row.addWidget(self.path, 1)
        path_row.addWidget(GlowButton("Browse", self.browse))
        box.addWidget(label("Interval", "muted"))
        box.addWidget(self.interval)
        box.addWidget(label("Backups to keep", "muted"))
        box.addWidget(self.keep)
        box.addWidget(label("Location", "muted"))
        box.addLayout(path_row)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(GlowButton("Save", self.save_backup, "green"))
        row.addWidget(GlowButton("Back up now", self.window_.backup))
        row.addWidget(GlowButton("Restore", self.restore, "pink"))
        box.addLayout(row)
        self.last_backup = label("", "muted")
        box.addWidget(self.last_backup)
        box.addStretch()
        return frame

    def browse(self):
        folder = QFileDialog.getExistingDirectory(self.window_, "Backup location", self.path.text())
        if folder:
            self.path.setText(folder)

    def save_backup(self):
        keep, path = self.keep.text().strip(), self.path.text().strip()
        if not keep.isdecimal():
            self.window_.notify("Backups to keep must be a number.", "red")
        elif self.interval.currentText() != "none" and not path:
            self.window_.notify("Choose a backup location, or set the interval to none.", "red")
        else:
            self.db.set_setting("backup_interval", self.interval.currentText())
            self.db.set_setting("backup_path", path)
            self.db.set_setting("max_backups", keep)
            self.window_.notify("Backup settings saved!", "green")

    def restore(self):
        if not confirm(self.window_, "Restore backup", "Restoring a backup overwrites your current history and "
                                                       "settings.\n\nAre you sure you want to continue?", "Restore"):
            return
        path, _ = QFileDialog.getOpenFileName(self.window_, "Select backup", self.path.text(), "Database files (*.db)")
        if not path:
            return
        try:
            self.db.restore(path)
        except (OSError, ValueError, sqlite3.Error) as error:
            inform(self.window_, "Restore failed", str(error))
        else:
            self.window_.notify("Backup restored!", "green")
        self.window_.timers.store()  # the backup brought its own open timers
        self.window_.apply_theme()
        self.window_.set_hotkeys()
        self.window_.set_api()
        self.window_.refresh()

    # --- Steam ---
    def _steam_card(self):
        frame, box = card()
        box.addWidget(label("Steam", "heading"))
        box.addWidget(label("Detects the game you launch on Steam and tracks it.", "muted", wrap=True))
        self.detect = Switch("Enable Steam detection", False,
                             lambda on: self.db.set_setting("steam_detection", "1" if on else "0"))
        self.auto_stop = Switch("Stop and save when the game exits", True,
                                lambda on: self.db.set_setting("steam_auto_stop", "1" if on else "0"))
        self.mode = ComboBox()
        self.mode.addItems(self.MODES.values())
        self.mode.activated.connect(lambda i: self.db.set_setting("steam_mode", list(self.MODES)[i]))
        box.addWidget(self.detect)
        box.addWidget(self.auto_stop)
        box.addWidget(label("When a Steam game starts", "muted"))
        box.addWidget(self.mode)
        self.steam_status = label("", "pink", wrap=True)
        box.addWidget(self.steam_status)
        box.addWidget(GlowButton("Check now", self.show_steam_status))
        self.window_.steam.name_found.connect(lambda *_: self.show_steam_status())
        box.addStretch()
        return frame

    def show_steam_status(self):
        self.steam_status.setText(self.window_.steam.describe())

    # --- Tray and hotkeys ---
    def _tray_card(self):
        frame, box = card()
        box.addWidget(label("Tray & hotkeys", "heading"))
        self.to_tray = Switch("Keep running in the tray when closed", False,
                              lambda on: self.db.set_setting("close_to_tray", "1" if on else "0"))
        box.addWidget(self.to_tray)
        box.addWidget(label("Hotkeys work while a game is in front. Click a field and press the keys.", "muted",
                            wrap=True))
        self.keys = {}
        for name, title in (("hotkey_switch", "Switch to the next timer"), ("hotkey_pause", "Pause or resume")):
            field = self.keys[name] = QKeySequenceEdit(maximumSequenceLength=1, clearButtonEnabled=True)
            field.editingFinished.connect(lambda name=name: self.save_hotkey(name))
            box.addWidget(label(title, "muted"))
            box.addWidget(field)
        box.addStretch()
        return frame

    def save_hotkey(self, name):
        keys = self.keys[name].keySequence().toString()
        if keys != self.window_.hotkey(name):
            self.db.set_setting(name, keys)
            if self.window_.set_hotkeys():
                self.window_.notify("Hotkey saved!", "green")

    # --- Phone ---
    def _phone_card(self):
        frame, box = card()
        box.addWidget(label("Phone app", "heading"))
        self.phone = Switch("Receive sessions from the phone app", False, self.switch_phone)
        box.addWidget(self.phone)
        box.addWidget(label("Fill these in on the phone. Both must be on the same home network, and this app must be "
                            "open.", "muted", wrap=True))
        self.api_address, self.api_key = QLineEdit(readOnly=True), QLineEdit(readOnly=True)
        for title, field in (("Address", self.api_address), ("Key", self.api_key)):
            field.setAccessibleName(f"Phone app: {title.lower()}")
            box.addWidget(label(title, "muted"))
            box.addWidget(field)
        box.addStretch()
        return frame

    def switch_phone(self, on):
        self.db.set_setting("api_enabled", "1" if on else "0")
        if self.window_.set_api():
            self.window_.notify("The phone app can now send sessions." if on else "The phone app is switched off.")
        self.show_phone()

    def show_phone(self):
        on = self.window_.api.server.isListening()
        address = api.local_address() if on else None
        self.api_address.setText(f"http://{address}:{api.PORT}" if address else "No network found" if on else "")
        self.api_key.setText(self.db.setting("api_key", "") if on else "")

    # --- Appearance ---
    def _appearance_card(self):
        frame, box = card()
        box.addWidget(label("Appearance", "heading"))
        self.theme = ComboBox()
        self.theme.addItems(["Dark", "Light", "System"])
        self.theme.activated.connect(self.change_theme)
        box.addWidget(self.theme)
        box.addStretch()
        return frame

    def change_theme(self):
        self.db.set_setting("theme", self.theme.currentText())
        self.window_.apply_theme()
