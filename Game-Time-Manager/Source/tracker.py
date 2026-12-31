"""The stopwatches. Several can be open at once, each with its own game and tags."""
import time

from PySide6.QtCore import QObject, Signal

from stats import STAMP, format_clock, rename_dlc_tags, split_tags


class Timer:
    """One session that is not saved yet. Change it through Timers, which tells the windows."""

    def __init__(self, game, tags="", steam_appid=None):
        self.game, self.tags, self.steam_appid = game, tags, steam_appid
        self.started = time.strftime(STAMP)
        self.ended = ""
        self.running = False
        self._elapsed = self._since = 0

    @property
    def name(self):
        """Tags first: they tell timers of one game apart when the text is cut off."""
        return " · ".join(filter(None, (self.tags, self.game or "Unnamed session")))

    @property
    def elapsed(self):
        return time.time() - self._since if self.running else self._elapsed

    def resume(self):
        if not self.running:
            self._since = time.time() - self._elapsed
            self.ended = ""
            self.running = True

    def stop(self):
        if self.running:
            self._elapsed = self.elapsed
            self.running = False
            self.ended = time.strftime(STAMP)


class Timers(QObject):
    changed = Signal()  # state changed; a ticking clock is read from Timer.elapsed
    saved = Signal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.items = []
        self.current = None  # the timer on the big clock
        self.changed.connect(self.store)

    def store(self):
        """Keep the open timers in the database, so a crash costs at most the time since the last call."""
        now = time.strftime(STAMP)
        self.db.save_open_timers([(t.game, t.tags, t.steam_appid, t.started, now if t.running else t.ended, t.elapsed)
                                  for t in self.items])

    def recover(self):
        """Bring back, paused, the timers that were open when the app stopped. Returns how many."""
        for game, tags, steam_appid, started, ended, elapsed in self.db.open_timers():
            timer = Timer(game, tags, steam_appid)
            timer.started, timer.ended, timer._elapsed = started, ended, elapsed
            self.items.append(timer)
        if self.items:
            self.select(self.items[-1])
        return len(self.items)

    @property
    def running(self):
        return [t for t in self.items if t.running]

    @property
    def one_at_a_time(self):
        """Starting one timer pauses the others, so no minute counts for both the story and a DLC."""
        return self.db.setting("one_timer", "1") != "0"

    def set_one_at_a_time(self, on):
        self.db.set_setting("one_timer", "1" if on else "0")
        if on and self.running:
            self._pause_others(self.current if self.current.running else self.running[0])
        self.changed.emit()

    def _pause_others(self, timer):
        for other in self.items:
            if other is not timer:
                other.stop()

    def start(self, game, tags="", steam_appid=None):
        """Add a timer next to the open ones. One for a game that Steam runs also ends with that game."""
        if steam_appid is None:
            steam_appid = next((t.steam_appid for t in self.items if t.game == game), None)
        timer = Timer(game, tags, steam_appid)
        self.items.append(timer)
        self.db.start_playing(game)
        self.resume(timer)

    def start_game(self, game, tags="", steam_appid=None):
        """Start from Steam or a command: saves the open timers, except other parts of the same game."""
        self.save([t for t in self.items if t.game != game or set(split_tags(t.tags)) == set(split_tags(tags))])
        self.start(game, tags, steam_appid)

    def select(self, timer):
        self.current = timer
        self.changed.emit()

    def resume(self, timer):
        if self.one_at_a_time:
            self._pause_others(timer)
        timer.resume()
        self.select(timer)

    def stop(self, timer):
        timer.stop()
        self.changed.emit()

    def rename_dlc(self, game, old, new):
        for timer in self.items:
            if timer.game == game:
                timer.tags = rename_dlc_tags(timer.tags, old, new)
        self.changed.emit()

    def toggle(self):
        if self.current:
            self.stop(self.current) if self.current.running else self.resume(self.current)

    def switch(self):
        """Go to the next open timer."""
        if self.items:
            self.resume(self.items[(self.items.index(self.current) + 1) % len(self.items)])

    def save(self, timers):
        """Save and close these timers. Returns how many there were."""
        timers = list(timers)
        for timer in timers:
            timer.stop()
            self.db.add_entry(timer.game, timer.tags, timer.started, timer.ended, format_clock(timer.elapsed))
            self.discard(timer)
        if timers:
            self.saved.emit()
        return len(timers)

    def discard(self, timer):
        self.items.remove(timer)
        if timer is self.current:
            self.current = (self.running or self.items or [None])[-1]
        self.changed.emit()

    def clear(self):
        self.items.clear()
        self.current = None
        self.changed.emit()
