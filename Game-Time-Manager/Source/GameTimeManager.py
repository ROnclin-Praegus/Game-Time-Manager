"""Game Time Manager. Run without arguments for the window, or see the README for the commands."""
import ctypes
import json
import socket
import sys


def send_to_running_app(args, port):
    """Pass a command to the open app. False when no app is running."""
    try:
        connection = socket.create_connection(("127.0.0.1", port), timeout=0.5)
    except OSError:
        return False
    with connection:
        connection.settimeout(5)
        if sys.platform == "win32":
            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # let the open app come to the front
        connection.sendall(json.dumps(args).encode("utf-8"))
        try:
            connection.recv(16)
        except OSError:  # a busy app answers late, but it has the command
            pass
    return True


def main():
    args = sys.argv[1:]
    if args and args[0].lower() not in ("start", "stop"):
        args = ["launch", " ".join(args)]

    from window import IPC_PORT, MainWindow
    # A second copy would write to the same database, so it only shows the one that is open
    if send_to_running_app(args or ["show"], IPC_PORT):
        return 0

    from PySide6.QtWidgets import QApplication
    from database import Database
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)  # the main window can be hidden behind the pre-game tracker
    db = Database()
    window = MainWindow(db)
    if not args or args[0] != "launch":
        window.show()
    if args:
        window.run_command(args)
    code = app.exec()
    db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
