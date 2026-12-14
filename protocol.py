"""Wire-protocol helpers.

Control messages are UTF-8 JSON objects terminated by a newline.
File data is sent as raw bytes immediately after a metadata message.
The metadata includes the exact byte count, so the receiver knows when
the binary section ends and the next JSON message may begin.
"""
import hashlib
import json
import os
import re
import socket
from typing import Any, Dict

from config import CHUNK_SIZE, ENCODING

_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,179}$")


class ProtocolError(Exception):
    """Raised when a peer sends malformed or incomplete protocol data."""


def send_json(sock: socket.socket, payload: Dict[str, Any]) -> None:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(ENCODING) + b"\n"
    sock.sendall(data)


def recv_json(sock: socket.socket) -> Dict[str, Any]:
    """Read one newline-terminated JSON object without consuming file bytes."""
    data = bytearray()
    while True:
        part = sock.recv(1)
        if not part:
            raise ConnectionError("The peer closed the connection.")
        if part == b"\n":
            break
        data.extend(part)
        if len(data) > 1024 * 1024:
            raise ProtocolError("Control message is too large.")
    try:
        value = json.loads(data.decode(ENCODING))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError(f"Invalid JSON control message: {exc}") from exc
    if not isinstance(value, dict):
        raise ProtocolError("A control message must be a JSON object.")
    return value


def recv_exact(sock: socket.socket, size: int, destination=None, progress=None) -> bytes:
    """Receive exactly size bytes; optionally stream them into a file.

    progress, if given, is called as progress(bytes_received, total_bytes)
    after every chunk (used by the GUI progress bar; the CLI leaves it None).
    """
    remaining = size
    collected = bytearray() if destination is None else None
    while remaining:
        chunk = sock.recv(min(CHUNK_SIZE, remaining))
        if not chunk:
            raise ConnectionError("Connection closed during file transfer.")
        if destination is None:
            collected.extend(chunk)
        else:
            destination.write(chunk)
        remaining -= len(chunk)
        if progress is not None:
            progress(size - remaining, size)
    return bytes(collected) if collected is not None else b""


def send_file_bytes(sock: socket.socket, path, progress=None) -> None:
    """Send a file in CHUNK_SIZE pieces.

    progress, if given, is called as progress(bytes_sent, total_bytes)
    after every chunk (used by the GUI progress bar; the CLI leaves it None).
    """
    total = os.path.getsize(path)
    sent = 0
    with open(path, "rb") as source:
        while True:
            chunk = source.read(CHUNK_SIZE)
            if not chunk:
                break
            sock.sendall(chunk)
            sent += len(chunk)
            if progress is not None:
                progress(sent, total)


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def valid_filename(name: str) -> bool:
    """Allow only a plain filename, never a path or traversal sequence."""
    return (
        isinstance(name, str)
        and bool(_SAFE_NAME.fullmatch(name))
        and name not in {".", ".."}
        and os.path.basename(name) == name
        and "/" not in name
        and "\\" not in name
    )


def safe_file_path(folder, name):
    if not valid_filename(name):
        raise ValueError("Invalid filename. Use letters, numbers, dots, spaces, underscores or hyphens.")
    return folder / name
