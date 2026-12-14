PYTHON TCP CLIENT-SERVER NETWORK APPLICATION (WITH GRAPHICAL INTERFACE)
=======================================================================

1. PROJECT OVERVIEW
-------------------
This project implements a TCP server and clients using Python's built-in
socket library. It supports concurrent clients (one thread per client),
username login, online-user listing, file listing, chunked file upload and
download, SHA-256 integrity verification, a safe server-command allow-list
and server logging.

It can be used in two ways that talk to the SAME real server and protocol:

  * Graphical interface (Tkinter/ttk):  python gui.py
  * Original command line:              python server.py / python client.py

No third-party Python packages are required (see requirements note below).
Python 3.9 or newer is recommended. Tkinter ships with Python on Windows and
macOS. On Debian/Ubuntu Linux install it once with:  sudo apt install python3-tk

2. PROJECT STRUCTURE
--------------------
TCP_Client_Server_Project/
|-- gui.py                 GUI entry point and launcher window       (NEW)
|-- gui_server.py          Server dashboard window                   (NEW)
|-- gui_client.py          Client window                             (NEW)
|-- gui_components.py      Shared theme and widgets                  (NEW)
|-- server_controller.py   Runs server.py in a background thread     (NEW)
|-- client_controller.py   Runs client sockets in a worker thread    (NEW)
|-- server.py              TCP server, client threads, handlers      (small additions)
|-- client.py              Command-line client + reusable functions  (refactored, same output)
|-- protocol.py            JSON control messages, byte transfer, hashing (optional progress callbacks)
|-- config.py              Shared network and folder settings        (unchanged)
|-- server_files/          Files available for clients to download
|-- downloads/             Files downloaded by clients
|-- logs/server.log        Server activity and error log
|-- tests/                 Automated tests (test_backend.py, test_gui.py)
|-- README.txt             This file
|-- GUI_DEMO_GUIDE.txt     Step-by-step demonstration for the instructor (NEW)
`-- DEMO_CHECKLIST.txt     Original command-line demonstration checklist

3. LAUNCH THE GUI
-----------------
Open a terminal in the project folder and run one of:

    python gui.py              Launcher: choose Server dashboard or Client
    python gui.py server       Open the Server dashboard directly
    python gui.py client       Open a Client window directly
    python gui.py demo         Server dashboard + three clients (Alice, Bob, Charlie)

(On some systems the command is python3 instead of python.)
You can run several copies of "python gui.py client" - in separate terminals
or on different computers - or open more client windows from the launcher.

4. START THE SERVER (GUI)
-------------------------
1. Open the Server dashboard.
2. Host / IP address: keep 0.0.0.0 to accept clients from every network
   interface, or type one specific IPv4 address of this computer.
3. Port: default 5001 (from config.py). Any whole number 1-65535 works.
   Ports below 1024 may need administrator rights.
4. Click "Start server". The status changes Stopped -> Running and the large
   address line shows exactly what clients must type, for example 192.168.1.10:5001.
   "Copy" puts it on the clipboard.
5. "Stop server" stops accepting clients and disconnects everyone.
   If something goes wrong (for example the port is already in use) the status
   turns to Error and a red banner explains how to fix it.

The dashboard also shows connected clients (username, IP, status incl.
"Uploading x"/"Downloading x"), statistics (connected clients, command
requests, successful uploads, successful downloads), the files in
server_files/ (Refresh, Open folder) and a live log that mirrors logs/server.log
(warnings in amber, errors in red; "Open log file" opens the file).

The server runs in a background thread; networking threads never touch the
GUI directly - they put events on a queue that the GUI reads with after().

5. CONNECT CLIENTS (GUI)
------------------------
1. Open a Client window.
2. Server IP address: 127.0.0.1 if the client and server are on the same
   computer; otherwise the IPv4 address shown by the server dashboard.
3. Port: the same port as the server. Username: 1-24 characters.
4. Click "Connect" (or press Enter in the username box).
   Logging in with a name that is already online (upper/lower case ignored) is
   rejected with the message "That username is already online."
5. "Online users" lists everyone connected (you are highlighted) and refreshes
   automatically every few seconds; "Refresh" updates it immediately.
6. "Disconnect" or "Logout" end the session cleanly.

While a client window sits idle it quietly sends the normal USERS and
LIST_FILES requests every 5 seconds. This keeps the session alive (the server
closes connections that are silent for 30 seconds, see config.py SOCKET_TIMEOUT),
keeps the lists current and lets the window notice quickly if the server dies
("Connection to the server was lost").

6. FILE SHARING (GUI)
---------------------
Upload: click "Browse ...", choose a file (or type/paste a path), click
"Upload". The bar shows progress; the status line shows each stage
(calculating SHA-256, uploading, waiting for the server to verify).
The file is stored in server_files/ on the server computer.

Download: the list shows the server's files ("Refresh list" updates it).
Select a file (or type its name in the box under the list) and click
"Download". Files are saved in the downloads/ folder next to the program
("Open downloads folder" opens it).

While a transfer runs, the other buttons of that window are disabled; the
window itself stays responsive. File names accepted by the server: letters,
numbers, dot, underscore, hyphen and space, starting with a letter or number,
at most 180 characters (rule from protocol.valid_filename). Uploading a name
that already exists replaces the server copy.

7. APPROVED SERVER COMMANDS (GUI)
---------------------------------
The "Server commands" panel has one button each for:
    TIME         current server date/time
    HOSTNAME     server computer name
    SERVER_INFO  host name, operating system, Python version, listening port
    LIST_FILES   names of the files in server_files/
The returned text appears in the Output box and a summary in "Responses and
errors". Arbitrary shell commands are NOT supported anywhere.
"Test an unsupported command (DELETE_ALL)" sends the fixed, harmless name
DELETE_ALL so you can show that the server's allow-list rejects it
("Unsupported command. Allowed commands: ...") - nothing is executed.

8. HOW SHA-256 VERIFICATION WORKS
---------------------------------
The sender calculates SHA-256 of the whole file before sending and includes the
digest and size in the request. The file travels in 64 KiB chunks. The receiver
writes to a temporary .part file, recalculates SHA-256 and compares.
 * Upload:   sender = this client, receiver = server.
 * Download: sender = server, receiver = this client.
A matching file is accepted; a mismatch is discarded and reported.
The "SHA-256 verification" panel shows both 64-character digests and a large
verdict: MATCH (green) or FAILED (red; differing characters are highlighted).
"No result" means the transfer did not happen (for example "File not found").

9. DEMONSTRATE THREE SIMULTANEOUS CLIENTS
-----------------------------------------
Easiest (one computer): python gui.py demo, then Start server, then Connect in
each of the three client windows (Alice, Bob, Charlie are pre-filled).
Realistic (several computers): start the server on one, then run
python gui.py client on the others and connect to the server's address.
Allow Python / TCP port 5001 through the server computer's firewall.
GUI_DEMO_GUIDE.txt has the complete script.

10. ORIGINAL COMMAND-LINE VERSION (UNCHANGED BEHAVIOUR)
-------------------------------------------------------
    python server.py
    python client.py --host 127.0.0.1 --username Alice
    python client.py --host 192.168.1.10 --port 5001 --username Bob

Commands: users | files | upload <path> | download <filename> |
run TIME|HOSTNAME|SERVER_INFO|LIST_FILES | logout
The console output is identical to the original version.
Note: the CLI client does not send keep-alive requests, so after 30 idle
seconds the server disconnects it (original behaviour).

11. NETWORK PROTOCOL (UNCHANGED)
--------------------------------
Control messages are UTF-8 JSON objects terminated by a newline. File payloads
are raw bytes immediately after their metadata message; the declared size
determines exactly how many bytes are read.

    {"command":"LOGIN","username":"Alice"}
    {"command":"USERS"}
    {"command":"LIST_FILES"}
    {"command":"UPLOAD","filename":"notes.txt","size":123,"sha256":"..."}
    {"command":"DOWNLOAD","filename":"notes.txt"}
    {"command":"RUN","name":"TIME"}
    {"command":"LOGOUT"}

12. CONFIGURATION (config.py)
-----------------------------
    HOST = "0.0.0.0"       Default listen address (the GUI can override it)
    PORT = 5001            Default port (the GUI can override it)
    CHUNK_SIZE = 64*1024   File transfer chunk size
    MAX_FILE_SIZE          Maximum accepted file size (1 GiB)
    SOCKET_TIMEOUT = 30    Idle timeout of a client connection (seconds)
Do not expose this demonstration server directly to the public Internet.

13. CHANGES TO THE ORIGINAL FILES (every modification)
------------------------------------------------------
The protocol, message formats, threading model and allowed commands are
unchanged. config.py is unchanged.

protocol.py
  * recv_exact() and send_file_bytes() accept an optional progress(done, total)
    callback, called after every chunk. Without it they behave exactly as before.
    Reason: drive the GUI progress bars.

client.py
  * upload_file() and download_file() now call new upload_file_data() and
    download_file_data(), which do the same work but RETURN a result dictionary
    (status, message, filename, sender/receiver SHA-256, MATCH/FAILED) and accept
    optional progress/stage callbacks. The old functions print the same text as
    before (verified: scripted CLI sessions give identical output).
    Reason: the GUI needs structured results, not console text.
  * New format_response(); print_response() uses it (same output).
  * connect_client() has an optional connect_timeout (the GUI uses 8 s so a wrong
    IP fails quickly) and now closes its socket if connecting fails.

server.py
  * Optional hooks, ignored by "python server.py": notify() sends events
    (login, logout, transfer, command, log lines, started) to a listener;
    stop_server() stops the accept loop and closes client sockets;
    client_sockets registry.
  * start_server(host=None, port=None): defaults come from config.py, the GUI
    passes the values typed by the user; clears the stop flag so the server can
    be started again; the "listening port" in SERVER_INFO now reports the real
    port; a failed bind is logged as SERVER_ERROR and re-raised.
  * The LAN-address lookup for the start banner no longer crashes if the host
    name cannot be resolved.
  * Extra log records: UPLOAD_ERROR, DOWNLOAD_ERROR, DOWNLOAD_NOT_FOUND
    (previously these error replies were sent to the client but not logged).
  * When the server is stopped on purpose, closing client sockets is logged as
    information instead of a SOCKET_ERROR traceback.

14. AUTOMATED TESTS
-------------------
    python tests/test_backend.py          no display needed
    python tests/test_gui.py              needs a display
    xvfb-run -a python tests/test_gui.py  headless Linux
    python tests/test_gui.py --big-mb 1000 --shots shots   bigger file + screenshots
The tests start real servers/clients on 127.0.0.1, click the real buttons and
clean up their temporary files. They empty logs/server.log when they finish.

15. TROUBLESHOOTING
-------------------
"No module named tkinter": install Tk (Linux: sudo apt install python3-tk).
Connection refused: the server is not running, or the IP/port is wrong.
Timed out: check Wi-Fi/LAN, the server's IP address and its firewall.
Port already in use: stop the other server or choose another port.
Duplicate username: choose another one or log the other session out.
"Connection lost": the server stopped or the network dropped; reconnect.
File not found: pick a file from the list or put it into server_files/.
Upload "only accepts file names ...": rename the file (ASCII letters/numbers,
    no leading underscore or dot).
Other computers cannot connect: use the server's LAN address (not 127.0.0.1),
    keep Host = 0.0.0.0, and allow the port in the firewall.
Blurry or tiny text on Windows high-DPI screens: the GUI enables DPI awareness;
    if text is still too small, raise the Windows display scale.

16. KNOWN LIMITATIONS
---------------------
* Automated tests were run on Linux over 127.0.0.1 with a virtual display.
  Windows/macOS and a real multi-computer LAN were not tested here; follow
  GUI_DEMO_GUIDE.txt (section "Two or more computers") to check it yourself.
* Fonts and exact spacing depend on the operating system's fonts.
* The FAILED verdict was verified with simulated corruption in the automated
  tests; with a healthy network you will normally only see MATCH.
* A client window runs one operation at a time and has no Cancel button.
* The server's 30-second idle timeout and 1 GiB limit are unchanged.
* requirements.txt is not needed: only the Python standard library is used.
