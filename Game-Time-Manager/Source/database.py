"""SQLite storage: sessions, tags, DLCs, settings, Steam name cache and backups."""
import os
import shutil
import sqlite3
import sys
import time
from datetime import datetime

from stats import NUMBERED_DLC, dlc_tags, rename_dlc_tags, split_tags

BASE_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DB_NAME = "Game Time.db"
BACKUP_STAMP = "%Y-%m-%d %H:%M:%S"
BACKUP_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}


class Database:
    def __init__(self, path=None):
        self.path = path or os.path.join(BASE_DIR, DB_NAME)
        self.open()

    def open(self):
        self.conn = sqlite3.connect(self.path)
        with self.conn as c:
            c.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, game_name TEXT, "
                      "tags TEXT, start_time TEXT, end_time TEXT, total_time TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS tags (id INTEGER PRIMARY KEY AUTOINCREMENT, tag_name TEXT UNIQUE)")
            c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS dlcs (id INTEGER PRIMARY KEY AUTOINCREMENT, game_name TEXT, "
                      "dlc_name TEXT, UNIQUE(game_name, dlc_name))")
            c.execute("CREATE TABLE IF NOT EXISTS steam_cache (appid INTEGER PRIMARY KEY, game_name TEXT)")
            # Timers that are not saved yet, kept here in case the app or the computer stops
            c.execute("CREATE TABLE IF NOT EXISTS open_timers (game TEXT, tags TEXT, steam_appid INTEGER, "
                      "started TEXT, ended TEXT, elapsed REAL)")
            # Backlog status, and hours to beat for the story, story plus extras and everything
            c.execute("CREATE TABLE IF NOT EXISTS games (name TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT '', "
                      "main REAL, extra REAL, full REAL)")
            # Sessions that came from the phone, so one that is sent again is not stored twice
            c.execute("CREATE TABLE IF NOT EXISTS received (id TEXT PRIMARY KEY)")
            # Databases from the first releases miss these columns
            columns = [row[1] for row in c.execute("PRAGMA table_info(history)")]
            for column in ("game_name", "tags"):
                if column not in columns:
                    c.execute(f"ALTER TABLE history ADD COLUMN {column} TEXT")
            for number, name in c.execute("SELECT id, dlc_name FROM dlcs WHERE dlc_name LIKE '%,%'").fetchall():
                c.execute("UPDATE OR REPLACE dlcs SET dlc_name = ? WHERE id = ?", (self.dlc_name(name), number))
        self._name_numbered_dlcs()

    def close(self):
        self.conn.close()

    def _rows(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def _write(self, sql, *args):
        with self.conn:
            self.conn.execute(sql, args)

    # --- Sessions ---
    def history(self, limit=-1):
        """Newest first: (id, game, tags, start, end, total)."""
        return self._rows("SELECT id, COALESCE(game_name, ''), COALESCE(tags, ''), COALESCE(start_time, ''), "
                          "COALESCE(end_time, ''), COALESCE(total_time, '') FROM history ORDER BY id DESC LIMIT ?", limit)

    def add_entry(self, game, tags, start, end, total):
        tags = self.name_dlc_tags(game, tags)
        self._write("INSERT INTO history (game_name, tags, start_time, end_time, total_time) VALUES (?, ?, ?, ?, ?)",
                    game, tags, start, end, total)

    def receive(self, rows):
        """Add sessions (id, game, tags, start, end, total) whose id is new. Returns how many were."""
        new = 0
        with self.conn as c:
            for number, game, tags, *times in rows:
                if c.execute("INSERT OR IGNORE INTO received VALUES (?)", (number,)).rowcount:
                    c.execute("INSERT INTO history (game_name, tags, start_time, end_time, total_time) "
                              "VALUES (?, ?, ?, ?, ?)", (game, self.name_dlc_tags(game, tags), *times))
                    new += 1
        return new

    def update_entry(self, entry_id, game, tags, start, end, total):
        self._write("UPDATE history SET game_name=?, tags=?, start_time=?, end_time=?, total_time=? WHERE id=?",
                    game, tags, start, end, total, entry_id)

    def delete_entry(self, entry_id):
        self._write("DELETE FROM history WHERE id=?", entry_id)

    def games(self):
        return [r[0] for r in self._rows("SELECT DISTINCT game_name FROM history WHERE game_name IS NOT NULL "
                                         "AND game_name != '' ORDER BY game_name")]

    def all_games(self):
        """Played games, and games that only have a backlog status."""
        planned = [r[0] for r in self._rows("SELECT name FROM games WHERE status != ''")]
        return sorted({*self.games(), *planned}, key=str.lower)

    def game_info(self, name):
        """(status, main, extra, full); hours are None when unknown."""
        rows = self._rows("SELECT status, main, extra, full FROM games WHERE name = ?", name)
        return rows[0] if rows else ("", None, None, None)

    def game_statuses(self):
        return dict(self._rows("SELECT name, status FROM games"))

    def set_status(self, name, status):
        self._write("INSERT INTO games (name, status) VALUES (?, ?) ON CONFLICT(name) DO UPDATE "
                    "SET status = excluded.status", name, status)

    def set_hours(self, name, main, extra, full):
        self._write("INSERT INTO games (name, main, extra, full) VALUES (?, ?, ?, ?) ON CONFLICT(name) DO UPDATE "
                    "SET main = excluded.main, extra = excluded.extra, full = excluded.full", name, main, extra, full)

    def start_playing(self, name):
        self._write("UPDATE games SET status = 'Playing' WHERE name = ? AND status = 'Backlog'", name)

    # --- Open timers, for crash recovery ---
    def open_timers(self):
        return self._rows("SELECT game, tags, steam_appid, started, ended, elapsed FROM open_timers ORDER BY rowid")

    def save_open_timers(self, rows):
        with self.conn as c:
            c.execute("DELETE FROM open_timers")
            c.executemany("INSERT INTO open_timers VALUES (?, ?, ?, ?, ?, ?)", rows)

    def export(self, path):
        rows = self.history()
        if not rows:
            return False
        with open(path, "w", encoding="utf-8") as file:
            file.write("--- GAME TIME HISTORY LOG ---\n\n")
            for _, game, tags, start, end, total in rows:
                file.write(f"Game: {game or 'Unknown Game'} | Tags: {tags or 'None'} | Started: {start} | "
                           f"Ended: {end} | Total Time: {total}\n")
        return True

    # --- Tags; add and rename raise sqlite3.IntegrityError on a duplicate ---
    def tags(self):
        """The general tags; those of a DLC follow from the DLC list of its game."""
        names = (r[0] for r in self._rows("SELECT tag_name FROM tags ORDER BY tag_name"))
        return [name for name in names if not NUMBERED_DLC.fullmatch(name)]

    def add_tag(self, name):
        self._write("INSERT INTO tags (tag_name) VALUES (?)", name)

    def rename_tag(self, old, new):
        self._write("UPDATE tags SET tag_name = ? WHERE tag_name = ?", new, old)

    def delete_tag(self, name):
        self._write("DELETE FROM tags WHERE tag_name = ?", name)

    # --- DLCs; the id gives the order. Sessions refer to a DLC by name, in the tags of stats.dlc_tags ---
    @staticmethod
    def dlc_name(text):
        """Without commas, because those separate the tags of a session."""
        return " ".join(text.replace(",", " ").split())

    def name_dlc_tags(self, game, tags):
        """Replace the older 'DLC 2 - any%' by the name of the second DLC of the game, if there is one."""
        dlcs, named = self.dlcs(game), []
        for tag in split_tags(tags):
            match = NUMBERED_DLC.fullmatch(tag)
            if match and f"DLC {match[1]}" not in dlcs and 1 <= int(match[1]) <= len(dlcs):
                tag = f"{dlcs[int(match[1]) - 1]} - {match[2].lower()}"
            named.append(tag)
        return ", ".join(dict.fromkeys(named))

    def _name_numbered_dlcs(self):
        """Do that for all sessions. The first time, a copy of the database is kept next to it."""
        changes = []
        for number, game, tags in self._rows("SELECT id, game_name, tags FROM history WHERE tags LIKE '%DLC %'"):
            if any(NUMBERED_DLC.fullmatch(tag) for tag in split_tags(tags)):
                named = self.name_dlc_tags(game, tags)
                if named != tags:
                    changes.append((named, number))
        if not changes:
            return
        copy = os.path.join(os.path.dirname(self.path), "Game Time before DLC names.db")
        try:
            if not os.path.exists(copy):
                shutil.copy2(self.path, copy)
        except OSError:
            return  # no copy, no change; the next start tries again
        with self.conn as c:
            c.executemany("UPDATE history SET tags = ? WHERE id = ?", changes)

    def dlcs(self, game):
        return [r[0] for r in self._rows("SELECT dlc_name FROM dlcs WHERE game_name = ? ORDER BY id", game)]

    def add_dlc(self, game, name):
        self._write("INSERT INTO dlcs (game_name, dlc_name) VALUES (?, ?)", game, self.dlc_name(name))
        self._name_numbered_dlcs()  # sessions may have waited for the name of this number

    def rename_dlc(self, game, old, new):
        """The sessions of the DLC follow."""
        new = self.dlc_name(new)
        with self.conn as c:
            c.execute("UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?", (new, game, old))
            for number, tags in c.execute("SELECT id, tags FROM history WHERE game_name = ?", (game,)).fetchall():
                if set(split_tags(tags)) & set(dlc_tags(old)):
                    c.execute("UPDATE history SET tags = ? WHERE id = ?", (rename_dlc_tags(tags, old, new), number))

    def delete_dlc(self, game, name):
        self._write("DELETE FROM dlcs WHERE game_name = ? AND dlc_name = ?", game, name)

    def swap_dlcs(self, game, first, second):
        rename = "UPDATE dlcs SET dlc_name = ? WHERE game_name = ? AND dlc_name = ?"
        temp = f"TEMP_SWAP_{time.time()}"  # names are unique per game, so the swap needs a third name
        with self.conn as c:
            c.execute(rename, (temp, game, first))
            c.execute(rename, (first, game, second))
            c.execute(rename, (second, game, temp))

    # --- Settings ---
    def setting(self, key, default=None):
        rows = self._rows("SELECT value FROM settings WHERE key = ?", key)
        return rows[0][0] if rows else default

    def set_setting(self, key, value):
        self._write("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", key, value)

    # --- Steam IDs and names, saved when a game is detected ---
    def steam_name(self, appid):
        rows = self._rows("SELECT game_name FROM steam_cache WHERE appid = ?", appid)
        return rows[0][0] if rows else None

    def steam_appid(self, game):
        rows = self._rows("SELECT appid FROM steam_cache WHERE game_name = ? COLLATE NOCASE", game)
        return rows[0][0] if rows else None

    def save_steam_name(self, appid, name):
        self._write("INSERT OR REPLACE INTO steam_cache (appid, game_name) VALUES (?, ?)", appid, name)

    # --- Backups ---
    def backup_due(self):
        days = BACKUP_DAYS.get(self.setting("backup_interval"))
        if days is None:
            return False
        last = self.setting("last_backup")
        return not last or (datetime.now() - datetime.strptime(last, BACKUP_STAMP)).days >= days

    def backup(self):
        """Copy the database to the backup folder and drop the oldest copies. Raises OSError."""
        folder = self.setting("backup_path")
        if not folder or not os.path.exists(folder):
            raise FileNotFoundError("Backup folder not found.")
        shutil.copy2(self.path, os.path.join(folder, f"GameTime_Backup_{datetime.now():%Y%m%d_%H%M%S}.db"))

        keep = self.setting("max_backups", "5")
        keep = int(keep) if keep.isdigit() else 5
        backups = sorted(f for f in os.listdir(folder) if f.startswith("GameTime_Backup_") and f.endswith(".db"))
        for name in backups[:-keep]:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass
        self.set_setting("last_backup", datetime.now().strftime(BACKUP_STAMP))

    def restore(self, backup_file):
        """Replace the database with a backup. A file that is not one is refused before anything is overwritten."""
        check = sqlite3.connect(backup_file)
        try:
            check.execute("SELECT start_time, end_time, total_time FROM history LIMIT 1")
        except sqlite3.DatabaseError:
            raise ValueError("This file is not a Game Time Manager backup.") from None
        finally:
            check.close()
        self.close()
        try:
            shutil.copy2(backup_file, self.path)
        finally:
            self.open()
