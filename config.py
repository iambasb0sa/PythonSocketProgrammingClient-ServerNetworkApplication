"""Shared configuration for the TCP client/server application."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HOST = "0.0.0.0"          # Listen on all network interfaces.
PORT = 5001
ENCODING = "utf-8"
CHUNK_SIZE = 64 * 1024    # 64 KiB transfer chunks.
MAX_FILE_SIZE = 1024 * 1024 * 1024  # 1 GiB safety limit.

SERVER_FILES_DIR = BASE_DIR / "server_files"
DOWNLOADS_DIR = BASE_DIR / "downloads"
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "server.log"

SOCKET_TIMEOUT = 30
BACKLOG = 20

for folder in (SERVER_FILES_DIR, DOWNLOADS_DIR, LOG_DIR):
    folder.mkdir(parents=True, exist_ok=True)
