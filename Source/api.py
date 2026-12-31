"""HTTP API for the phone app on the home network: receives sessions, gives the games, DLCs and tags.

Off until switched on in Settings.
"""
import hmac
import json
import secrets
import socket
import sqlite3
import uuid

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QHostAddress, QTcpServer

from stats import STAMP, format_clock, parse_seconds, parse_stamp, split_tags

PORT = 8080
MAX_REQUEST = 1024 * 1024
REASONS = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found", 411: "Length Required",
           413: "Content Too Large", 500: "Internal Server Error"}


def new_key():
    """80 random bits, without look-alike characters because it may be typed over on the phone."""
    letters = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(16))
    return "-".join(letters[i:i + 4] for i in range(0, 16, 4))


def local_address():
    """This computer's address on the home network, or None without a network. Sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
        except OSError:
            return None


def clean_entry(entry):
    """(id, game, tags, start, end, total) in the form the history uses, or None when something is wrong."""
    try:
        values = [entry[key] for key in ("id", "game_name", "tags", "start_time", "end_time", "total_time")]
        if not all(isinstance(value, str) and len(value) <= 500 for value in values):
            return None
        number, game, tags, start, end, total = (" ".join(value.split()) for value in values)
        start, end, total = parse_stamp(start), parse_stamp(end), parse_seconds(total[:20])
        if start is None or end is None or total is None:
            return None
        (game + tags).encode()  # half of an emoji is valid JSON, but the database refuses it
        return (str(uuid.UUID(number)), game, ", ".join(split_tags(tags)), start.strftime(STAMP), end.strftime(STAMP),
                format_clock(total))
    except (KeyError, TypeError, ValueError):
        return None


class PhoneApi(QObject):
    received = Signal(int)  # number of new sessions

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._on_connection)

    def start(self, port=PORT, address=QHostAddress.SpecialAddress.AnyIPv4):
        """False when another program uses the port."""
        if not self.db.setting("api_key"):
            self.db.set_setting("api_key", new_key())
        return self.server.isListening() or self.server.listen(QHostAddress(address), port)

    def stop(self):
        self.server.close()

    # --- Requests ---
    def answer(self, method, path, authorization, body):
        """(status, content) for one request."""
        key = self.db.setting("api_key")
        if not key or not hmac.compare_digest(authorization.encode(), f"Bearer {key}".encode()):
            return 401, {"error": "Wrong or missing key."}
        if (method, path) == ("GET", "/api/status"):
            return 200, {"status": "ok"}
        if (method, path) == ("GET", "/api/library"):
            return 200, {"games": [{"name": game, "dlcs": self.db.dlcs(game)} for game in self.db.all_games()],
                         "tags": self.db.tags()}
        if (method, path) != ("POST", "/api/time-entries"):
            return 404, {"error": "Unknown address."}
        try:
            entries = json.loads(body)
        except (ValueError, RecursionError):
            entries = None
        if not isinstance(entries, list):
            return 400, {"error": "The body must be a JSON array of sessions."}
        good = [(entry["id"], row) for entry in entries if (row := clean_entry(entry))]
        try:
            new = self.db.receive([row for _, row in good])
        except sqlite3.Error as error:
            return 500, {"error": str(error)}
        if new:
            self.received.emit(new)
        return 200, {"saved": [entry_id for entry_id, _ in good]}

    # --- HTTP ---
    def _on_connection(self):
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            connection.setReadBufferSize(MAX_REQUEST)
            connection.readyRead.connect(lambda c=connection: self._on_data(c))
            connection.disconnected.connect(connection.deleteLater)
            QTimer.singleShot(15000, connection, connection.abort)

    def _on_data(self, connection):
        data = bytes(connection.peek(MAX_REQUEST))
        head, end, body = data.partition(b"\r\n\r\n")
        lines = head.decode("latin-1").split("\r\n")
        fields = (line.partition(":") for line in lines[1:])
        headers = {name.strip().lower(): value.strip() for name, _, value in fields}
        length = headers.get("content-length", "0")
        if end and ("transfer-encoding" in headers or not (length.isascii() and length.isdigit())):
            status, content = 411, {"error": "Content-Length is required."}
        elif len(data) >= MAX_REQUEST or end and len(length) > 9 or end and int(length) > MAX_REQUEST - len(head) - 5:
            status, content = 413, {"error": "The request is too large."}
        elif not end or len(body) < int(length):
            return  # the rest is still on its way
        else:
            method, _, target = lines[0].partition(" ")
            path = target.split(" ")[0].split("?")[0]
            status, content = self.answer(method, path, headers.get("authorization", ""), body[:int(length)])
        connection.readyRead.disconnect()
        content = json.dumps(content).encode()
        connection.write(f"HTTP/1.1 {status} {REASONS[status]}\r\nContent-Type: application/json\r\n"
                         f"Content-Length: {len(content)}\r\nConnection: close\r\n\r\n".encode() + content)
        connection.disconnectFromHost()
