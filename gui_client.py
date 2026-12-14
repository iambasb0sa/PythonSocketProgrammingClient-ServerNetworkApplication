"""Client window."""
import os
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import client_controller as cc
import server_controller as sc
from config import DOWNLOADS_DIR, PORT
from gui_components import (
    ACCENT, BG, DANGER, DANGER_BG, FONTS, INSET, MUTED, ON_ACCENT, WARN,
    Card, DataTable, HashBox, LogView, ProgressMeter, StatusPill, format_bytes, scaled,
)

POLL_MS = 60

STAGE_TEXT = {
    ("upload", "hashing"): "Calculating SHA-256 of the local file …",
    ("upload", "uploading"): "Uploading …",
    ("upload", "verifying"): "Waiting for the server to verify SHA-256 …",
    ("download", "requesting"): "Requesting the file …",
    ("download", "downloading"): "Downloading …",
    ("download", "verifying"): "Verifying SHA-256 of the received file …",
}


class ClientWindow(tk.Toplevel):
    def __init__(self, app, controller=None, username=""):
        super().__init__(app.root)
        self.app = app
        self.controller = controller or cc.ClientController()
        self.title("TCP client")
        self.configure(bg=BG)
        self.view_state = cc.DISCONNECTED
        self.busy = False
        self._after_id = None
        self._closing = False

        self.host_var = tk.StringVar(value="127.0.0.1")
        self.port_var = tk.StringVar(value=str(PORT))
        self.user_var = tk.StringVar(value=username)
        self.upload_var = tk.StringVar()
        self.upload_info = tk.StringVar(value="No file selected")
        self.download_var = tk.StringVar()
        self.chat_target_var = tk.StringVar(value="All (public)")
        self.chat_msg_var = tk.StringVar()

        self._build()
        self.update_idletasks()
        width = scaled(self, 1260)
        height = min(max(scaled(self, 880), self.winfo_reqheight()), self.winfo_screenheight() - 60)
        self.geometry(f"{width}x{height}")
        self.minsize(scaled(self, 1080), min(self.winfo_reqheight(), height))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._update_controls()
        self._poll()

    # --------------------------------------------------------------- layout --
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 4))
        header.columnconfigure(0, weight=1)
        self.title_label = ttk.Label(header, text="Client", style="Title.TLabel")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.subtitle = ttk.Label(header, text="Not connected", style="Muted.TLabel")
        self.subtitle.grid(row=1, column=0, sticky="w")
        right = ttk.Frame(header)
        right.grid(row=0, column=1, rowspan=2, sticky="e")
        self.pill = StatusPill(right)
        self.pill.grid(row=0, column=0)
        self.logout_btn = ttk.Button(right, text="Logout", style="Danger.TButton", command=self.logout)
        self.logout_btn.grid(row=0, column=1, padx=(10, 0))

        self.banner = tk.Frame(self, bg=DANGER_BG, highlightbackground=DANGER, highlightthickness=1)
        self.banner_text = tk.Label(self.banner, text="", bg=DANGER_BG, fg="#FFC9CE", font=FONTS["ui_bold"],
                                    anchor="w", justify="left", wraplength=scaled(self, 1000))
        self.banner_text.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        ttk.Button(self.banner, text="Dismiss", style="Small.TButton",
                   command=self._hide_banner).pack(side="right", padx=10)

        main = ttk.Frame(self)
        main.grid(row=2, column=0, sticky="nsew", padx=24, pady=(12, 24))
        main.columnconfigure(0, weight=0, minsize=scaled(self, 310))
        main.columnconfigure(1, weight=3, minsize=scaled(self, 450))
        main.columnconfigure(2, weight=2, minsize=scaled(self, 340))
        main.rowconfigure(0, weight=1)

        col0 = ttk.Frame(main)
        col0.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        col0.columnconfigure(0, weight=1)
        col0.rowconfigure(1, weight=1)
        self._build_connection(col0).grid(row=0, column=0, sticky="ew")
        self._build_users(col0).grid(row=1, column=0, sticky="nsew", pady=(14, 0))

        col1 = ttk.Frame(main)
        col1.grid(row=0, column=1, sticky="nsew", padx=(0, 14))
        col1.columnconfigure(0, weight=1)
        col1.rowconfigure(1, weight=1)
        self._build_upload(col1).grid(row=0, column=0, sticky="ew")
        self._build_download(col1).grid(row=1, column=0, sticky="nsew", pady=14)
        self._build_verification(col1).grid(row=2, column=0, sticky="ew")

        col2 = ttk.Frame(main)
        col2.grid(row=0, column=2, sticky="nsew")
        col2.columnconfigure(0, weight=1)
        col2.rowconfigure(1, weight=1)
        col2.rowconfigure(2, weight=1)
        self._build_commands(col2).grid(row=0, column=0, sticky="ew")
        self._build_chat(col2).grid(row=1, column=0, sticky="nsew", pady=14)
        self._build_responses(col2).grid(row=2, column=0, sticky="nsew")

    def _build_connection(self, parent):
        card = Card(parent, "Server connection")
        body = card.body
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0)
        ttk.Label(body, text="Server IP address", style="CardMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(body, text="Port", style="CardMuted.TLabel").grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.host_entry = ttk.Entry(body, textvariable=self.host_var)
        self.host_entry.grid(row=1, column=0, sticky="ew", pady=(3, 10))
        self.port_entry = ttk.Entry(body, textvariable=self.port_var, width=7)
        self.port_entry.grid(row=1, column=1, sticky="w", padx=(10, 0), pady=(3, 10))
        ttk.Label(body, text="Username", style="CardMuted.TLabel").grid(row=2, column=0, sticky="w")
        self.user_entry = ttk.Entry(body, textvariable=self.user_var)
        self.user_entry.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(3, 12))
        self.user_entry.bind("<Return>", lambda e: self.connect())
        buttons = ttk.Frame(body, style="Card.TFrame")
        buttons.grid(row=4, column=0, columnspan=2, sticky="w")
        self.connect_btn = ttk.Button(buttons, text="Connect", style="Accent.TButton", command=self.connect)
        self.connect_btn.grid(row=0, column=0)
        self.disconnect_btn = ttk.Button(buttons, text="Disconnect", command=self.logout)
        self.disconnect_btn.grid(row=0, column=1, padx=(8, 0))
        return card

    def _build_users(self, parent):
        card = Card(parent, "Online users")
        self.users_refresh = ttk.Button(card.actions, text="Refresh", style="Small.TButton",
                                        command=self.refresh_users)
        self.users_refresh.grid(row=0, column=0)
        self.users_table = DataTable(card.body, [("user", "Username")], widths={"user": 200}, height=5,
                                     empty="Connect to see who is online.")
        self.users_table.grid(row=0, column=0, sticky="nsew")
        card.body.rowconfigure(0, weight=1)
        self.users_note = ttk.Label(card.body, text="", style="CardMuted.TLabel")
        self.users_note.grid(row=1, column=0, sticky="w", pady=(6, 0))
        return card

    def _build_upload(self, parent):
        card = Card(parent, "Upload a file")
        body = card.body
        body.columnconfigure(0, weight=1)
        row = ttk.Frame(body, style="Card.TFrame")
        row.grid(row=0, column=0, sticky="ew")
        row.columnconfigure(0, weight=1)
        self.upload_entry = ttk.Entry(row, textvariable=self.upload_var)
        self.upload_entry.grid(row=0, column=0, sticky="ew")
        self.browse_btn = ttk.Button(row, text="Browse …", command=self.browse)
        self.browse_btn.grid(row=0, column=1, padx=(8, 0))
        row2 = ttk.Frame(body, style="Card.TFrame")
        row2.grid(row=1, column=0, sticky="ew", pady=(8, 10))
        row2.columnconfigure(0, weight=1)
        ttk.Label(row2, textvariable=self.upload_info, style="CardMuted.TLabel").grid(row=0, column=0, sticky="w")
        self.upload_btn = ttk.Button(row2, text="Upload", style="Accent.TButton", command=self.upload)
        self.upload_btn.grid(row=0, column=1)
        self.upload_meter = ProgressMeter(body)
        self.upload_meter.grid(row=2, column=0, sticky="ew")
        return card

    def _build_download(self, parent):
        card = Card(parent, "Download a file")
        self.files_refresh = ttk.Button(card.actions, text="Refresh list", style="Small.TButton",
                                        command=self.refresh_files)
        self.files_refresh.grid(row=0, column=0)
        body = card.body
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.files_table = DataTable(body, [("name", "Files on the server  (select one, or type a name below)")], widths={"name": 320}, height=3,
                                     empty="No files listed yet.")
        self.files_table.grid(row=0, column=0, sticky="nsew")
        self.files_table.tree.bind("<<TreeviewSelect>>", self._file_selected)
        self.files_table.tree.bind("<Double-1>", lambda e: self.download())
        self.download_entry = ttk.Entry(body, textvariable=self.download_var)
        self.download_entry.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        row = ttk.Frame(body, style="Card.TFrame")
        row.grid(row=2, column=0, sticky="ew", pady=(8, 10))
        self.download_btn = ttk.Button(row, text="Download", style="Accent.TButton", command=self.download)
        self.download_btn.grid(row=0, column=0)
        self.folder_btn = ttk.Button(row, text="Open downloads folder", command=self.open_downloads)
        self.folder_btn.grid(row=0, column=1, padx=(8, 0))
        self.download_meter = ProgressMeter(body)
        self.download_meter.grid(row=3, column=0, sticky="ew")
        return card

    def _build_verification(self, parent):
        card = Card(parent, "SHA-256 verification")
        body = card.body
        body.columnconfigure(1, weight=1)
        top = ttk.Frame(body, style="Card.TFrame")
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top.columnconfigure(0, weight=1)
        self.sha_title = ttk.Label(top, text="No transfer yet", style="CardMuted.TLabel")
        self.sha_title.grid(row=0, column=0, sticky="w")
        self.verdict = tk.Label(top, text="Waiting", bg=INSET, fg=MUTED, font=FONTS["badge"],
                                width=10, pady=4, highlightbackground="#24384F", highlightthickness=1)
        self.verdict.grid(row=0, column=1, sticky="e")
        self.sender_label = ttk.Label(body, text="Sender SHA-256", style="Card.TLabel", justify="left")
        self.sender_label.grid(row=1, column=0, sticky="nw", pady=(4, 0), padx=(0, 12))
        self.sender_box = HashBox(body)
        self.sender_box.grid(row=1, column=1, sticky="w", pady=(0, 8))
        self.receiver_label = ttk.Label(body, text="Receiver SHA-256", style="Card.TLabel", justify="left")
        self.receiver_label.grid(row=2, column=0, sticky="nw", pady=(4, 0), padx=(0, 12))
        self.receiver_box = HashBox(body)
        self.receiver_box.grid(row=2, column=1, sticky="w")
        return card

    def _build_commands(self, parent):
        card = Card(parent, "Server commands")
        self.help_btn = ttk.Button(card.actions, text="HELP", style="Small.TButton",
                                   command=self.request_help)
        self.help_btn.grid(row=0, column=0)
        body = card.body
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        self.command_buttons = []
        for index, name in enumerate(cc.SAFE_COMMANDS):
            button = ttk.Button(body, text=name, command=lambda n=name: self.run_command(n))
            button.grid(row=index // 2, column=index % 2, sticky="ew",
                        padx=(0, 4) if index % 2 == 0 else (4, 0), pady=(0, 8))
            self.command_buttons.append(button)
        self.unsafe_btn = ttk.Button(body, text="Test an unsupported command (DELETE_ALL)",
                                     style="Small.TButton", command=lambda: self.run_command("DELETE_ALL"))
        self.unsafe_btn.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Label(body, text="Only the four approved commands run. The server rejects anything else.",
                  style="CardMuted.TLabel", wraplength=scaled(self, 290), justify="left").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(6, 8))
        self.output_title = ttk.Label(body, text="Output", style="CardMuted.TLabel")
        self.output_title.grid(row=4, column=0, columnspan=2, sticky="w")
        self.output = LogView(body, height=5)
        self.output.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(3, 0))
        return card

    def _build_chat(self, parent):
        card = Card(parent, "Chat (public & private)")
        self.chat_refresh_btn = ttk.Button(card.actions, text="Refresh", style="Small.TButton",
                                           command=self.refresh_messages)
        self.chat_refresh_btn.grid(row=0, column=0, padx=(0, 6))
        ttk.Button(card.actions, text="Clear", style="Small.TButton",
                   command=lambda: self.chat_log.clear()).grid(row=0, column=1)
        body = card.body
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.chat_log = LogView(body, height=5)
        self.chat_log.grid(row=0, column=0, sticky="nsew")

        controls = ttk.Frame(body, style="Card.TFrame")
        controls.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        controls.columnconfigure(1, weight=1)
        ttk.Label(controls, text="To", style="CardMuted.TLabel").grid(row=0, column=0, padx=(0, 6))
        self.chat_target_box = ttk.Combobox(controls, textvariable=self.chat_target_var,
                                            values=["All (public)"], width=14)
        self.chat_target_box.grid(row=0, column=1, sticky="ew")

        send_row = ttk.Frame(body, style="Card.TFrame")
        send_row.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        send_row.columnconfigure(0, weight=1)
        self.chat_entry = ttk.Entry(send_row, textvariable=self.chat_msg_var)
        self.chat_entry.grid(row=0, column=0, sticky="ew")
        self.chat_entry.bind("<Return>", lambda e: self.send_chat())
        self.chat_send_btn = ttk.Button(send_row, text="Send", style="Accent.TButton",
                                        command=self.send_chat)
        self.chat_send_btn.grid(row=0, column=1, padx=(8, 0))
        return card

    def _build_responses(self, parent):
        card = Card(parent, "Responses and errors")
        ttk.Button(card.actions, text="Clear", style="Small.TButton",
                   command=lambda: self.responses.clear()).grid(row=0, column=0)
        self.responses = LogView(card.body, height=5)
        self.responses.grid(row=0, column=0, sticky="nsew")
        card.body.rowconfigure(0, weight=1)
        return card

    # -------------------------------------------------------------- actions --
    def say(self, message, tone="text"):
        self.responses.append(message, tone, time.strftime("%H:%M:%S"))

    def connect(self):
        if self.view_state != cc.DISCONNECTED:
            return
        try:
            port = int(self.port_var.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            self._show_banner("Port must be a whole number between 1 and 65535.")
            return
        self._hide_banner()
        if self.controller.connect(self.host_var.get(), port, self.user_var.get()):
            self.say(f"Connecting to {self.host_var.get().strip()}:{port} as {self.user_var.get().strip()} …", "info")

    def _began(self):
        """An operation was accepted: lock the buttons right away (not at the next poll)."""
        self.busy = True
        self._update_controls()

    def logout(self):
        if self.controller.logout():
            self.view_state = "disconnecting"
            self._update_controls()
            self.say("Logging out …", "info")

    def refresh_users(self):
        if self.controller.refresh_users():
            self._began()

    def refresh_files(self):
        if self.controller.refresh_files():
            self._began()

    def run_command(self, name):
        if self.controller.run_command(name):
            self._began()
            self.output_title.configure(text=f"Output of {name}")
            self.output.clear()
            self.output.append("Waiting for the server …", "muted")

    def request_help(self):
        if self.controller.request_help():
            self._began()
            self.output_title.configure(text="Output of HELP")
            self.output.clear()
            self.output.append("Waiting for the server …", "muted")

    def refresh_messages(self):
        if self.controller.refresh_messages():
            self._began()

    def send_chat(self):
        text = self.chat_msg_var.get().strip()
        if not text:
            return
        target = self.chat_target_var.get().strip()
        is_public = not target or target == "All (public)"
        started = (
            self.controller.send_public_message(text)
            if is_public
            else self.controller.send_private_message(target, text)
        )
        if started:
            self.chat_msg_var.set("")
            self._began()

    def browse(self):
        chosen = filedialog.askopenfilename(parent=self, title="Choose a file to upload")
        if chosen:
            self.upload_var.set(chosen)
            self._describe_upload(chosen)

    def _describe_upload(self, path):
        try:
            self.upload_info.set(f"{Path(path).name}  ·  {format_bytes(os.path.getsize(path))}")
        except OSError:
            self.upload_info.set("File not found")

    def upload(self):
        path = self.upload_var.get().strip().strip('"')
        if not path:
            self.upload_meter.finish("Choose a file first (Browse …).", "warn")
            return
        self._describe_upload(path)
        if os.path.isfile(path) and not cc.precheck_remote_name(Path(path).name):
            message = ("The server only accepts file names with letters, numbers, dots, spaces, "
                       "underscores or hyphens. Rename the file and try again.")
            self.upload_meter.finish(message, "error")
            self.say(f"Upload not started: {message}", "error")
            return
        if self.controller.upload(path):
            self._began()
            self.upload_meter.reset("Starting …", "info")
            self._clear_verdict(f"Upload · {Path(path).name}", "Sender SHA-256\n(this client)", "Receiver SHA-256\n(server)")

    def download(self):
        name = self.download_var.get().strip().strip('"')
        if not name:
            self.download_meter.finish("Select a file from the list or type its name.", "warn")
            return
        if self.controller.download(name):
            self._began()
            self.download_meter.reset("Starting …", "info")
            self._clear_verdict(f"Download · {name}", "Sender SHA-256\n(server)", "Receiver SHA-256\n(this client)")

    def open_downloads(self):
        message = sc.open_path(DOWNLOADS_DIR)
        if message:
            self.say(message, "error")

    def _file_selected(self, _event):
        values = self.files_table.selected_values()
        if values:
            self.download_var.set(values[0])

    # ---------------------------------------------------------------- state --
    def _update_controls(self):
        connected = self.view_state == cc.CONNECTED
        idle = connected and not self.busy
        disconnected = self.view_state == cc.DISCONNECTED
        pills = {
            cc.DISCONNECTED: ("Disconnected", "muted"),
            cc.CONNECTING: ("Connecting…", "warn"),
            cc.CONNECTED: ("Connected", "ok"),
            "disconnecting": ("Disconnecting…", "warn"),
        }
        self.pill.set(*pills[self.view_state])
        for widget in (self.host_entry, self.port_entry, self.user_entry):
            widget.configure(state="normal" if disconnected else "disabled")
        self.connect_btn.configure(state="normal" if disconnected else "disabled")
        self.disconnect_btn.configure(state="normal" if idle else "disabled")
        self.logout_btn.configure(state="normal" if idle else "disabled")
        for widget in (self.users_refresh, self.files_refresh, self.upload_btn, self.download_btn,
                       self.unsafe_btn, self.help_btn, self.chat_refresh_btn, self.chat_send_btn,
                       *self.command_buttons):
            widget.configure(state="normal" if idle else "disabled")
        for widget in (self.upload_entry, self.download_entry, self.browse_btn,
                       self.chat_target_box, self.chat_entry):
            widget.configure(state="normal" if idle else "disabled")
        if connected:
            self.subtitle.configure(text=f"Logged in as {self.controller.username} on "
                                         f"{self.controller.host}:{self.controller.port}")
            self.title("TCP client — " + self.controller.username)
        elif disconnected:
            self.subtitle.configure(text="Not connected")
            self.title("TCP client")

    def _show_banner(self, message):
        self.banner_text.configure(text=message)
        self.banner.grid(row=1, column=0, sticky="ew", padx=24, pady=(10, 0))

    def _hide_banner(self):
        self.banner.grid_remove()

    def _clear_verdict(self, title, sender_label, receiver_label):
        self.sha_title.configure(text=title)
        self.sender_label.configure(text=sender_label)
        self.receiver_label.configure(text=receiver_label)
        self.sender_box.set_idle("calculating …")
        self.receiver_box.set_idle("waiting …")
        self.verdict.configure(text="Working", fg=MUTED, bg=INSET)

    def _show_verdict(self, result):
        sender, receiver = result["sender_sha256"], result["receiver_sha256"]
        integrity = result["integrity"]
        if integrity == "MATCH":
            self.sender_box.set_hash(sender, receiver)
            self.receiver_box.set_hash(receiver, sender)
            self.verdict.configure(text="MATCH", fg=ON_ACCENT, bg=ACCENT)
        elif integrity == "FAILED":
            self.sender_box.set_hash(sender, receiver)
            self.receiver_box.set_hash(receiver, sender)
            self.verdict.configure(text="FAILED", fg="#FFFFFF", bg="#B3394A")
        else:
            self.sender_box.set_hash(sender) if sender else self.sender_box.set_idle()
            self.receiver_box.set_idle()
            self.verdict.configure(text="No result", fg=WARN, bg=INSET)

    # --------------------------------------------------------------- events --
    def _poll(self):
        if self._closing:
            return
        for event in self.controller.drain():
            self._handle(event)
        self._after_id = self.after(POLL_MS, self._poll)

    def _handle(self, event):
        kind = event["type"]
        if kind == "state":
            self.view_state = event["state"]
        elif kind == "connected":
            self.view_state = cc.CONNECTED
            self.say(f"Connected as {event['username']} to {event['host']}:{event['port']}", "ok")
            self.refresh_files()
        elif kind == "connect_failed":
            self.view_state = cc.DISCONNECTED
            self.say(event["message"], "error")
            self._show_banner(event["message"])
        elif kind == "busy":
            self.busy = event["busy"]
        elif kind == "users":
            users = event["users"]
            self.users_table.set_rows([(u,) for u in users], highlight=self.controller.username)
            self.users_note.configure(text=f"{len(users)} online  ·  you are highlighted")
            others = [u for u in users if u != self.controller.username]
            self.chat_target_box.configure(values=["All (public)"] + others)
            if not event["silent"]:
                self.say("Online users: " + (", ".join(users) or "none"), "text")
        elif kind == "messages":
            items = event["messages"]
            for entry in items:
                self._append_chat_entry(entry)
            if not items and not event.get("silent"):
                self.say("No new chat messages.", "muted")
        elif kind == "chat_sent":
            entry = event.get("entry")
            if entry:
                self._append_chat_entry(entry)
            self.say(event.get("message") or "Message sent.", "ok")
        elif kind == "chat_error":
            self.say(event["message"], "error")
        elif kind == "files":
            names = event["files"]
            self.files_table.set_rows([(n,) for n in names])
            if not event.get("silent"):
                self.say("Server files: " + (", ".join(names) or "none"), "text")
        elif kind == "command_result":
            self._show_command(event)
        elif kind == "stage":
            self._meter(event["direction"]).set_busy(STAGE_TEXT.get((event["direction"], event["stage"]), "Working …"))
        elif kind == "progress":
            label = "Uploaded " if event["direction"] == "upload" else "Downloaded "
            self._meter(event["direction"]).set_progress(event["done"], event["total"], label)
        elif kind == "transfer_done":
            self._finish_transfer(event["direction"], event["result"])
        elif kind == "error":
            self.say(event["message"], "error")
        elif kind == "disconnected":
            self._on_disconnected(event)
        self._update_controls()

    def _meter(self, direction):
        return self.upload_meter if direction == "upload" else self.download_meter

    def _show_command(self, event):
        self.output.clear()
        self.output_title.configure(text=f"Output of {event['name']}")
        if event["ok"]:
            self.output.append(event["output"], "text")
            self.say(f"{event['name']} → OK", "ok")
        else:
            self.output.append(event["output"], "error")
            self.say(f"{event['name']} rejected: {event['output']}", "error")
        self.output.text.see("1.0")

    def _finish_transfer(self, direction, result):
        meter = self._meter(direction)
        noun = "Upload" if direction == "upload" else "Download"
        self._show_verdict(result)
        if result["ok"]:
            meter.finish(f"{noun} complete. SHA-256 verified: MATCH.", "ok")
            self.say(f"{noun} of {result['filename']} succeeded. SHA-256 MATCH.", "ok")
            if direction == "download":
                self.say(f"Saved to {result['path']}", "muted")
        else:
            meter.finish(f"{noun} failed: {result['message']}", "error")
            self.say(f"{noun} failed ({result['filename']}): {result['message']}", "error")

    def _append_chat_entry(self, entry):
        kind = entry.get("kind", "public")
        sender = entry.get("from", "?")
        text = entry.get("text", "")
        stamp = entry.get("time") or time.strftime("%H:%M:%S")
        if kind == "private":
            target = entry.get("to", "?")
            self.chat_log.append(f"[PRIVATE {sender} -> {target}] {text}", "info", stamp)
        elif kind == "info":
            self.chat_log.append(f"[INFO] {text}", "muted", stamp)
        else:
            self.chat_log.append(f"{sender}: {text}", "text", stamp)

    def _on_disconnected(self, event):
        self.view_state = cc.DISCONNECTED
        self.busy = False
        self.users_table.set_rows([])
        self.files_table.set_rows([])
        self.chat_target_box.configure(values=["All (public)"])
        self.chat_target_var.set("All (public)")
        self.users_note.configure(text="")
        self.upload_meter.reset()
        self.download_meter.reset()
        if event["clean"]:
            self.say(event["reason"], "info")
        else:
            self.say(event["reason"], "error")
            self._show_banner(event["reason"] + " Reconnect when the server is available.")

    # ---------------------------------------------------------------- close --
    def on_close(self):
        self.shutdown()
        self.destroy()

    def shutdown(self):
        self._closing = True
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
        self.controller.close_now()

    def destroy(self):
        self._closing = True
        super().destroy()
        self.app.window_closed(self)
