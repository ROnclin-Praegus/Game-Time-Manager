"""Steam detection: which game runs, its name, and a watcher that signals starts and exits."""
import json
import os
import re
import threading
import urllib.request

from PySide6.QtCore import QObject, QTimer, Signal

try:
    import winreg
except ImportError:
    winreg = None


def _registry(root, path, name):
    try:
        with winreg.OpenKey(getattr(winreg, root), path) as key:
            return winreg.QueryValueEx(key, name)[0]
    except (AttributeError, OSError):  # AttributeError: no winreg outside Windows
        return None


def running_appid():
    try:
        return int(_registry("HKEY_CURRENT_USER", r"Software\Valve\Steam", "RunningAppID") or 0)
    except ValueError:
        return 0


def install_path():
    for path in (_registry("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath"),
                 _registry("HKEY_LOCAL_MACHINE", r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                 r"C:\Program Files (x86)\Steam"):
        if path and os.path.exists(path):
            return path
    return None


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as file:
            return file.read()
    except OSError:
        return ""


def local_name(appid):
    """Name from the install manifest in any Steam library, or None."""
    steam = install_path()
    if not steam:
        return None
    libraries = re.findall(r'"path"\s+"([^"]+)"', _read(os.path.join(steam, "steamapps", "libraryfolders.vdf")))
    for folder in [steam, *(p.replace(r"\\", os.sep) for p in libraries)]:
        match = re.search(r'"name"\s+"([^"]+)"', _read(os.path.join(folder, "steamapps", f"appmanifest_{appid}.acf")))
        if match:
            return match[1].strip()
    return None


def _store(path):
    request = urllib.request.Request(f"https://store.steampowered.com/api/{path}",
                                     headers={"User-Agent": "GameTimeManager/2.0"})
    with urllib.request.urlopen(request, timeout=4) as response:
        return json.loads(response.read().decode("utf-8"))


def store_name(appid):
    """Name from the Steam store, or None. Blocks for up to 4 seconds."""
    try:
        entry = _store(f"appdetails?appids={appid}").get(str(appid), {})
        return entry["data"]["name"].strip() if entry.get("success") else None
    except Exception:  # offline, blocked or an unexpected answer: the caller has a fallback name
        return None


def store_dlcs(appid):
    """DLC names from the Steam store, oldest first and unreleased last. None when Steam gives no answer."""
    try:
        answer = _store(f"dlcforapp/?appid={appid}")
        if answer["status"] != 1:
            return None
        dlcs = sorted(answer.get("dlc", []),
                      key=lambda d: int((d.get("release_date") or {}).get("steam") or 0) or float("inf"))
        return list(dict.fromkeys(d["name"].strip() for d in dlcs if d["name"].strip()))
    except Exception:  # offline, blocked or an unexpected answer
        return None


class SteamWatcher(QObject):
    started = Signal(int, str)
    closed = Signal()
    name_found = Signal(int, str)
    dlcs_found = Signal(str, object)  # game, list of names or None

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.last_appid = 0
        self.lookups = set()
        self.name_found.connect(self._on_name_found)
        self.timer = QTimer(self, interval=2000, timeout=self.poll)
        self.timer.start()

    def poll(self):
        if self.db.setting("steam_detection") != "1":
            return
        appid = running_appid()
        if appid == self.last_appid:
            return
        previous, self.last_appid = self.last_appid, appid
        if previous:
            self.closed.emit()
        if appid:
            name = self.name_of(appid)
            if name:
                self.started.emit(appid, name)

    def name_of(self, appid):
        """Known name, or None while the store is asked; name_found follows."""
        name = self.db.steam_name(appid)
        if name:
            return name
        name = local_name(appid)
        if name:
            self.db.save_steam_name(appid, name)
            return name
        if appid not in self.lookups:
            self.lookups.add(appid)
            self._in_background(self.name_found, appid, lambda: store_name(appid) or f"Steam Game ({appid})")
        return None

    def find_dlcs(self, game, appid):
        """Ask the store; dlcs_found follows."""
        self._in_background(self.dlcs_found, game, lambda: store_dlcs(appid))

    @staticmethod
    def _in_background(signal, key, look_up):
        def work():
            result = look_up()
            try:
                signal.emit(key, result)
            except RuntimeError:  # the app closed during the lookup
                pass
        threading.Thread(target=work, daemon=True).start()

    def _on_name_found(self, appid, name):
        self.lookups.discard(appid)
        self.db.save_steam_name(appid, name)
        if appid == self.last_appid:
            self.started.emit(appid, name)

    def describe(self):
        appid = running_appid()
        if not appid:
            return ("Steam client found. No game is currently running." if install_path()
                    else "Steam client not detected on this machine.")
        name = self.name_of(appid)
        return f"Detected running game: {name} (AppID: {appid})" if name else \
            f"Detected running AppID: {appid} (querying Steam...)"
