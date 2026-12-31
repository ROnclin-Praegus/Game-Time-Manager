"""Main window: side menu, pages, and the wiring between timer, Steam, commands and backups."""
import json
import sqlite3
import webbrowser
from datetime import datetime

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtNetwork import QHostAddress, QTcpServer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QMainWindow, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

import theme
from pages import DashboardPage, GamesPage, HistoryPage, ReportPage, SettingsPage, StatsPage
from stats import filter_history, format_clock, split_tags, total_seconds, week_start
from steam import SteamWatcher
from tracker import Timers
from tray import Hotkeys, Toast, Tray
from widgets import GamerDialog, GlowButton, TagPicker, choose, glyph_icon, label

VERSION = "v2.0.0"
IPC_PORT = 54321
PAGES = [("Dashboard", "\ue80f", DashboardPage), ("History", "\ue81c", HistoryPage), ("Stats", "\ue9d2", StatsPage),
         ("Games", "\ue7fc", GamesPage), ("Report", "\ue8a5", ReportPage), ("Settings", "\ue713", SettingsPage)]
HOTKEYS = {"hotkey_switch": "Ctrl+Shift+F9", "hotkey_pause": "Ctrl+Shift+F10"}


class MainWindow(QMainWindow):
    def __init__(self, db, port=IPC_PORT):
        super().__init__()
        self.db = db
        self.timers = Timers(db, self)
        self.steam = SteamWatcher(db, self)
        self.pre_game = None
        self.slide = None
        self.in_tray = self.quitting = False
        self.toast, self.hotkeys = Toast(), Hotkeys()
        self.tray = Tray(self)
        self.setWindowTitle("Game Time Manager")
        self.setMinimumSize(1000, 670)
        room = self.screen().availableSize()
        self.resize(min(1240, room.width() - 40), min(820, room.height() - 60))

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(root)
        layout.addWidget(self._sidebar())
        content = QWidget(objectName="page")
        content.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        box = QVBoxLayout(content)
        box.setContentsMargins(0, 0, 0, 10)
        self.stack = QStackedWidget()
        self.status = label()
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setMinimumHeight(24)
        self.status_timer = QTimer(self, singleShot=True, interval=8000, timeout=self.status.clear)
        box.addWidget(self.stack, 1)
        box.addWidget(self.status)
        layout.addWidget(content, 1)

        self.pages = [page(self) for _, _, page in PAGES]
        for page in self.pages:
            self.stack.addWidget(page)
        self.apply_theme()
        self.go_to(0)

        self.timers.changed.connect(self._on_timers)
        self.timers.saved.connect(self._on_saved)
        self.mini_timer = QTimer(self, interval=250, timeout=self._show_mini)
        self.steam.started.connect(self._on_steam_started)
        self.steam.closed.connect(self._on_steam_closed)
        QApplication.styleHints().colorSchemeChanged.connect(self._on_system_theme)

        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._on_connection)
        self.server.listen(QHostAddress(QHostAddress.SpecialAddress.LocalHost), port)
        self.tray.show()
        self.set_hotkeys()
        recovered = self.timers.recover()
        if recovered:
            self.notify(f"The app was not closed normally. Recovered {recovered} open timer(s), now paused.", "green")
        self.minute = QTimer(self, interval=60_000, timeout=self._on_minute)
        self.minute.start()
        QTimer.singleShot(1000, self, self.check_backup)

    # --- Layout ---
    def _sidebar(self):
        bar = QFrame(objectName="sidebar")
        bar.setFixedWidth(225)
        box = QVBoxLayout(bar)
        box.setContentsMargins(0, 22, 0, 16)
        box.setSpacing(2)
        logo = label()
        logo.setTextFormat(Qt.TextFormat.RichText)
        logo.setContentsMargins(20, 0, 0, 18)
        self.logo = logo
        box.addWidget(logo)
        self.nav = QButtonGroup(self)
        for i, (name, _, _) in enumerate(PAGES):
            button = QPushButton(name, checkable=True)
            button.setProperty("nav", True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav.addButton(button, i)
            box.addWidget(button)
        self.nav.idClicked.connect(self.go_to)
        box.addStretch()
        self.mini = label("", "mono")
        self.mini.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.mini)
        pizza = GlowButton("🍕 Send pizza hawaii\nto Nicolaï", self.order_pizza, "pink")
        row = QHBoxLayout()
        row.setContentsMargins(16, 10, 16, 10)
        row.addWidget(pizza)
        box.addLayout(row)
        version = label(VERSION, "muted")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(version)
        return bar

    def apply_theme(self):
        theme.apply(QApplication.instance(), self.db.setting("theme", "Dark"))
        c = theme.C
        self.logo.setText(f'<span style="font-size:25px; font-weight:700; line-height:90%">GAME '
                          f'<span style="color:{c["cyan"]}">TIME</span><br>MANAGER</span>')
        self.setWindowIcon(glyph_icon("\ue7fc", c["cyan"], 32))
        self.tray.setIcon(self.windowIcon())
        self._show_nav_icons()

    def _show_nav_icons(self):
        for button, (_, glyph, _) in zip(self.nav.buttons(), PAGES):
            button.setIcon(glyph_icon(glyph, theme.C["cyan" if button.isChecked() else "muted"]))

    def _on_system_theme(self):
        if self.db.setting("theme") == "System":
            self.apply_theme()

    def go_to(self, index):
        changed = self.stack.currentIndex() != index
        page = self.pages[index]
        self.nav.button(index).setChecked(True)
        self._show_nav_icons()
        self.stack.setCurrentIndex(index)
        page.refresh()
        if changed and self.isVisible():
            if self.slide:
                self.slide.stop()
            self.slide = QPropertyAnimation(page, b"pos", self, duration=220)
            self.slide.setStartValue(QPoint(40, 0))
            self.slide.setEndValue(QPoint(0, 0))
            self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.slide.start()

    def refresh(self):
        self.stack.currentWidget().refresh()

    def notify(self, text, kind="cyan"):
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {theme.C[kind]}")
        self.status_timer.start()

    def order_pizza(self):
        webbrowser.open("https://www.dominos.nl/menu-pizza/pizza-hawaii-phaw")

    # --- Timer ---
    def _on_timers(self):
        self.mini_timer.start() if self.timers.running else self.mini_timer.stop()
        self._show_mini()

    def _show_mini(self):
        lines = [f"{'●' if t.running else 'II'} {format_clock(t.elapsed)[:-3]}" for t in self.timers.items]
        self.mini.setText("\n".join(lines[:4] + ["..."] * (len(lines) > 4)))

    def _on_saved(self):
        self.refresh()
        self.notify("Time saved!", "green")

    def _on_minute(self):
        if self.timers.running:
            self.timers.store()
            self.check_goal()

    # --- Weekly goal ---
    def weekly_goal(self):
        """(kind, goal in seconds, played seconds this week); kind is none, target or limit."""
        rows = filter_history(self.db.history(), week_start(datetime.now()))
        played = total_seconds(rows) + sum(t.elapsed for t in self.timers.items)
        return self.db.setting("goal_kind", "none"), float(self.db.setting("goal_hours", "10")) * 3600, played

    def check_goal(self):
        """Say once a week that the target or limit is reached."""
        self.pages[0].show_goal()
        kind, goal, played = self.weekly_goal()
        week = week_start(datetime.now()).strftime("%Y-%m-%d")
        if kind != "none" and played >= goal and self.db.setting("goal_told") != week:
            self.db.set_setting("goal_told", week)
            text = f"Weekly {kind} of {goal / 3600:g} hours reached!"
            self.notify(text, "red" if kind == "limit" else "green")
            self.toast.show(text)

    # --- Tray and hotkeys ---
    def bring_up(self):
        self.in_tray = False
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def new_timer(self):
        self.bring_up()
        self.go_to(0)
        self.pages[0].new_timer()

    def quit(self):
        self.quitting = True
        self.bring_up()  # the question about unsaved time needs a visible window
        self.close()
        self.quitting = False

    def hotkey(self, name):
        return self.db.setting(name, HOTKEYS[name])

    def set_hotkeys(self):
        """Bind the hotkeys from the settings. Returns False when one of them does not work."""
        actions = {"hotkey_switch": self._on_switch_key, "hotkey_pause": self._on_pause_key}
        failed = [self.hotkey(name) for number, name in enumerate(HOTKEYS, 1)
                  if not self.hotkeys.set(number, self.hotkey(name), actions[name])]
        if failed:
            self.notify(f"Hotkey not available: {', '.join(failed)}. Choose another one in Settings.", "red")
        return not failed

    def _on_switch_key(self):
        self.timers.switch()
        self._toast_timer()

    def _on_pause_key(self):
        self.timers.toggle()
        self._toast_timer()

    def _toast_timer(self):
        timer = self.timers.current
        self.toast.show(f"{'● Tracking' if timer.running else 'II Paused'}  {timer.name}  "
                        f"{format_clock(timer.elapsed)[:-3]}" if timer else "No open timers")

    # --- Pre-game tracker ---
    def open_pre_game(self, game, steam_appid=None):
        if self.pre_game:
            return
        game = game or "Unknown Game"
        # No parent: it must also show while the main window is hidden or has another dialog open
        dialog = self.pre_game = GamerDialog(None, "Pre-game tracker", 540)
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        dialog.setWindowIcon(self.windowIcon())
        dialog.steam_appid = steam_appid
        dialog.body.addWidget(label("Do you want to track time for this game?"))
        dialog.body.addWidget(label(game, "game", wrap=True))
        dialog.body.addWidget(label("Tags (optional)", "muted"))
        tags = TagPicker(self.db.tags())
        dialog.body.addWidget(tags)
        dialog.add_button("No", dialog.reject, "red")
        dialog.add_button("Yes, track", dialog.accept, "green", default=True)

        def finished(result):
            self.pre_game = None
            dialog.deleteLater()
            if result:
                if not self.in_tray:
                    self.show()
                self.timers.start_game(game, tags.text(), steam_appid)
            elif not self.isVisible() and not self.in_tray:
                QApplication.quit()

        dialog.finished.connect(finished)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    # --- Steam ---
    def steam_mode(self):
        return "auto" if self.db.setting("steam_mode") == "auto" else "prompt"

    def _on_steam_started(self, appid, name):
        if self.timers.running or self.pre_game:
            return
        if self.steam_mode() == "auto":
            self.timers.start_game(name, steam_appid=appid)
            self.notify(f"Steam: started tracking '{name}'")
        else:
            self.open_pre_game(name, appid)

    def _on_steam_closed(self):
        if self.pre_game and self.pre_game.steam_appid is not None:
            self.pre_game.reject()
        if (self.db.setting("steam_auto_stop", "1") != "0"
                and self.timers.save(t for t in self.timers.items if t.steam_appid is not None)):
            self.notify("Steam: game closed, session saved!", "green")

    # --- Commands from another GameTimeManager process ---
    def _on_connection(self):
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            connection.readyRead.connect(lambda c=connection: self._on_data(c))
            connection.disconnected.connect(connection.deleteLater)

    def _on_data(self, connection):
        data = bytes(connection.readAll()).decode("utf-8", "replace")
        connection.write(b"OK")
        connection.disconnectFromHost()
        try:
            args = json.loads(data)
        except json.JSONDecodeError:
            args = data.strip().split(" ", 1)
        if isinstance(args, list) and args:
            self.run_command([str(a) for a in args])

    def run_command(self, args):
        command, game, tags = (args + ["", ""])[:3]
        command = command.lower()
        if command == "show":
            self.bring_up()
        elif command == "launch":
            self.open_pre_game(game)
        elif command == "start":
            known = {tag.lower(): tag for tag in self.db.tags()}
            wanted = split_tags(tags)
            valid = [known[t.lower()] for t in wanted if t.lower() in known]
            self.timers.start_game(game, ", ".join(valid))
            ignored = len(wanted) - len(valid)
            self.notify(f"Command: started '{game}'" + (f" ({ignored} unknown tag(s) ignored)" if ignored else ""))
        elif command == "stop":
            if self.timers.save(self.timers.items):
                self.notify("Command: stopped and saved!", "green")
            else:
                self.notify("Command: nothing to save.", "red")

    # --- Backups ---
    def check_backup(self):
        if self.db.setting("backup_interval") is not None:
            if self.db.backup_due():
                self.backup()
        elif self.isVisible():  # not while only the pre-game tracker shows
            answer = choose(self, "Backup setup", "Database backup is not configured.\nWould you like to set it up now?",
                            [("off", "Disable backup", "muted"), ("setup", "Set up backup", "green")])
            if answer == "off":
                self.db.set_setting("backup_interval", "none")
            elif answer == "setup":
                self.go_to(len(PAGES) - 1)

    def backup(self):
        try:
            self.db.backup()
        except (OSError, sqlite3.Error) as error:
            self.notify(f"Backup failed: {error}", "red")
        else:
            self.refresh()
            self.notify("Backup successful!", "green")

    # --- Closing ---
    def closeEvent(self, event):
        if QApplication.instance().isSavingSession():  # Windows shuts down: the timers come back at the next start
            self.timers.store()
            event.accept()
            return
        if not self.quitting and self.db.setting("close_to_tray") == "1" and self.tray.isSystemTrayAvailable():
            event.ignore()
            self.in_tray = True
            self.hide()
            return
        if self.timers.items:
            answer = choose(self, "Unsaved time", "You have an active timer or unsaved time.\nWhat would you like to do?",
                            [("cancel", "Cancel", "muted"), ("discard", "Discard & exit", "red"),
                             ("save", "Save & exit", "green")])
            if answer not in ("save", "discard"):
                event.ignore()
                return
            if answer == "save":
                self.timers.save(self.timers.items)
            else:
                self.timers.clear()
        event.accept()
        self.tray.hide()
        QApplication.quit()
