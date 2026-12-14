"""Shared look and reusable widgets for the server dashboard and the client.

Pure Tkinter/ttk (no third-party packages). Everything here runs on the GUI
thread only.
"""
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

# --------------------------------------------------------------- palette ----
BG = "#0B1320"          # window background (deep navy)
SURFACE = "#121D2E"     # cards
INSET = "#0A1626"       # tables, logs, output boxes
RAISED = "#1A2A42"      # inputs, headings, hover
BORDER = "#24384F"
TEXT = "#E8EEF6"
MUTED = "#8A9DB5"
ACCENT = "#22C7A9"      # teal-green
ACCENT_HOVER = "#3DDBBE"
ACCENT_DIM = "#14735F"
ON_ACCENT = "#04251F"
DANGER = "#F4606B"
DANGER_BG = "#3A1B24"
WARN = "#F5B94A"
INFO = "#6CA6FF"

TONES = {"ok": ACCENT, "error": DANGER, "warn": WARN, "info": INFO, "muted": MUTED, "text": TEXT}

FONTS = {}


def _pick(candidates, fallback):
    available = {name.lower(): name for name in tkfont.families()}
    for name in candidates:
        if name.lower() in available:
            return available[name.lower()]
    return fallback


def init_fonts(root):
    ui = _pick(["Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Noto Sans", "Cantarell",
                "DejaVu Sans"], "TkDefaultFont")
    mono = _pick(["Cascadia Mono", "Consolas", "SF Mono", "Menlo", "Ubuntu Mono", "DejaVu Sans Mono",
                  "Liberation Mono"], "TkFixedFont")
    FONTS.update(
        ui=(ui, 10), ui_bold=(ui, 10, "bold"), small=(ui, 9), small_bold=(ui, 9, "bold"),
        title=(ui, 16, "bold"), card=(ui, 11, "bold"), stat=(ui, 24, "bold"),
        mono=(mono, 10), mono_small=(mono, 9), mono_big=(mono, 18, "bold"),
        badge=(ui, 14, "bold"),
    )
    # Change the default named fonts (not option_add("*Font"), which would override ttk styles).
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        tkfont.nametofont(name).configure(family=ui, size=10)
    tkfont.nametofont("TkFixedFont").configure(family=mono, size=10)


def enable_hidpi():
    """Make text crisp on Windows high-DPI screens (no effect elsewhere)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass


def scaled(widget, pixels):
    """Scale a design pixel size (96 dpi) to this screen."""
    return int(pixels * widget.winfo_fpixels("1i") / 96.0)


def apply_theme(root):
    init_fonts(root)
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=BG)

    style.configure(".", background=SURFACE, foreground=TEXT, fieldbackground=RAISED,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    troughcolor=INSET, focuscolor=SURFACE, font=FONTS["ui"])
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=SURFACE)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=FONTS["small"])
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED, font=FONTS["small"])
    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=FONTS["title"])
    style.configure("CardTitle.TLabel", background=SURFACE, foreground=TEXT, font=FONTS["card"])
    style.configure("Mono.TLabel", background=SURFACE, foreground=TEXT, font=FONTS["mono"])

    # Buttons: primary (accent), secondary (default), danger
    style.configure("TButton", background=RAISED, foreground=TEXT, bordercolor=BORDER,
                    lightcolor=RAISED, darkcolor=RAISED, padding=(14, 7), relief="flat",
                    font=FONTS["ui"])
    style.map("TButton",
              background=[("disabled", SURFACE), ("pressed", BORDER), ("active", "#223654")],
              foreground=[("disabled", "#566B84")],
              bordercolor=[("disabled", BORDER), ("focus", ACCENT)])
    style.configure("Accent.TButton", background=ACCENT, foreground=ON_ACCENT, bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT, font=FONTS["ui_bold"])
    style.map("Accent.TButton",
              background=[("disabled", ACCENT_DIM), ("pressed", ACCENT_DIM), ("active", ACCENT_HOVER)],
              foreground=[("disabled", "#0C3B33")],
              bordercolor=[("disabled", ACCENT_DIM), ("active", ACCENT_HOVER)],
              lightcolor=[("disabled", ACCENT_DIM), ("active", ACCENT_HOVER)],
              darkcolor=[("disabled", ACCENT_DIM), ("active", ACCENT_HOVER)])
    style.configure("Danger.TButton", background=DANGER_BG, foreground=DANGER, bordercolor="#6B2C38",
                    lightcolor=DANGER_BG, darkcolor=DANGER_BG)
    style.map("Danger.TButton",
              background=[("disabled", SURFACE), ("pressed", "#52222D"), ("active", "#4A2029")],
              foreground=[("disabled", "#5E4A52")],
              bordercolor=[("disabled", BORDER)])
    style.configure("Small.TButton", padding=(10, 4), font=FONTS["small"])

    style.configure("TEntry", fieldbackground=RAISED, foreground=TEXT, insertcolor=TEXT,
                    bordercolor=BORDER, lightcolor=RAISED, darkcolor=RAISED, padding=(8, 6))
    style.map("TEntry",
              fieldbackground=[("disabled", SURFACE), ("readonly", INSET)],
              foreground=[("disabled", "#566B84")],
              bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)])

    style.configure("TCombobox", fieldbackground=RAISED, background=RAISED, foreground=TEXT,
                    arrowcolor=TEXT, bordercolor=BORDER, lightcolor=RAISED, darkcolor=RAISED, padding=(6, 5))
    style.map("TCombobox",
              fieldbackground=[("disabled", SURFACE), ("readonly", RAISED)],
              foreground=[("disabled", "#566B84"), ("readonly", TEXT)],
              selectbackground=[("readonly", ACCENT_DIM)],
              selectforeground=[("readonly", "#FFFFFF")],
              bordercolor=[("focus", ACCENT)])

    style.configure("Treeview", background=INSET, fieldbackground=INSET, foreground=TEXT,
                    rowheight=28, borderwidth=0, bordercolor=INSET, lightcolor=INSET,
                    darkcolor=INSET, font=FONTS["ui"])
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.map("Treeview", background=[("selected", ACCENT_DIM)], foreground=[("selected", "#FFFFFF")])
    style.configure("Treeview.Heading", background=RAISED, foreground=MUTED, relief="flat",
                    padding=(8, 6), font=FONTS["small_bold"], bordercolor=RAISED,
                    lightcolor=RAISED, darkcolor=RAISED)
    style.map("Treeview.Heading", background=[("active", RAISED)])

    style.configure("Teal.Horizontal.TProgressbar", background=ACCENT, troughcolor=INSET,
                    bordercolor=INSET, lightcolor=ACCENT, darkcolor=ACCENT, thickness=10)
    style.configure("Vertical.TScrollbar", background=RAISED, troughcolor=INSET, bordercolor=INSET,
                    arrowcolor=MUTED, lightcolor=RAISED, darkcolor=RAISED, gripcount=0, width=12)
    style.map("Vertical.TScrollbar", background=[("active", BORDER)])


# ---------------------------------------------------------------- helpers ----
def format_bytes(count):
    value = float(count)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


def format_duration(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:d}:{minutes:02d}:{secs:02d}"


# ---------------------------------------------------------------- widgets ----
class Card(tk.Frame):
    """A bordered panel with a title. Put content in card.body."""

    def __init__(self, parent, title=None, **kw):
        super().__init__(parent, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, bd=0, **kw)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        header = ttk.Frame(self, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))
        header.columnconfigure(0, weight=1)
        self.title_label = ttk.Label(header, text=title or "", style="CardTitle.TLabel")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.actions = ttk.Frame(header, style="Card.TFrame")
        self.actions.grid(row=0, column=1, sticky="e")
        self.body = ttk.Frame(self, style="Card.TFrame")
        self.body.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))
        self.body.columnconfigure(0, weight=1)


class StatusPill(tk.Frame):
    """Coloured dot + text, e.g. 'Running'."""

    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=RAISED, highlightbackground=BORDER, highlightthickness=1)
        self.dot = tk.Canvas(self, width=12, height=12, bg=RAISED, highlightthickness=0)
        self.dot.grid(row=0, column=0, padx=(12, 6), pady=7)
        self._oval = self.dot.create_oval(1, 1, 11, 11, fill=MUTED, outline="")
        self.label = tk.Label(self, text="", bg=RAISED, fg=TEXT, font=FONTS["ui_bold"])
        self.label.grid(row=0, column=1, padx=(0, 14))

    def set(self, text, tone="muted"):
        self.dot.itemconfigure(self._oval, fill=TONES.get(tone, MUTED))
        self.label.configure(text=text)


class LogView(tk.Frame):
    """Read-only, scrollable, colour-tagged log."""

    MAX_LINES = 3000

    def __init__(self, parent, height=10):
        super().__init__(parent, bg=INSET, highlightbackground=BORDER, highlightthickness=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.text = tk.Text(self, height=height, wrap="word", bg=INSET, fg=TEXT, insertbackground=TEXT,
                            relief="flat", bd=0, padx=10, pady=8, font=FONTS["mono_small"],
                            state="disabled", cursor="arrow", selectbackground=ACCENT_DIM,
                            highlightthickness=0, spacing1=1, spacing3=1)
        self.text.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=bar.set)
        for tone, colour in TONES.items():
            self.text.tag_configure(tone, foreground=colour)
        self.text.tag_configure("time", foreground="#566B84")

    def append(self, message, tone="text", stamp=None):
        at_bottom = self.text.yview()[1] >= 0.999
        self.text.configure(state="normal")
        if stamp:
            self.text.insert("end", stamp + "  ", "time")
        self.text.insert("end", message + "\n", tone)
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > self.MAX_LINES:
            self.text.delete("1.0", f"{lines - self.MAX_LINES}.0")
        self.text.configure(state="disabled")
        if at_bottom:
            self.text.see("end")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")


class DataTable(tk.Frame):
    """Treeview with a scrollbar and an empty-state message."""

    def __init__(self, parent, columns, widths=None, height=6, empty="Nothing to show yet."):
        super().__init__(parent, bg=INSET, highlightbackground=BORDER, highlightthickness=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings",
                                 height=height, selectmode="browse")
        for index, (key, heading) in enumerate(columns):
            width = (widths or {}).get(key, 120)
            self.tree.heading(key, text=heading, anchor="w")
            self.tree.column(key, width=width, minwidth=60, anchor="w", stretch=(index == 0 or key == columns[-1][0]))
        self.tree.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.tag_configure("odd", background="#0D1B2E")
        self.tree.tag_configure("self", foreground=ACCENT)
        self.empty = tk.Label(self, text=empty, bg=INSET, fg=MUTED, font=FONTS["small"])
        self._rows = None

    def set_rows(self, rows, highlight=None):
        """rows: list of tuples. Re-renders only when something changed; keeps selection."""
        key = (tuple(rows), highlight)
        if key == self._rows:
            return
        self._rows = key
        selected = self.selected_values()
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(rows):
            tags = ["odd"] if index % 2 else []
            if highlight is not None and row and row[0] == highlight:
                tags.append("self")
            item = self.tree.insert("", "end", values=row, tags=tags)
            if selected and tuple(str(v) for v in row) == tuple(str(v) for v in selected):
                self.tree.selection_set(item)
        if rows:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.55, anchor="center")

    def selected_values(self):
        sel = self.tree.selection()
        return self.tree.item(sel[0], "values") if sel else None


class ProgressMeter(ttk.Frame):
    """Progress bar with percentage, byte counts and a status line."""

    def __init__(self, parent):
        super().__init__(parent, style="Card.TFrame")
        self.columnconfigure(0, weight=1)
        self.bar = ttk.Progressbar(self, style="Teal.Horizontal.TProgressbar", maximum=100, mode="determinate")
        self.bar.grid(row=0, column=0, sticky="ew")
        self.percent = ttk.Label(self, text="0%", style="Card.TLabel", width=5, anchor="e")
        self.percent.grid(row=0, column=1, padx=(8, 0))
        self.status = tk.Label(self, text="Idle", bg=SURFACE, fg=MUTED, font=FONTS["small"],
                               anchor="w", justify="left")
        self.status.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        self.bind("<Configure>", lambda e: self.status.configure(wraplength=max(120, e.width - 4)))

    def reset(self, text="Idle", tone="muted"):
        self.bar.stop()
        self.bar.configure(mode="determinate")
        self.bar["value"] = 0
        self.percent.configure(text="0%")
        self.set_status(text, tone)

    def set_progress(self, done, total, label=""):
        self.bar.configure(mode="determinate")
        pct = 100.0 if total == 0 else min(100.0, done * 100.0 / total)
        self.bar["value"] = pct
        self.percent.configure(text=f"{pct:.0f}%")
        self.set_status(f"{label}{format_bytes(done)} of {format_bytes(total)}", "text")

    def set_busy(self, text):
        """Indeterminate animation for stages without byte counts (hashing, verifying)."""
        self.bar.configure(mode="indeterminate")
        self.bar.start(14)
        self.percent.configure(text="")
        self.set_status(text, "info")

    def finish(self, text, tone):
        self.bar.stop()
        self.bar.configure(mode="determinate")
        self.bar["value"] = 100 if tone == "ok" else self.bar["value"]
        if tone == "ok":
            self.percent.configure(text="100%")
        self.set_status(text, tone)

    def set_status(self, text, tone="muted"):
        self.status.configure(text=text, fg=TONES.get(tone, MUTED))


class HashBox(tk.Text):
    """Selectable two-line SHA-256 display; differing characters can be highlighted."""

    def __init__(self, parent):
        super().__init__(parent, width=32, height=2, wrap="char", bg=INSET, fg=TEXT, relief="flat", bd=0,
                         font=FONTS["mono_small"], padx=10, pady=6, highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=BORDER, cursor="xterm",
                         selectbackground=ACCENT_DIM, insertwidth=0)
        self.tag_configure("same", foreground=ACCENT)
        self.tag_configure("diff", foreground="#FFFFFF", background="#B3394A")
        self.tag_configure("idle", foreground="#566B84")
        self.bind("<Key>", self._block_edit)
        self.set_idle()

    @staticmethod
    def _block_edit(event):
        # allow copy / select-all / navigation, block typing
        if (event.state & 0x4) and event.keysym.lower() in ("c", "a"):
            return None
        if event.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next"):
            return None
        return "break"

    def set_idle(self, text="—"):
        self.delete("1.0", "end")
        self.insert("end", text, "idle")

    def set_hash(self, value, other=None):
        self.delete("1.0", "end")
        if not value:
            self.set_idle()
            return
        for index, char in enumerate(value):
            tag = "same" if other is None or (index < len(other) and other[index] == char) else "diff"
            self.insert("end", char, tag)
        if other is not None and value == other:
            self.tag_configure("same", foreground=ACCENT)
        elif other is None:
            self.tag_configure("same", foreground=TEXT)
