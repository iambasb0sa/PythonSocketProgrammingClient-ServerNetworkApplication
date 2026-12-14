"""Controller that drives the existing TCP client for the GUI.

All socket I/O happens in background threads and reuses client.py and
protocol.py (connect_client, upload_file_data, download_file_data, send_json,
recv_json). Results are posted to a thread-safe queue; the Tkinter window
reads them with drain() from an after() timer, so worker threads never touch
widgets.

Why a heartbeat? The server drops a connection that sends nothing for
SOCKET_TIMEOUT (30 s). While the user is just looking at the GUI the
controller therefore sends the normal USERS and LIST_FILES requests every few seconds. This
keeps the session alive, refreshes the online-user and server-file lists and
lets the client notice quickly when the server has gone away.
"""
import queue
import socket
import threading
import time

import client
from config import DOWNLOADS_DIR, SOCKET_TIMEOUT
from protocol import ProtocolError, recv_json, send_json, valid_filename

DISCONNECTED, CONNECTING, CONNECTED = "disconnected", "connecting", "connected"
SAFE_COMMANDS = ("TIME", "HOSTNAME", "SERVER_INFO", "LIST_FILES")
HEARTBEAT_SECONDS = 2.0
CONNECT_TIMEOUT = 8.0


def friendly_connect_error(exc, host, port):
    if isinstance(exc, ConnectionRefusedError):
        return (f"Connection refused by {host}:{port}. Check that the server is running "
                "and that the IP address and port are correct.")
    if isinstance(exc, socket.gaierror):
        return f"'{host}' is not a valid IP address or host name."
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return (f"Timed out while contacting {host}:{port}. Check the IP address, "
                "the network connection and the server computer's firewall.")
    return f"Could not connect to {host}:{port}: {exc}"


class ClientController:
    def __init__(self):
        self.events = queue.Queue()
        self.state = DISCONNECTED
        self.username = None
        self.host = None
        self.port = None
        self.busy = False
        self._sock = None
        self._tasks = queue.Queue()
        self._pending = 0
        self._lock = threading.Lock()
        self._worker = None
        self._closing = False

    # ------------------------------------------------------------ public ----
    def connect(self, host, port, username):
        """Connect and log in (background thread). Returns False if refused locally."""
        host, username = host.strip(), username.strip()
        if self.state != DISCONNECTED:
            return False
        if not host:
            self._post("connect_failed", message="Enter the server IP address.")
            return False
        if not username or len(username) > 24 or any(ch in username for ch in "\r\n|"):
            self._post("connect_failed", message="Username must contain 1-24 valid characters (no | or line breaks).")
            return False
        self.state, self.host, self.port, self.username = CONNECTING, host, port, username
        self._closing = False
        self._post("state", state=CONNECTING)
        threading.Thread(target=self._connect_thread, args=(host, port, username),
                         name="Client-Connect", daemon=True).start()
        return True

    def refresh_users(self):
        return self._submit(("users",))

    def refresh_files(self):
        return self._submit(("files",))

    def run_command(self, name):
        """Send RUN <name>. The GUI only offers the four approved commands plus one
        fixed unsupported name used to demonstrate that the server rejects it."""
        return self._submit(("run", name))

    def send_public_message(self, text):
        return self._submit(("msg", text))

    def send_private_message(self, target, text):
        return self._submit(("private", target, text))

    def refresh_messages(self):
        return self._submit(("messages",))

    def request_help(self):
        return self._submit(("help",))

    def upload(self, local_path):
        return self._submit(("upload", local_path))

    def download(self, filename):
        return self._submit(("download", filename))

    def logout(self):
        """Clean LOGOUT. Queued behind any running transfer."""
        if self.state != CONNECTED:
            return False
        self._tasks.put(("logout",))
        self._post("state", state="disconnecting")
        return True

    def close_now(self):
        """Best-effort immediate shutdown (used when the window is closed)."""
        self._closing = True
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                if not self.busy:
                    sock.settimeout(1.0)
                    send_json(sock, {"command": "LOGOUT"})
            except (OSError, ProtocolError):
                pass
            try:
                sock.close()
            except OSError:
                pass
        self._tasks.put(("stop",))
        self.state = DISCONNECTED

    def drain(self, limit=300):
        """Collect pending events (GUI thread only). Progress events are coalesced."""
        batch, last_progress = [], None
        while len(batch) < limit:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event["type"] == "progress":
                last_progress = event
                continue
            if last_progress is not None:
                batch.append(last_progress)
                last_progress = None
            batch.append(event)
        if last_progress is not None:
            batch.append(last_progress)
        return batch

    # ----------------------------------------------------------- internals ----
    def _post(self, kind, **data):
        self.events.put({"type": kind, **data})

    def _submit(self, task):
        with self._lock:
            if self.state != CONNECTED or self._pending:
                return False
            self._pending += 1
            self.busy = True
        self._post("busy", busy=True)
        self._tasks.put(task)
        return True

    def _task_done(self):
        with self._lock:
            self._pending = max(0, self._pending - 1)
            idle = self._pending == 0
            if idle:
                self.busy = False
        if idle:
            self._post("busy", busy=False)

    def _connect_thread(self, host, port, username):
        try:
            sock = client.connect_client(host, port, username, connect_timeout=CONNECT_TIMEOUT)
        except RuntimeError as exc:                    # server rejected the login
            self._fail_connect(str(exc), rejected=True)
            return
        except (OSError, ProtocolError) as exc:
            self._fail_connect(friendly_connect_error(exc, host, port))
            return
        if self._closing:
            sock.close()
            self.state = DISCONNECTED
            return
        self._sock = sock
        self.state = CONNECTED
        self._post("connected", username=username, host=host, port=port)
        self._worker = threading.Thread(target=self._worker_loop, name="Client-Worker", daemon=True)
        self._worker.start()
        self.refresh_users()

    def _fail_connect(self, message, rejected=False):
        self.state = DISCONNECTED
        self._post("connect_failed", message=message, rejected=rejected)
        self._post("state", state=DISCONNECTED)

    def _worker_loop(self):
        while True:
            try:
                task = self._tasks.get(timeout=HEARTBEAT_SECONDS)
            except queue.Empty:
                task = ("heartbeat",)
            if task[0] == "stop" or self._sock is None:
                return
            try:
                if self._execute(task) == "closed":
                    return
            except (ConnectionError, ProtocolError, OSError) as exc:  # includes timeouts
                self._connection_lost(exc)
                return
            finally:
                if task[0] not in ("heartbeat", "logout"):
                    self._task_done()

    def _connection_lost(self, exc):
        if self._closing:
            return
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        self.state = DISCONNECTED
        with self._lock:
            self._pending, self.busy = 0, False
        self._post("busy", busy=False)
        self._post("disconnected", clean=False,
                   reason=f"Connection to the server was lost ({exc}).")

    # ---- one request at a time, all on the worker thread -------------------
    def _execute(self, task):
        sock, kind = self._sock, task[0]
        if kind in ("users", "heartbeat"):
            silent = kind == "heartbeat"
            send_json(sock, {"command": "USERS"})
            response = recv_json(sock)
            if response.get("status") == "OK":
                self._post("users", users=response.get("users", []), silent=silent)
            else:
                self._post("error", message=client.format_response(response))
            if silent:      # keep the file list and chat inbox current too
                self._request_files(sock, silent=True)
                self._request_messages(sock, silent=True)
        elif kind == "files":
            self._request_files(sock, silent=False)
        elif kind == "messages":
            self._request_messages(sock, silent=False)
        elif kind == "help":
            send_json(sock, {"command": "HELP"})
            response = recv_json(sock)
            if response.get("status") == "OK":
                self._post("command_result", name="HELP", ok=True, output=client.format_response(response))
            else:
                self._post("command_result", name="HELP", ok=False,
                           output=str(response.get("message", response)))
        elif kind == "msg":
            send_json(sock, {"command": "MSG", "text": task[1]})
            response = recv_json(sock)
            if response.get("status") == "OK":
                self._post("chat_sent", entry=response.get("entry"), message=response.get("message", ""))
                self._request_messages(sock, silent=True)
            else:
                self._post("chat_error", message=str(response.get("message", response)))
        elif kind == "private":
            send_json(sock, {"command": "PRIVATE", "to": task[1], "text": task[2]})
            response = recv_json(sock)
            if response.get("status") == "OK":
                self._post("chat_sent", entry=response.get("entry"), message=response.get("message", ""))
                self._request_messages(sock, silent=True)
            else:
                self._post("chat_error", message=str(response.get("message", response)))
        elif kind == "run":
            name = task[1]
            send_json(sock, {"command": "RUN", "name": name})
            response = recv_json(sock)
            if response.get("status") == "OK" and "output" in response:
                self._post("command_result", name=name, ok=True, output=response["output"])
            else:
                self._post("command_result", name=name, ok=False,
                           output=str(response.get("message", response)))
        elif kind == "upload":
            self._do_upload(sock, task[1])
        elif kind == "download":
            self._do_download(sock, task[1])
        elif kind == "logout":
            return self._do_logout(sock)
        return None

    def _request_files(self, sock, silent):
        send_json(sock, {"command": "LIST_FILES"})
        response = recv_json(sock)
        if response.get("status") == "OK":
            self._post("files", files=response.get("files", []), silent=silent)
        else:
            self._post("error", message=client.format_response(response))

    def _request_messages(self, sock, silent):
        send_json(sock, {"command": "MESSAGES"})
        response = recv_json(sock)
        if response.get("status") == "OK":
            items = response.get("messages", [])
            if items or not silent:
                self._post("messages", messages=items, silent=silent)
        elif not silent:
            self._post("error", message=client.format_response(response))

    def _make_progress(self, direction):
        last = [0.0]

        def progress(done, total):
            now = time.monotonic()
            if done >= total or now - last[0] >= 0.05:      # at most ~20 updates / second
                last[0] = now
                self._post("progress", direction=direction, done=done, total=total)
        return progress

    def _do_upload(self, sock, path):
        stage = lambda name: self._post("stage", direction="upload", stage=name)  # noqa: E731
        result = client.upload_file_data(sock, path, progress=self._make_progress("upload"), stage=stage)
        self._post("transfer_done", direction="upload", result=result)
        if result["ok"]:                                    # show the new file in the list
            self._request_files(sock, silent=True)

    def _do_download(self, sock, filename):
        stage = lambda name: self._post("stage", direction="download", stage=name)  # noqa: E731
        result = client.download_file_data(
            sock, filename, progress=self._make_progress("download"), stage=stage)
        self._post("transfer_done", direction="download", result=result)

    def _do_logout(self, sock):
        try:
            send_json(sock, {"command": "LOGOUT"})
            recv_json(sock)
        except (ConnectionError, ProtocolError, OSError):
            pass
        self._sock = None
        try:
            sock.close()
        except OSError:
            pass
        self.state = DISCONNECTED
        self._post("disconnected", clean=True, reason="You logged out.")
        return "closed"


def precheck_remote_name(name):
    """Same filename rule the server applies (protocol.valid_filename)."""
    return valid_filename(name)


__all__ = ["ClientController", "SAFE_COMMANDS", "DOWNLOADS_DIR", "SOCKET_TIMEOUT",
           "DISCONNECTED", "CONNECTING", "CONNECTED", "precheck_remote_name"]
