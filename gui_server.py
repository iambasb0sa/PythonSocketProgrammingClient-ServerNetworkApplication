"""Server dashboard window."""
import time
import tkinter as tk
from tkinter import messagebox, ttk

import server_controller as sc
from config import HOST, PORT
from gui_components import (
    ACCENT, BG, DANGER, DANGER_BG, FONTS, MUTED, SURFACE, TEXT,
    Card, DataTable, LogView, StatusPill, format_bytes, format_duration, scaled,
)

POLL_MS = 80
FILE_REFRESH_SECONDS = 3.0

STATE_PILL = {
    sc.STOPPED: ("Stopped", "muted"),
    sc.STARTING: ("Starting…", "warn"),
    sc.RUNNING: ("Running", "ok"),
    sc.STOPPING: ("Stopping…", "warn"),
    sc.ERROR: ("Error", "error"),
}


class StatTile(tk.Frame):
    def __init__(self, parent, label):
        super().__init__(parent, bg=SURFACE, highlightbackground="#24384F", highlightthickness=1)
        self.value = tk.Label(self, text="0", bg=SURFACE, fg=TEXT, font=FONTS["stat"], anchor="w")
        self.value.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(self, text=label, bg=SURFACE, fg=MUTED, font=FONTS["small"], anchor="w").pack(
            fill="x", padx=16, pady=(0, 12))

    def set(self, number):
        self.value.configure(text=str(number))


class ServerDashboard(tk.Toplevel):
    def __init__(self, app, controller=None):
        super().__init__(app.root)
        self.app = app
        self.controller = controller or sc.ServerController()
        self.title("TCP server dashboard")
        self.configure(bg=BG)
        self._last_file_refresh = 0.0
        self._after_id = None
        self._closing = False

        self.host_var = tk.StringVar(value=HOST)
        self.port_var = tk.StringVar(value=str(PORT))
        self._build()
        self.update_idletasks()
        height = min(max(scaled(self, 800), self.winfo_reqheight()), self.winfo_screenheight() - 60)
        self.geometry(f"{scaled(self, 1220)}x{height}")
        self.minsize(scaled(self, 1020), min(self.winfo_reqheight(), height))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh_files(force=True)
        self._apply_state()
        self._poll()

    # --------------------------------------------------------------- layout --
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 4))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Server dashboard", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, text="Real TCP server running in a background thread",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w")
        right = ttk.Frame(header)
        right.grid(row=0, column=1, rowspan=2, sticky="e")
        self.uptime = ttk.Label(right, text="", style="Muted.TLabel")
        self.uptime.grid(row=0, column=0, padx=(0, 14))
        self.pill = StatusPill(right)
        self.pill.grid(row=0, column=1)

        self.banner = tk.Frame(self, bg=DANGER_BG, highlightbackground=DANGER, highlightthickness=1)
        self.banner_text = tk.Label(self.banner, text="", bg=DANGER_BG, fg="#FFC9CE", font=FONTS["ui_bold"],
                                    anchor="w", justify="left")
        self.banner_text.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        ttk.Button(self.banner, text="Dismiss", style="Small.TButton",
                   command=self._hide_banner).pack(side="right", padx=10)

        main = ttk.Frame(self)
        main.grid(row=2, column=0, sticky="nsew", padx=24, pady=(12, 24))
        main.columnconfigure(0, weight=0, minsize=scaled(self, 440))
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)

        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(2, weight=1)
        self._build_control(left).grid(row=0, column=0, sticky="ew")
        self._build_stats(left).grid(row=1, column=0, sticky="ew", pady=14)
        self._build_clients(left).grid(row=2, column=0, sticky="nsew")

        right_col = ttk.Frame(main)
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.columnconfigure(0, weight=1)
        right_col.rowconfigure(1, weight=1)
        self._build_files(right_col).grid(row=0, column=0, sticky="ew")
        self._build_log(right_col).grid(row=1, column=0, sticky="nsew", pady=(14, 0))

    def _build_control(self, parent):
        card = Card(parent, "Server")
        body = card.body
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0)
        ttk.Label(body, text="Host / IP address", style="CardMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(body, text="Port", style="CardMuted.TLabel").grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.host_entry = ttk.Entry(body, textvariable=self.host_var)
        self.host_entry.grid(row=1, column=0, sticky="ew", pady=(3, 0))
        self.port_entry = ttk.Entry(body, textvariable=self.port_var, width=8)
        self.port_entry.grid(row=1, column=1, sticky="w", padx=(10, 0), pady=(3, 0))
        ttk.Label(body, text="0.0.0.0 accepts clients from every network interface.",
                  style="CardMuted.TLabel").grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 10))

        buttons = ttk.Frame(body, style="Card.TFrame")
        buttons.grid(row=3, column=0, columnspan=2, sticky="w")
        self.start_btn = ttk.Button(buttons, text="Start server", style="Accent.TButton", command=self.start_server)
        self.start_btn.grid(row=0, column=0)
        self.stop_btn = ttk.Button(buttons, text="Stop server", style="Danger.TButton", command=self.stop_server)
        self.stop_btn.grid(row=0, column=1, padx=(8, 0))

        ttk.Separator(body, orient="horizontal").grid(row=4, column=0, columnspan=2, sticky="ew", pady=14)
        ttk.Label(body, text="Clients connect to", style="CardMuted.TLabel").grid(row=5, column=0, sticky="w")
        self.address = tk.Label(body, text="Not listening", bg=SURFACE, fg=MUTED, font=FONTS["mono_big"], anchor="w")
        self.address.grid(row=6, column=0, sticky="w", pady=(2, 0))
        self.copy_btn = ttk.Button(body, text="Copy", style="Small.TButton", command=self.copy_address)
        self.copy_btn.grid(row=6, column=1, sticky="e", padx=(10, 0))
        self.listen_note = ttk.Label(body, text="", style="CardMuted.TLabel")
        self.listen_note.grid(row=7, column=0, columnspan=2, sticky="w", pady=(2, 0))
        return card

    def _build_stats(self, parent):
        frame = ttk.Frame(parent)
        for col in range(2):
            frame.columnconfigure(col, weight=1, uniform="stat")
        self.tiles = {
            "clients": StatTile(frame, "Connected clients"),
            "commands": StatTile(frame, "Command requests"),
            "uploads": StatTile(frame, "Successful uploads"),
            "downloads": StatTile(frame, "Successful downloads"),
        }
        self.tiles["clients"].grid(row=0, column=0, sticky="ew", padx=(0, 7), pady=(0, 14))
        self.tiles["commands"].grid(row=0, column=1, sticky="ew", padx=(7, 0), pady=(0, 14))
        self.tiles["uploads"].grid(row=1, column=0, sticky="ew", padx=(0, 7))
        self.tiles["downloads"].grid(row=1, column=1, sticky="ew", padx=(7, 0))
        return frame

    def _build_clients(self, parent):
        card = Card(parent, "Connected clients")
        self.clients_table = DataTable(
            card.body, [("user", "Username"), ("ip", "Client IP address"), ("status", "Status")],
            widths={"user": 100, "ip": 150, "status": 120}, height=5,
            empty="No clients connected.")
        self.clients_table.grid(row=0, column=0, sticky="nsew")
        card.body.rowconfigure(0, weight=1)
        return card

    def _build_files(self, parent):
        card = Card(parent, "Server files")
        ttk.Button(card.actions, text="Open log file", style="Small.TButton",
                   command=self.open_log).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(card.actions, text="Open folder", style="Small.TButton",
                   command=self.open_folder).grid(row=0, column=1, padx=(0, 6))
        ttk.Button(card.actions, text="Refresh", style="Small.TButton",
                   command=lambda: self.refresh_files(force=True)).grid(row=0, column=2)
        self.files_table = DataTable(
            card.body, [("name", "File name"), ("size", "Size"), ("modified", "Modified")],
            widths={"name": 300, "size": 90, "modified": 150}, height=5,
            empty="server_files/ is empty. Upload a file from a client.")
        self.files_table.grid(row=0, column=0, sticky="ew")
        self.files_path = ttk.Label(card.body, text=str(self.controller.files_dir()), style="CardMuted.TLabel")
        self.files_path.grid(row=1, column=0, sticky="w", pady=(6, 0))
        return card

    def _build_log(self, parent):
        card = Card(parent, "Live activity log")
        self.issues_label = ttk.Label(card.actions, text="", style="CardMuted.TLabel")
        self.issues_label.grid(row=0, column=0, padx=(0, 10))
        ttk.Button(card.actions, text="Clear", style="Small.TButton",
                   command=lambda: self.log.clear()).grid(row=0, column=1)
        self.log = LogView(card.body, height=10)
        self.log.grid(row=0, column=0, sticky="nsew")
        card.body.rowconfigure(0, weight=1)
        return card

    # -------------------------------------------------------------- actions --
    def start_server(self):
        host = self.host_var.get().strip() or HOST
        try:
            port = int(self.port_var.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            self._show_banner("Port must be a whole number between 1 and 65535.")
            return
        self._hide_banner()
        self.host_var.set(host)
        if self.controller.start(host, port):
            self.log.clear()
            self.log.append(f"Starting server on {host}:{port} …", "info", time.strftime("%H:%M:%S"))
        self._apply_state()

    def stop_server(self):
        self.controller.stop()
        self.log.append("Stopping server and disconnecting clients …", "warn", time.strftime("%H:%M:%S"))
        self._apply_state()

    def copy_address(self):
        if self.controller.state == sc.RUNNING:
            self.clipboard_clear()
            self.clipboard_append(self._connect_address())

    def open_folder(self):
        message = sc.open_path(self.controller.files_dir())
        if message:
            self._show_banner(message)

    def open_log(self):
        message = sc.open_path(self.controller.log_file())
        if message:
            self._show_banner(message)

    def refresh_files(self, force=False):
        now = time.monotonic()
        if not force and now - self._last_file_refresh < FILE_REFRESH_SECONDS:
            return
        self._last_file_refresh = now
        try:
            rows = [(name, format_bytes(size), modified.strftime("%Y-%m-%d %H:%M"))
                    for name, size, modified in self.controller.list_files()]
        except OSError as exc:
            self._show_banner(f"Could not read server_files/: {exc}")
            return
        self.files_table.set_rows(rows)

    # ---------------------------------------------------------------- state --
    def _connect_address(self):
        ctl = self.controller
        host = ctl.host
        if host in ("0.0.0.0", "", "::"):
            host = ctl.lan_ip or "127.0.0.1"
        return f"{host}:{ctl.port}"

    def _apply_state(self):
        ctl = self.controller
        text, tone = STATE_PILL[ctl.state]
        self.pill.set(text, tone)
        active = ctl.is_active()
        self.start_btn.configure(state="disabled" if active else "normal")
        self.stop_btn.configure(state="normal" if ctl.state in (sc.RUNNING, sc.STARTING) else "disabled")
        for entry in (self.host_entry, self.port_entry):
            entry.configure(state="disabled" if active else "normal")
        if ctl.state == sc.RUNNING:
            self.address.configure(text=self._connect_address(), fg=ACCENT)
            self.copy_btn.configure(state="normal")
            listening = f"Listening on {ctl.host}:{ctl.port}"
            if ctl.host in ("0.0.0.0", "", "::"):
                listening += f"  ·  this computer: 127.0.0.1 or {ctl.lan_ip}"
            self.listen_note.configure(text=listening)
        else:
            self.address.configure(text="Not listening", fg=MUTED)
            self.copy_btn.configure(state="disabled")
            self.listen_note.configure(text="")

    def _show_banner(self, message):
        self.banner_text.configure(text=message)
        self.banner.grid(row=1, column=0, sticky="ew", padx=24, pady=(10, 0))

    def _hide_banner(self):
        self.banner.grid_remove()

    # ----------------------------------------------------------------- poll --
    def _poll(self):
        if self._closing:
            return
        ctl = self.controller
        before = ctl.state
        events = ctl.drain()
        for event in events:
            kind = event["type"]
            if kind == "log":
                self._log_event(event)
            elif kind == "error":
                self._show_banner(event["message"])
                self.log.append(event["message"], "error", time.strftime("%H:%M:%S"))
            elif kind == "transfer" and event["state"] == "ok" and event["kind"] == "upload":
                self.refresh_files(force=True)
        if ctl.state != before or any(e["type"] in ("started", "stopped", "error") for e in events):
            self._apply_state()

        self.clients_table.set_rows(
            [(name, info["ip"], info["status"]) for name, info in sorted(ctl.clients.items())])
        self.tiles["clients"].set(len(ctl.clients))
        self.tiles["commands"].set(ctl.stats["commands"])
        self.tiles["uploads"].set(ctl.stats["uploads"])
        self.tiles["downloads"].set(ctl.stats["downloads"])
        issues = ctl.stats["issues"]
        self.issues_label.configure(text=f"{issues} issue{'s' if issues != 1 else ''} (warnings/errors)" if issues else "")
        if ctl.started_at and ctl.state == sc.RUNNING:
            self.uptime.configure(text="Uptime " + format_duration(time.time() - ctl.started_at))
        else:
            self.uptime.configure(text="")
        self.refresh_files()
        self._after_id = self.after(POLL_MS, self._poll)

    def _log_event(self, event):
        level = event["level"]
        tone = {"WARNING": "warn", "ERROR": "error", "CRITICAL": "error"}.get(level, "text")
        message = event["message"]
        if tone == "text" and message.startswith(("LOGIN", "UPLOAD_OK", "DOWNLOAD_OK", "SERVER_STARTED")):
            tone = "ok"
        elif tone == "text" and message.startswith(("RUN", "Connection established")):
            tone = "info"
        stamp = time.strftime("%H:%M:%S", time.localtime(event.get("created", time.time())))
        self.log.append(f"{level:<7} {message}", tone, stamp)

    # ---------------------------------------------------------------- close --
    def on_close(self):
        if self.controller.is_active():
            if not messagebox.askyesno("Stop server?", "The server is running. Stop it and close the dashboard?",
                                       parent=self):
                return
        self.shutdown()
        self.destroy()

    def shutdown(self):
        self._closing = True
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
        self.controller.stop()

    def destroy(self):
        self._closing = True
        super().destroy()
        self.app.window_closed(self)
