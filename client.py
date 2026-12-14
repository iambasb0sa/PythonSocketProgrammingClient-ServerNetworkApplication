"""Interactive command-line TCP client.

The upload/download logic lives in upload_file_data() / download_file_data(),
which return structured results and accept optional progress callbacks.
The command-line helpers upload_file() / download_file() call them and print
exactly what they printed before; the GUI client reuses the same functions.
"""
import argparse
import socket
from pathlib import Path

from config import CHUNK_SIZE, DOWNLOADS_DIR, MAX_FILE_SIZE, PORT, SOCKET_TIMEOUT
from protocol import (
    recv_exact, recv_json, safe_file_path, send_file_bytes, send_json, sha256_file,
)


def connect_client(host, port, username, connect_timeout=None):
    """Open a TCP connection and log in. connect_timeout (optional) only
    shortens the wait for the initial connection; normal I/O still uses
    SOCKET_TIMEOUT."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(connect_timeout or SOCKET_TIMEOUT)
    try:
        sock.connect((host, port))
        sock.settimeout(SOCKET_TIMEOUT)
        send_json(sock, {"command": "LOGIN", "username": username})
        response = recv_json(sock)
    except BaseException:
        sock.close()
        raise
    if response.get("status") != "OK":
        sock.close()
        raise RuntimeError(response.get("message", "Login failed."))
    print(response.get("message", "Connected."))
    return sock


def format_response(response):
    """Return the human-readable text for a server response."""
    status = response.get("status", "UNKNOWN")
    if status == "OK" and "users" in response:
        return "Online users: " + (", ".join(response["users"]) or "None")
    if status == "OK" and "files" in response:
        return "Server files: " + (", ".join(response["files"]) or "No files available.")
    if status == "OK" and "output" in response:
        return f"[{response.get('command', 'COMMAND')} OUTPUT]\n{response['output']}"
    return f"{status}: {response.get('message', response)}"


def print_response(response):
    print(format_response(response))


def _result(ok, status, message, filename=None, sender=None, receiver=None, integrity=None, path=None):
    """Structured outcome of a file transfer (used by the CLI and the GUI)."""
    return {
        "ok": ok, "status": status, "message": message, "filename": filename,
        "sender_sha256": sender, "receiver_sha256": receiver,
        "integrity": integrity,          # "MATCH", "FAILED" or None
        "path": str(path) if path else None,
    }


def upload_file_data(sock, local_path, progress=None, stage=None):
    """Upload a file and return a result dict (see _result).

    progress(done, total) and stage(name) are optional callbacks for the GUI.
    stage names: "hashing", "uploading", "verifying".
    """
    path = Path(local_path).expanduser().resolve()
    if not path.is_file():
        return _result(False, "ERROR", "Local file does not exist.", filename=path.name)
    size = path.stat().st_size
    if size > MAX_FILE_SIZE:
        return _result(False, "ERROR", "File exceeds the configured size limit.", filename=path.name)
    if stage:
        stage("hashing")
    digest = sha256_file(path)
    send_json(sock, {
        "command": "UPLOAD", "filename": path.name,
        "size": size, "sha256": digest,
    })
    ready = recv_json(sock)
    if ready.get("status") != "READY":
        return _result(False, ready.get("status", "UNKNOWN"), ready.get("message", ready),
                       filename=path.name, sender=digest)
    if stage:
        stage("uploading")
    send_file_bytes(sock, path, progress=progress)
    if stage:
        stage("verifying")
    result = recv_json(sock)
    if result.get("status") == "FILE_OK":
        return _result(True, "FILE_OK", result.get("message", "Upload completed."),
                       filename=path.name, sender=digest, receiver=result.get("sha256"),
                       integrity="MATCH")
    failed = result.get("status") == "FILE_ERROR"
    return _result(False, result.get("status", "UNKNOWN"), result.get("message", result),
                   filename=path.name, sender=digest,
                   receiver=result.get("actual_sha256") if failed else None,
                   integrity="FAILED" if failed else None)


def upload_file(sock, local_path):
    result = upload_file_data(sock, local_path)
    if result["ok"]:
        print(f"UPLOAD SUCCESS: {result['filename']}")
        print(f"SHA-256 (sender):   {result['sender_sha256']}")
        print(f"SHA-256 (receiver): {result['receiver_sha256']}")
        print("Integrity: MATCH")
    else:
        print(f"{result['status']}: {result['message']}")
        if result["integrity"] == "FAILED":
            print("Integrity: FAILED")


def download_file_data(sock, filename, progress=None, stage=None):
    """Download a file into DOWNLOADS_DIR and return a result dict.

    stage names: "requesting", "downloading", "verifying".
    """
    if stage:
        stage("requesting")
    send_json(sock, {"command": "DOWNLOAD", "filename": filename})
    metadata = recv_json(sock)
    if metadata.get("status") != "FILE_META":
        return _result(False, metadata.get("status", "UNKNOWN"), metadata.get("message", metadata),
                       filename=filename)
    name, size, expected_hash = metadata.get("filename"), metadata.get("size"), metadata.get("sha256")
    if not isinstance(size, int) or size < 0 or size > MAX_FILE_SIZE:
        return _result(False, "ERROR", "Server sent invalid file metadata.", filename=filename)
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        target = safe_file_path(DOWNLOADS_DIR, name)
    except ValueError as exc:
        return _result(False, "ERROR", str(exc), filename=filename)
    temp_path = target.with_name(target.name + ".part")
    try:
        if stage:
            stage("downloading")
        with open(temp_path, "wb") as output:
            recv_exact(sock, size, destination=output, progress=progress)
        if stage:
            stage("verifying")
        actual_hash = sha256_file(temp_path)
        if actual_hash == str(expected_hash).lower():
            temp_path.replace(target)
            send_json(sock, {"command": "FILE_OK", "filename": name, "sha256": actual_hash})
            return _result(True, "FILE_OK", "Download completed; SHA-256 verified.",
                           filename=name, sender=expected_hash, receiver=actual_hash,
                           integrity="MATCH", path=target)
        temp_path.unlink(missing_ok=True)
        send_json(sock, {
            "command": "FILE_ERROR", "filename": name,
            "expected_sha256": expected_hash, "actual_sha256": actual_hash,
        })
        return _result(False, "FILE_ERROR", "SHA-256 mismatch; received file was discarded.",
                       filename=name, sender=expected_hash, receiver=actual_hash,
                       integrity="FAILED")
    finally:
        temp_path.unlink(missing_ok=True)


def download_file(sock, filename):
    result = download_file_data(sock, filename)
    if result["ok"]:
        print(f"DOWNLOAD SUCCESS: {result['path']}")
        print(f"SHA-256 (sender):   {result['sender_sha256']}")
        print(f"SHA-256 (receiver): {result['receiver_sha256']}")
        print("Integrity: MATCH")
    elif result["integrity"] == "FAILED":
        print("DOWNLOAD FAILED: SHA-256 mismatch; received file was discarded.")
        print(f"Expected: {result['sender_sha256']}\nActual:   {result['receiver_sha256']}")
    else:
        print(f"{result['status']}: {result['message']}")


def interactive_session(sock):
    print("\nCommands:")
    print("  users                 Show online users")
    print("  files                 List files on the server")
    print("  upload <path>         Upload a local file")
    print("  download <filename>   Download a server file")
    print("  run <command>         TIME | HOSTNAME | SERVER_INFO | LIST_FILES")
    print("  help                  Show this help")
    print("  logout                Disconnect cleanly\n")

    while True:
        try:
            raw = input("client> ").strip()
            if not raw:
                continue
            parts = raw.split(maxsplit=1)
            action = parts[0].lower()
            argument = parts[1] if len(parts) > 1 else ""

            if action == "help":
                print("users | files | upload <path> | download <filename> | run <safe-command> | logout")
            elif action == "users":
                send_json(sock, {"command": "USERS"})
                print_response(recv_json(sock))
            elif action == "files":
                send_json(sock, {"command": "LIST_FILES"})
                print_response(recv_json(sock))
            elif action == "upload":
                if not argument:
                    print("Usage: upload <local-path>")
                else:
                    upload_file(sock, argument.strip('"'))
            elif action == "download":
                if not argument:
                    print("Usage: download <server-filename>")
                else:
                    download_file(sock, argument.strip('"'))
            elif action == "run":
                if not argument:
                    print("Usage: run TIME|HOSTNAME|SERVER_INFO|LIST_FILES")
                else:
                    send_json(sock, {"command": "RUN", "name": argument})
                    print_response(recv_json(sock))
            elif action == "logout":
                send_json(sock, {"command": "LOGOUT"})
                print_response(recv_json(sock))
                break
            else:
                print("Unknown local command. Type help.")
        except (ConnectionError, OSError, TimeoutError) as exc:
            print(f"Connection error: {exc}")
            break


def main():
    parser = argparse.ArgumentParser(description="Connect to the TCP file/command server.")
    parser.add_argument("--host", required=True, help="Server IPv4 address, e.g. 192.168.1.10")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--username", help="Login username; prompted if omitted")
    args = parser.parse_args()
    username = args.username or input("Username: ").strip()
    if not username:
        parser.error("A non-empty username is required.")
    try:
        sock = connect_client(args.host, args.port, username)
        try:
            interactive_session(sock)
        finally:
            sock.close()
    except (OSError, RuntimeError) as exc:
        print(f"Could not connect/login: {exc}")


if __name__ == "__main__":
    main()
