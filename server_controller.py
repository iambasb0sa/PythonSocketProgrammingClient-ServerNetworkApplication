"""Controller that runs the existing TCP server for the GUI.

The networking code in server.py is used unchanged: it runs in a background
thread and reports what happens through server.notify() events. Those events
are placed on a thread-safe queue. The Tkinter window calls drain() from its
own after() timer, so widgets are only ever touched by the GUI thread.
"""
import errno
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime

import server
from config import LOG_FILE, SERVER_FILES_DIR

STOPPED, STARTING, RUNNING, STOPPING, ERROR = "stopped", "starting", "running", "stopping", "error"


def detect_lan_ip():
    """Best-effort LAN IPv4 address of this computer (no packets are sent)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))
        return probe.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        probe.close()


def friendly_error(exc, host, port):
    """Turn a socket exception into a message a student can act on."""
    code = getattr(exc, "errno", None)
    if code in (errno.EADDRINUSE, 10048):
        return f"Port {port} is already in use. Stop the other server or choose a different port."
    if code in (errno.EACCES, 10013):
        return f"Permission denied for port {port}. Use a port above 1024 or run with administrator rights."
    if code in (errno.EADDRNOTAVAIL, 10049):
        return f"The address {host} does not belong to this computer. Use 0.0.0.0 to listen on every interface."
    if isinstance(exc, socket.gaierror):
        return f"'{host}' is not a valid IP address or host name."
    return f"The server could not start: {exc}"


def open_path(path):
    """Open a file or folder with the operating system's default application."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # noqa: S606 (local path chosen by this program)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return None
    except Exception as exc:  # noqa: BLE001
        return f"Could not open {path}: {exc}"


class ServerController:
    def __init__(self):
        self.events = queue.Queue()
        self.state = STOPPED
        self.error = None
        self.host = None
        self.port = None
        self.lan_ip = None
        self.started_at = None
        self.clients = {}      # username -> {"ip", "port", "status", "since"}
        self.stats = {"uploads": 0, "downloads": 0, "commands": 0, "rejected": 0, "issues": 0}
        self._thread = None

    # ----------------------------------------------------------- control ----
    def start(self, host, port):
        """Start the real TCP server in a background thread."""
        if self.state in (STARTING, RUNNING, STOPPING):
            return False
        if self._thread is not None and self._thread.is_alive():
            return False
        self.state, self.error = STARTING, None
        self.host, self.port = host, port
        self.clients.clear()
        self.stats.update(uploads=0, downloads=0, commands=0, rejected=0, issues=0)
        server.event_listener = self.events.put
        self._thread = threading.Thread(
            target=self._run, args=(host, port), name="TCP-Server-Main", daemon=True)
        self._thread.start()
        return True

    def _run(self, host, port):
        try:
            server.start_server(host, port)
        except Exception as exc:  # noqa: BLE001 - reported to the GUI
            self.events.put({"type": "error", "message": friendly_error(exc, host, port)})
        finally:
            self.events.put({"type": "stopped", "time": time.time()})

    def stop(self):
        """Stop accepting clients and disconnect everyone."""
        if self.state in (RUNNING, STARTING):
            self.state = STOPPING
            server.stop_server()

    def is_active(self):
        return self.state in (STARTING, RUNNING, STOPPING)

    # ------------------------------------------------------------ events ----
    def drain(self, limit=500):
        """Collect pending events (GUI thread only) and update the model."""
        batch = []
        while len(batch) < limit:
            try:
                batch.append(self.events.get_nowait())
            except queue.Empty:
                break
        for event in batch:
            self._apply(event)
        return batch

    def _apply(self, event):
        kind = event["type"]
        if kind == "started":
            self.state = RUNNING
            self.started_at = event.get("time", time.time())
            self.lan_ip = detect_lan_ip()
        elif kind == "error":
            self.state, self.error = ERROR, event["message"]
        elif kind == "stopped":
            if self.state != ERROR:
                self.state = STOPPED
            self.started_at = None
            self.clients.clear()
        elif kind == "login":
            self.clients[event["username"]] = {
                "ip": event["ip"], "port": event["port"],
                "status": "Online", "since": event.get("time", time.time()),
            }
        elif kind == "logout":
            self.clients.pop(event["username"], None)
        elif kind == "transfer":
            row = self.clients.get(event["username"])
            verb = "Uploading" if event["kind"] == "upload" else "Downloading"
            if event["state"] == "start":
                if row:
                    row["status"] = f"{verb} {event['filename']}"
            else:
                if row:
                    row["status"] = "Online"
                if event["state"] == "ok":
                    self.stats["uploads" if event["kind"] == "upload" else "downloads"] += 1
        elif kind == "command":
            self.stats["commands"] += 1
            if not event["ok"]:
                self.stats["rejected"] += 1
        elif kind == "log":
            if event["level"] in ("WARNING", "ERROR", "CRITICAL"):
                self.stats["issues"] += 1

    # ------------------------------------------------------------- files ----
    @staticmethod
    def list_files():
        """Return [(name, size_bytes, modified_datetime)] for server_files/."""
        rows = []
        for path in sorted(SERVER_FILES_DIR.iterdir(), key=lambda p: p.name.lower()):
            if path.is_file() and not path.name.endswith(".part"):
                info = path.stat()
                rows.append((path.name, info.st_size, datetime.fromtimestamp(info.st_mtime)))
        return rows

    @staticmethod
    def files_dir():
        return SERVER_FILES_DIR

    @staticmethod
    def log_file():
        return LOG_FILE
