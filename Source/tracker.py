"""The stopwatch and the session it belongs to."""
import time

from PySide6.QtCore import QObject, Signal

from stats import STAMP, format_clock


class Tracker(QObject):
    changed = Signal()  # state changed; the ticking clock is read from .elapsed
    saved = Signal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._clear()

    def _clear(self):
        self.running = False
        self.game = self.tags = self.started = self.ended = ""
        self.steam_appid = None
        self._elapsed = 0
        self._since = 0

    @property
    def active(self):
        """A session is running, or stopped and not saved yet."""
        return bool(self.started)

    @property
    def elapsed(self):
        return time.time() - self._since if self.running else self._elapsed

    def start(self, game, tags="", steam_appid=None):
        """Start a new session. One that is still open is saved first, so its time is not lost."""
        self.save()
        self.game, self.tags, self.steam_appid = game, tags, steam_appid
        self.started = time.strftime(STAMP)
        self.resume()

    def resume(self):
        if self.active and not self.running:
            self._since = time.time() - self._elapsed
            self.ended = ""
            self.running = True
            self.changed.emit()

    def stop(self):
        if self.running:
            self._elapsed = self.elapsed
            self.running = False
            self.ended = time.strftime(STAMP)
            self.changed.emit()

    def save(self):
        if not self.active:
            return False
        self.stop()
        self.db.add_entry(self.game, self.tags, self.started, self.ended, format_clock(self._elapsed))
        self.reset()
        self.saved.emit()
        return True

    def reset(self):
        self._clear()
        self.changed.emit()
