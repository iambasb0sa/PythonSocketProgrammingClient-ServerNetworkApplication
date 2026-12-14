# Python TCP Client-Server Communication System

## Project Overview

This project is a Python-based TCP Client-Server Communication System developed using socket programming and multithreading.

It allows multiple clients to connect to a central server simultaneously, communicate with each other, exchange files, and execute a limited set of approved server commands through a graphical user interface.

The application uses TCP to provide reliable communication between the server and connected clients.

## Key Features

### 1. Client-Server Communication
- TCP-based communication using Python sockets.
- Multiple clients can connect to the server simultaneously.
- Each client is handled using a separate thread.
- Username-based login system.
- Duplicate usernames are not allowed.

### 2. Public and Private Chat
- Send public messages to all connected clients.
- Send private messages to specific users.
- View online users.
- Receive notifications when users join or leave.

### 3. File Sharing
- Upload files from clients to the server.
- Download files from the server to clients.
- Display file transfer progress.
- List available files on the server.
- Verify file integrity using SHA-256 hashing.
- Compare sender and receiver hashes to ensure successful file transfer.

### 4. Server Commands
Clients can request specific server information through approved commands:

- `TIME` – Get the server's current date and time.
- `HOSTNAME` – Get the server's hostname.
- `SERVER_INFO` – Display server and system information.
- `LIST_FILES` – List files stored on the server.

Only predefined commands are allowed. Arbitrary system commands are not executed.

### 5. Graphical User Interface
- Server dashboard to start and stop the server.
- Client interface to connect and communicate.
- Display connected clients and their statuses.
- Monitor file transfers and server statistics.
- View server activity through live logs.

### 6. Error Handling and Logging
- Handle connection errors and unexpected disconnections.
- Reject duplicate usernames.
- Validate file names and file sizes.
- Handle missing files and invalid requests.
- Record server activities and errors in log files.

## Technologies Used

- Python
- TCP Socket Programming
- Multithreading
- Tkinter / ttk
- JSON
- SHA-256 Hashing
- Client-Server Architecture

## Getting Started

### Prerequisites

- Python 3.9 or newer.
- Tkinter (included with the standard Python installation on Windows).

No additional third-party Python packages are required.

### 1. Download the Project

Clone the repository:

```bash
git clone https://github.com/iambasb0sa/PythonSocketProgrammingClient-ServerNetworkApplication.git
```

Alternatively, download the project as a ZIP file from GitHub and extract it.

### 2. Run the Application

Open a terminal in the project folder and start the graphical interface:

```bash
python gui.py
```

The launcher allows you to choose between opening the Server Dashboard or a Client window.

You can also launch a specific mode:

**Open the Server Dashboard:**

```bash
python gui.py server
```

**Open a Client Window:**

```bash
python gui.py client
```

**Run a Complete Local Demo:**

```bash
python gui.py demo
```

The demo opens one server dashboard and three client windows (Alice, Bob, and Charlie) on the same computer.

## Running on Different Computers

To connect clients running on different computers:

1. Connect all computers to the same Wi-Fi network or local network.
2. On the server computer, run:

```bash
python gui.py server
```

3. Click **Start Server** in the Server Dashboard.
4. Note the server's IPv4 address displayed in the dashboard.
5. On each client computer, run:

```bash
python gui.py client
```

6. Enter the server's IPv4 address in the Server IP field.
7. Enter port `5001` and a unique username.
8. Click **Connect**.

**Important:**
- Keep the server Host set to `0.0.0.0`.
- Allow TCP port `5001` through the server computer's firewall.
- Use the server computer's actual IPv4 address on remote clients, not `127.0.0.1`.
- The server must remain running while clients are connected.

## How to Test the Project

You can test the main features using the GUI:

1. Start the server and connect multiple clients.
2. Try connecting with a duplicate username.
3. Refresh the online users list.
4. Send a public message and a private message.
5. Upload a file from one client.
6. Check that the uploaded file appears on the server.
7. Download the same file from another client.
8. Compare the SHA-256 hashes and verify that the result is `MATCH`.
9. Test the approved server commands.
10. Try requesting a file that does not exist and observe the error handling.
11. Check the server activity log.

## Project Demonstration

For a guided demonstration, see `GUI_DEMO_GUIDE.txt`.

For a command-line demonstration checklist, see `DEMO_CHECKLIST.txt`.

## Project Goal

The main goal of this project is to demonstrate practical networking concepts through a real TCP-based application, including socket programming, client-server communication, multithreading, application protocols, file transfer, data integrity verification, and error handling.
