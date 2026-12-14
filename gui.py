"""Graphical front end for the TCP client/server project.

    python gui.py              launcher: choose Server dashboard or Client
    python gui.py server       open the Server dashboard directly
    python gui.py client       open a Client window directly
    python gui.py demo         server dashboard + three client windows (Alice, Bob, Charlie)

Every window talks to the real TCP server over real sockets. Several windows
can live in one process (handy for the three-client demo), and you can also run
`python gui.py client` in separate terminals or on other computers.
"""
import argparse
import tkinter as tk
from tkinter import ttk

import gui_components as ui
from gui_client import ClientWindow
from gui_server import ServerDashboard

DEMO_NAMES = ["Alice", "Bob", "Charlie"]


class App:
    def __init__(self, mode="launcher"):
        ui.enable_hidpi()
        self.root = tk.Tk()
        self.root.title("TCP Client-Server")
        ui.apply_theme(self.root)
        self.windows = set()
        self.client_count = 0
        self.standalone = mode != "launcher"        # no launcher window shown
        self._build_launcher()
        if self.standalone:
            self.root.withdraw()
        else:
            self.root.protocol("WM_DELETE_WINDOW", self.quit)

    # -------------------------------------------------------------- windows --
    def open_server(self):
        existing = [w for w in self.windows if isinstance(w, ServerDashboard)]
        if existing:
            existing[0].lift()
            existing[0].focus_force()
            return existing[0]
        window = ServerDashboard(self)
        self.windows.add(window)
        return window

    def open_client(self, username=None):
        if username is None:
            username = self.next_client_name()
        window = ClientWindow(self, username=username)
        self.windows.add(window)
        offset = 26 * (len(self.windows) % 6)
        window.geometry(f"+{60 + offset}+{40 + offset}")
        return window

    def next_client_name(self):
        name = DEMO_NAMES[self.client_count] if self.client_count < len(DEMO_NAMES) else f"Client{self.client_count + 1}"
        self.client_count += 1
        return name

    def window_closed(self, window):
        self.windows.discard(window)
        if self.standalone and not self.windows:
            try:
                self.root.after(0, self.root.destroy)
            except tk.TclError:
                pass

    def quit(self):
        for window in list(self.windows):
            window.shutdown()
        self.root.destroy()

    # ------------------------------------------------------------- launcher --
    def _build_launcher(self):
        root = self.root
        root.geometry(f"{ui.scaled(root, 560)}x{ui.scaled(root, 420)}")
        root.resizable(False, False)
        outer = ttk.Frame(root)
        outer.pack(fill="both", expand=True, padx=28, pady=24)
        outer.columnconfigure(0, weight=1)
        ttk.Label(outer, text="TCP Client-Server", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(outer, text="Communication Technology project  ·  file sharing and approved server commands",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 18))

        server_card = ui.Card(outer, "Server dashboard")
        server_card.grid(row=2, column=0, sticky="ew")
        ttk.Label(server_card.body, text="Start and stop the server, watch connected clients, files, "
                  "statistics and the live log.", style="CardMuted.TLabel", wraplength=ui.scaled(root, 440),
                  justify="left").grid(row=0, column=0, sticky="w", pady=(0, 10))
        ttk.Button(server_card.body, text="Open server dashboard", style="Accent.TButton",
                   command=self.open_server).grid(row=1, column=0, sticky="w")

        client_card = ui.Card(outer, "Client")
        client_card.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        ttk.Label(client_card.body, text="Connect to a server, share files with SHA-256 verification and "
                  "run approved commands. Open several clients to demonstrate simultaneous users.",
                  style="CardMuted.TLabel", wraplength=ui.scaled(root, 440), justify="left").grid(
            row=0, column=0, sticky="w", pady=(0, 10), columnspan=2)
        ttk.Button(client_card.body, text="Open client window", style="Accent.TButton",
                   command=self.open_client).grid(row=1, column=0, sticky="w")
        ttk.Button(client_card.body, text="Open three demo clients",
                   command=self.open_demo_clients).grid(row=1, column=1, sticky="w", padx=(8, 0))
        client_card.body.columnconfigure(1, weight=1)

    def open_demo_clients(self):
        for _ in range(3):
            self.open_client()

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="GUI for the TCP client/server project.")
    parser.add_argument("mode", nargs="?", default="launcher",
                        choices=["launcher", "server", "client", "demo"])
    args = parser.parse_args()
    app = App(args.mode)
    if args.mode == "server":
        app.open_server()
    elif args.mode == "client":
        app.open_client()
    elif args.mode == "demo":
        app.open_server()
        app.open_demo_clients()
    app.run()


if __name__ == "__main__":
    main()
