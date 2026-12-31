"""Tray icon, system-wide hotkeys and the short on-screen message they give while a game is in front."""
import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from stats import format_clock
from widgets import label

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFIERS = ((Qt.KeyboardModifier.AltModifier, 1), (Qt.KeyboardModifier.ControlModifier, 2),
             (Qt.KeyboardModifier.ShiftModifier, 4), (Qt.KeyboardModifier.MetaModifier, 8))


def windows_keys(text):
    """(modifiers, virtual key) of 'Ctrl+Shift+F9', or None when it cannot be a hotkey.

    Allowed are F1 to F24, and letters and digits together with Ctrl, Alt or the Windows key.
    """
    sequence = QKeySequence(text)
    if sequence.count() != 1:
        return None
    key, held = sequence[0].key(), sequence[0].keyboardModifiers()
    modifiers = sum(value for flag, value in MODIFIERS if held & flag)
    if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
        return modifiers, 0x70 + key - Qt.Key.Key_F1
    if (Qt.Key.Key_A <= key <= Qt.Key.Key_Z or Qt.Key.Key_0 <= key <= Qt.Key.Key_9) and modifiers & ~4:
        return modifiers, int(key)  # Qt and Windows use the same numbers here
    return None


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self):
        super().__init__()
        self.actions = {}
        QApplication.instance().installNativeEventFilter(self)

    def set(self, number, text, action):
        """Bind a hotkey; an empty text only removes the old one. False when the keys are invalid or taken."""
        if sys.platform != "win32":
            return not text
        user32 = ctypes.windll.user32
        if self.actions.pop(number, None):
            user32.UnregisterHotKey(None, number)
        if not text:
            return True
        keys = windows_keys(text)
        if not keys or not user32.RegisterHotKey(None, number, keys[0] | MOD_NOREPEAT, keys[1]):
            return False
        self.actions[number] = action
        return True

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam in self.actions:
                self.actions[msg.wParam]()
                return True, 0
        return False, 0


class Toast:
    """Message in the corner that never takes the keyboard or mouse from the game."""

    def __init__(self):
        self.label = label()
        self.label.setObjectName("toast")
        self.label.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                                  | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput
                                  | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.label.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.timer = QTimer(self.label, singleShot=True, interval=2500, timeout=self.label.hide)

    def show(self, text):
        self.label.setText(text)
        self.label.adjustSize()
        corner = QApplication.primaryScreen().availableGeometry().topRight()
        self.label.move(corner.x() - self.label.width() - 24, corner.y() + 24)
        self.label.show()
        self.timer.start()


class Tray(QSystemTrayIcon):
    def __init__(self, window):
        super().__init__(window)
        self.window_, self.timers = window, window.timers
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self.fill)
        self.setContextMenu(self.menu)
        self.fill()  # an empty menu would never open
        self.activated.connect(self._on_click)
        self.timers.changed.connect(self.show_state)
        self.show_state()

    def _on_click(self, reason):
        if reason == self.ActivationReason.Trigger:
            self.window_.bring_up()

    def show_state(self):
        timer = self.timers.current
        state = f"{'Tracking' if timer.running else 'Paused'}: {timer.name}" if timer else "No open timers"
        self.setToolTip(f"Game Time Manager\n{state}"[:120])

    def fill(self):
        self.menu.clear()
        self.menu.addAction("Open Game Time Manager", self.window_.bring_up)
        self.menu.addSeparator()
        for timer in self.timers.items:
            text = f"{format_clock(timer.elapsed)[:-3]}   {timer.name}".replace("&", "&&")
            action = self.menu.addAction(text, lambda t=timer: self.timers.resume(t))
            action.setCheckable(True)
            action.setChecked(timer.running)
        self.menu.addAction("New timer...", self.window_.new_timer)
        if self.timers.items:
            self.menu.addAction("Pause" if self.timers.current.running else "Resume", self.timers.toggle)
            self.menu.addAction("Save all", lambda: self.timers.save(self.timers.items))
        self.menu.addSeparator()
        self.menu.addAction("Quit", self.window_.quit)
