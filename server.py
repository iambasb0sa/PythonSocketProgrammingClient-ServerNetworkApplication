"""Concurrent TCP server for the Communication Technology final project."""
import logging
import os
import platform
import socket
import threading
import time
import uuid
from collections import deque
from datetime import datetime
from pathlib import Path

from config import (
    BACKLOG, CHUNK_SIZE, HOST, LOG_FILE, MAX_FILE_SIZE, PORT,
    SERVER_FILES_DIR, SOCKET_TIMEOUT,
)
from protocol import (
    ProtocolError, recv_exact, recv_json, safe_file_path, send_file_bytes,
    send_json, sha256_file,
)

ALLOWED_COMMANDS = ("TIME", "HOSTNAME", "SERVER_INFO", "LIST_FILES")
PROTOCOL_COMMANDS = (
    "LOGIN", "USERS", "LIST_FILES", "UPLOAD", "DOWNLOAD",
    "RUN", "MSG", "PRIVATE", "MESSAGES", "HELP", "LOGOUT",
)
MAX_CHAT_LENGTH = 1000

active_users = set()
user_inboxes = {}             # username -> deque of queued chat/info dicts
users_lock = threading.Lock()
shutdown_event = threading.Event()

# ---------------------------------------------------------------------------
# Optional hooks used by the GUI (server_controller.py). The command-line
# server (python server.py) never sets a listener, so its behaviour is unchanged.
# ---------------------------------------------------------------------------
listen_host = HOST            # actual bind address of the running server
listen_port = PORT            # actual port of the running server
event_listener = None         # callable(dict) or None
client_sockets = set()        # open client connections (closed by stop_server)
sockets_lock = threading.Lock()


def notify(event_type, **data):
    """Send an event dict to the GUI listener, if one is registered."""
    listener = event_listener
    if listener is None:
        return
    try:
        listener({"type": event_type, "time": time.time(), **data})
    except Exception:
        pass  # a GUI problem must never break the networking code


class _EventLogHandler(logging.Handler):
    """Forward every log record to the GUI so its live log mirrors server.log."""

    def emit(self, record):
        notify("log", level=record.levelname, message=record.getMessage(),
               thread=record.threadName, created=record.created)


def stop_server():
    """Ask the server to stop and close every client connection."""
    shutdown_event.set()
    with sockets_lock:
        sockets = list(client_sockets)
    for sock in sockets:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def configure_logging():
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(LOG_FILE),
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(threadName)s | %(message)s",
        encoding="utf-8",
        force=True,
    )
    logging.getLogger().addHandler(_EventLogHandler())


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


def online_users():
    with users_lock:
        return sorted(active_users)


def _broadcast_chat(entry, exclude=None):
    with users_lock:
        for name, inbox in user_inboxes.items():
            if name != exclude:
                inbox.append(entry)


def command_output(command: str) -> str:
    """Execute only the predefined, safe command allow-list."""
    command = command.upper().strip()
    if command == "TIME":
        return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    if command == "HOSTNAME":
        return socket.gethostname()
    if command == "SERVER_INFO":
        return (
            f"Hostname: {socket.gethostname()}\n"
            f"Operating system: {platform.platform()}\n"
            f"Python: {platform.python_version()}\n"
            f"Listening port: {listen_port}"
        )
    if command == "LIST_FILES":
        names = sorted(p.name for p in SERVER_FILES_DIR.iterdir() if p.is_file())
        return "\n".join(names) if names else "No files are currently available."
    raise ValueError(f"Unsupported command. Allowed commands: {', '.join(ALLOWED_COMMANDS)}.")


def handle_client(conn: socket.socket, address):
    username = None
    conn.settimeout(SOCKET_TIMEOUT)
    logging.info("Connection established from %s:%s", *address)
    with sockets_lock:
        client_sockets.add(conn)
    try:
        if shutdown_event.is_set():      # stop requested while this client was connecting
            return
        # Every connection must begin with LOGIN.
        login = recv_json(conn)
        if login.get("command") != "LOGIN":
            send_json(conn, {"status": "ERROR", "message": "Please log in first."})
            return
        candidate = str(login.get("username", "")).strip()
        if not candidate or len(candidate) > 24 or any(ch in candidate for ch in "\r\n|"):
            send_json(conn, {"status": "ERROR", "message": "Username must contain 1-24 valid characters."})
            return

        with users_lock:
            if candidate.casefold() in {u.casefold() for u in active_users}:
                send_json(conn, {"status": "ERROR", "message": "That username is already online. Choose another one."})
                return
            active_users.add(candidate)
            user_inboxes[candidate] = deque(maxlen=200)
            username = candidate

        send_json(conn, {"status": "OK", "message": f"Welcome, {username}."})
        _broadcast_chat(
            {"kind": "info", "from": "SERVER", "text": f"{username} joined.", "time": time.strftime("%H:%M:%S")},
            exclude=username,
        )
        logging.info("LOGIN | user=%s | address=%s:%s", username, *address)
        notify("login", username=username, ip=address[0], port=address[1])

        while True:
            conn.settimeout(600) 
            request = recv_json(conn)
            conn.settimeout(SOCKET_TIMEOUT)
            command = str(request.get("command", "")).upper().strip()

            if command == "USERS":
                send_json(conn, {"status": "OK", "users": online_users()})

            elif command == "LIST_FILES":
                names = sorted(p.name for p in SERVER_FILES_DIR.iterdir() if p.is_file())
                send_json(conn, {"status": "OK", "files": names})

            elif command == "RUN":
                requested = str(request.get("name", ""))
                try:
                    output = command_output(requested)
                    logging.info("RUN | user=%s | command=%s", username, requested)
                    notify("command", username=username, command=requested.upper(), ok=True)
                    send_json(conn, {"status": "OK", "command": requested.upper(), "output": output})
                except ValueError as exc:
                    logging.warning("REJECTED_COMMAND | user=%s | command=%s", username, requested)
                    notify("command", username=username, command=requested.upper(), ok=False)
                    send_json(conn, {"status": "ERROR", "message": str(exc)})

            elif command == "UPLOAD":
                name = request.get("filename")
                size = request.get("size")
                expected_hash = request.get("sha256")
                try:
                    target = safe_file_path(SERVER_FILES_DIR, name)
                    if not isinstance(size, int) or isinstance(size, bool) or size < 0 or size > MAX_FILE_SIZE:
                        raise ValueError("Invalid file size or file exceeds the configured size limit.")
                    if (
                        not isinstance(expected_hash, str)
                        or len(expected_hash) != 64
                        or any(ch not in "0123456789abcdefABCDEF" for ch in expected_hash)
                    ):
                        raise ValueError("Invalid SHA-256 metadata.")
                    send_json(conn, {"status": "READY", "message": "Send file bytes now."})
                    notify("transfer", username=username, kind="upload", filename=name, state="start")
                    temp_path = target.with_name(f"{target.name}.{uuid.uuid4().hex}.part")
                    try:
                        with open(temp_path, "wb") as output:
                            recv_exact(conn, size, destination=output)
                        actual_hash = sha256_file(temp_path)
                        if actual_hash != expected_hash.lower():
                            temp_path.unlink(missing_ok=True)
                            logging.error("UPLOAD_INTEGRITY_ERROR | user=%s | file=%s", username, name)
                            notify("transfer", username=username, kind="upload", filename=name, state="failed")
                            send_json(conn, {
                                "status": "FILE_ERROR", "filename": name,
                                "message": "SHA-256 mismatch. The uploaded file was rejected.",
                                "expected_sha256": expected_hash, "actual_sha256": actual_hash,
                            })
                        else:
                            temp_path.replace(target)
                            logging.info("UPLOAD_OK | user=%s | file=%s | size=%s | sha256=%s",
                                         username, name, size, actual_hash)
                            notify("transfer", username=username, kind="upload", filename=name, state="ok")
                            send_json(conn, {
                                "status": "FILE_OK", "filename": name,
                                "message": "Upload completed; SHA-256 verified.",
                                "sha256": actual_hash,
                            })
                    finally:
                        temp_path.unlink(missing_ok=True)
                except (ValueError, OSError) as exc:
                    logging.warning("UPLOAD_ERROR | user=%s | file=%s | reason=%s", username, name, exc)
                    send_json(conn, {"status": "ERROR", "message": str(exc)})

            elif command == "DOWNLOAD":
                name = request.get("filename")
                try:
                    path = safe_file_path(SERVER_FILES_DIR, name)
                    if not path.is_file():
                        logging.warning("DOWNLOAD_NOT_FOUND | user=%s | file=%s", username, name)
                        send_json(conn, {"status": "ERROR", "message": f"File not found: {name}"})
                        continue
                    size = path.stat().st_size
                    digest = sha256_file(path)
                    send_json(conn, {
                        "status": "FILE_META", "filename": path.name,
                        "size": size, "sha256": digest,
                    })
                    notify("transfer", username=username, kind="download", filename=path.name, state="start")
                    send_file_bytes(conn, path)
                    # The receiving client confirms its independently calculated hash.
                    confirmation = recv_json(conn)
                    if confirmation.get("command") == "FILE_OK" and confirmation.get("sha256") == digest:
                        logging.info("DOWNLOAD_OK | user=%s | file=%s | sha256=%s",
                                     username, name, digest)
                        notify("transfer", username=username, kind="download", filename=path.name, state="ok")
                    else:
                        logging.error("DOWNLOAD_INTEGRITY_ERROR | user=%s | file=%s | client_report=%s",
                                      username, name, confirmation)
                        notify("transfer", username=username, kind="download", filename=path.name, state="failed")
                except (ValueError, OSError) as exc:
                    logging.warning("DOWNLOAD_ERROR | user=%s | file=%s | reason=%s", username, name, exc)
                    send_json(conn, {"status": "ERROR", "message": str(exc)})

            elif command == "MSG":
                text = request.get("text")
                if not isinstance(text, str) or not text.strip():
                    send_json(conn, {"status": "ERROR", "message": "Message text cannot be empty."})
                    continue
                clean_text = text.strip()
                if len(clean_text) > MAX_CHAT_LENGTH:
                    send_json(conn, {"status": "ERROR", "message": f"Message exceeds {MAX_CHAT_LENGTH} characters."})
                    continue
                entry = {
                    "kind": "public", "from": username,
                    "text": clean_text, "time": time.strftime("%H:%M:%S"),
                }
                _broadcast_chat(entry, exclude=username)
                logging.info("MSG | from=%s | length=%d", username, len(clean_text))
                notify("chat", kind="public", sender=username)
                send_json(conn, {"status": "OK", "message": "Public message sent.", "entry": entry})

            elif command == "PRIVATE":
                target_raw = str(request.get("to", "")).strip()
                text = request.get("text")
                if not target_raw:
                    send_json(conn, {"status": "ERROR", "message": "Target username cannot be empty."})
                    continue
                if not isinstance(text, str) or not text.strip():
                    send_json(conn, {"status": "ERROR", "message": "Private message text cannot be empty."})
                    continue
                clean_text = text.strip()
                if len(clean_text) > MAX_CHAT_LENGTH:
                    send_json(conn, {"status": "ERROR", "message": f"Message exceeds {MAX_CHAT_LENGTH} characters."})
                    continue
                with users_lock:
                    target_name = next((u for u in active_users if u.casefold() == target_raw.casefold()), None)
                    if target_name is not None:
                        entry = {
                            "kind": "private", "from": username, "to": target_name,
                            "text": clean_text, "time": time.strftime("%H:%M:%S"),
                        }
                        target_inbox = user_inboxes.get(target_name)
                        if target_inbox is not None and target_name != username:
                            target_inbox.append(entry)
                if target_name is None:
                    logging.warning("PRIVATE_USER_NOT_FOUND | from=%s | to=%s", username, target_raw)
                    send_json(conn, {"status": "ERROR", "message": f"User not found: {target_raw}"})
                    continue
                logging.info("PRIVATE | from=%s | to=%s | length=%d", username, target_name, len(clean_text))
                notify("chat", kind="private", sender=username, target=target_name)
                send_json(conn, {"status": "OK", "message": f"Private message sent to {target_name}.", "entry": entry})

            elif command == "MESSAGES":
                with users_lock:
                    inbox = user_inboxes.get(username)
                    items = list(inbox) if inbox is not None else []
                    if inbox is not None:
                        inbox.clear()
                send_json(conn, {"status": "OK", "messages": items})

            elif command == "HELP":
                send_json(conn, {
                    "status": "OK",
                    "commands": list(PROTOCOL_COMMANDS),
                    "allowed_run": list(ALLOWED_COMMANDS),
                    "message": "Available protocol commands.",
                })

            elif command == "LOGOUT":
                send_json(conn, {"status": "OK", "message": "Logged out successfully."})
                break

            else:
                send_json(conn, {"status": "ERROR", "message": "Unknown request. Check the command list."})
                logging.warning("INVALID_REQUEST | user=%s | request=%s", username, request)

    except (ConnectionError, socket.timeout) as exc:
        logging.info("Connection ended | user=%s | reason=%s", username, exc)
    except ProtocolError as exc:
        logging.warning("PROTOCOL_ERROR | user=%s | error=%s", username, exc)
        try:
            send_json(conn, {"status": "ERROR", "message": str(exc)})
        except OSError:
            pass
    except OSError as exc:
        if shutdown_event.is_set():
            logging.info("Connection closed by server shutdown | user=%s", username)
        else:
            logging.exception("SOCKET_ERROR | user=%s | error=%s", username, exc)
    finally:
        with sockets_lock:
            client_sockets.discard(conn)
        if username is not None:
            with users_lock:
                active_users.discard(username)
                user_inboxes.pop(username, None)
                left_entry = {
                    "kind": "info", "from": "SERVER",
                    "text": f"{username} left.", "time": time.strftime("%H:%M:%S"),
                }
                for inbox in user_inboxes.values():
                    inbox.append(left_entry)
            logging.info("LOGOUT/DISCONNECT | user=%s", username)
            notify("logout", username=username)
        try:
            conn.close()
        except OSError:
            pass


def start_server(host=None, port=None):
    """Run the server until stopped. host/port default to config.py (CLI use);
    the GUI passes the values typed by the user."""
    global listen_host, listen_port
    listen_host = HOST if host is None else host
    listen_port = PORT if port is None else port
    shutdown_event.clear()               # allows stop + start again in one process
    configure_logging()
    SERVER_FILES_DIR.mkdir(parents=True, exist_ok=True)
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        # On Windows, SO_REUSEADDR allows two servers to bind the same port;
        # SO_EXCLUSIVEADDRUSE prevents port hijacking and reports conflicts cleanly.
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server_socket.bind((listen_host, listen_port))
        server_socket.listen(BACKLOG)
        server_socket.settimeout(1.0)
        display_ip = detect_lan_ip()
        print("=" * 58)
        print(" TCP FILE & COMMAND SERVER")
        print(f" Listening on: {listen_host}:{listen_port}")
        print(f" Detected LAN address (verify with ipconfig/ifconfig): {display_ip}")
        print(f" Shared files: {SERVER_FILES_DIR}")
        print(f" Log file: {LOG_FILE}")
        print(" Press Ctrl+C to stop the server.")
        print("=" * 58)
        logging.info("SERVER_STARTED | host=%s | port=%s", listen_host, listen_port)
        notify("started", host=listen_host, port=listen_port, ip=display_ip)
        while not shutdown_event.is_set():
            try:
                conn, address = server_socket.accept()
            except socket.timeout:
                continue
            thread = threading.Thread(
                target=handle_client, args=(conn, address),
                name=f"Client-{address[0]}-{address[1]}", daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\nStopping server...")
    except OSError as exc:
        logging.error("SERVER_ERROR | host=%s | port=%s | error=%s", listen_host, listen_port, exc)
        raise
    finally:
        shutdown_event.set()
        server_socket.close()
        logging.info("SERVER_STOPPED")
        print("Server stopped.")


if __name__ == "__main__":
    start_server()
