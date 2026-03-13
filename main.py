"""
================================================================================
Project: RAW Converter (Stand-alone GUI)
================================================================================
"""

import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from pathlib import Path
from typing import Optional

from converter import (
    convert_file,
    find_raw_files,
    SUPPORTED_EXTENSIONS,
)

# Safely check for Drag & Drop support (compatible with Tcl/Tk 9.x)
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD  # pylint: disable=invalid-name
    
    # Test compatibility (Tcl 8 vs Tcl 9)
    _test_root = tk.Tk()
    _test_root.withdraw()
    _test_root.tk.call('package', 'require', 'tkdnd')
    _test_root.destroy()
    
    # Clear the "ghost" root from memory to prevent UI bugs
    tk._default_root = None  # pylint: disable=protected-access
    
    DND_AVAILABLE = True
except Exception: # pylint: disable=broad-exception-caught
    DND_AVAILABLE = False
    TkinterDnD = None  # pylint: disable=invalid-name
    DND_FILES = None


# --- Color Palette & Fonts ---
BG        = "#16161e"
BG_PANEL  = "#1e1e2a"
BG_ENTRY  = "#2a2a3a"
BORDER    = "#2e2e42"
FG        = "#c8cee8"
FG_DIM    = "#555878"
ACCENT    = "#7eb8f7"
GREEN     = "#78dba9"
YELLOW    = "#f0c060"
RED       = "#f07070"
FONT_MONO = ("Courier New", 10)
FONT_UI   = ("Helvetica", 11)
FONT_BOLD = ("Helvetica", 11, "bold")
FONT_SM   = ("Helvetica", 9)


_BaseClass = tk.Tk if not DND_AVAILABLE else TkinterDnD.Tk

class App(_BaseClass):
    def __init__(self):
        super().__init__()

        self.title("RAW Converter")
        self.configure(bg=BG)
        self.minsize(720, 600)
        self.resizable(True, True)

        # UI References
        self._drop_zone = self._tree = self._count_label = None
        self._btn_add_files = self._btn_add_folder = self._btn_clear = None
        self._fmt_var = self._qual_title = self._qual_var = self._qual_slider = None
        self._resize_var = self._auto_bright = self._camera_wb = None
        self._half_size = self._recursive = self._overwrite = None
        self._output_var = self._btn_browse_out = self._progress = None
        self._convert_btn = self._status_var = None

        # State management
        self._files: list[Path] = []
        self._running = False
        self._cancel = False

        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        self._build_styles()
        self._build_ui()

    def _build_styles(self):
        """Initializes ttk styles for the custom dark theme."""
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".",           background=BG,       foreground=FG,      font=FONT_UI)
        s.configure("TFrame",      background=BG)
        s.configure("TLabel",      background=BG,       foreground=FG)
        s.configure("TLabelframe", background=BG_PANEL, foreground=ACCENT,  bordercolor=BORDER)
        s.configure("TLabelframe.Label", background=BG_PANEL, foreground=ACCENT, font=FONT_BOLD)
        s.configure("TEntry",      fieldbackground=BG_ENTRY, foreground=FG, insertcolor=FG, bordercolor=BORDER)
        s.configure("TCombobox",   fieldbackground=BG_ENTRY, foreground=FG, selectbackground=BG_ENTRY, selectforeground=FG)
        s.map("TCombobox",         fieldbackground=[("readonly", BG_ENTRY)], foreground=[("readonly", FG)])
        s.configure("TCheckbutton",background=BG_PANEL, foreground=FG)
        s.map("TCheckbutton",      background=[("active", BG_PANEL)], foreground=[("disabled", FG_DIM)])
        s.configure("TScale",      background=BG_PANEL, troughcolor=BG_ENTRY, sliderlength=16)
        s.configure("Accent.TButton", background=ACCENT, foreground=BG, font=FONT_BOLD, padding=(16, 8))
        s.map("Accent.TButton",    background=[("active", "#a8d4ff"), ("disabled", BORDER)],
                                   foreground=[("disabled", FG_DIM)])
        s.configure("Ghost.TButton", background=BG_PANEL, foreground=FG_DIM, font=FONT_UI, padding=(10, 6), relief="flat")
        s.map("Ghost.TButton",     background=[("active", BORDER), ("disabled", BG_PANEL)], 
                                   foreground=[("active", FG), ("disabled", BORDER)])
        s.configure("Treeview",    background=BG_PANEL, foreground=FG, fieldbackground=BG_PANEL,
                                   rowheight=26, bordercolor=BORDER, font=FONT_MONO)
        s.configure("Treeview.Heading", background=BG_ENTRY, foreground=ACCENT, font=FONT_BOLD, relief="flat")
        s.map("Treeview",          background=[("selected", BG_ENTRY)], foreground=[("selected", FG)])
        s.configure("Horizontal.TProgressbar", troughcolor=BG_ENTRY, background=ACCENT, bordercolor=BORDER)

    def _build_ui(self):
        """Constructs the main user interface."""
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=20, pady=(18, 6))
        tk.Label(hdr, text="RAW", font=("Courier New", 20, "bold"), bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(hdr, text=" Converter", font=("Courier New", 20), bg=BG, fg=FG).pack(side="left")
        tk.Label(hdr, text="  ->  JPEG / PNG", font=FONT_SM, bg=BG, fg=FG_DIM).pack(side="left", pady=4)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=20, pady=(0, 10))

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=20, pady=0)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        self._build_file_panel(body)
        self._build_settings_panel(body)
        self._build_bottom()

        # Register global drag and drop if available
        if DND_AVAILABLE:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)

    def _build_file_panel(self, parent):
        frame = ttk.LabelFrame(parent, text="Files", padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=1)

        drop_bg = BG_ENTRY if DND_AVAILABLE else BG_PANEL
        drop_text = "Drop files or folders anywhere in the window" if DND_AVAILABLE else "Add files via the Browse button"
        self._drop_zone = tk.Label(
            frame, text=f"+  {drop_text}", bg=drop_bg, fg=FG_DIM, font=FONT_SM, relief="flat", pady=10,
            cursor="hand2" if DND_AVAILABLE else "arrow",
        )
        self._drop_zone.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self._drop_zone.bind("<Button-1>", lambda e: self._browse_files())

        cols = ("name", "format", "status")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings", height=12)
        self._tree.heading("name",   text="Filename")
        self._tree.heading("format", text="Format")
        self._tree.heading("status", text="Status")
        self._tree.column("name",   width=200, stretch=True)
        self._tree.column("format", width=60,  stretch=False, anchor="center")
        self._tree.column("status", width=100, stretch=False, anchor="center")
        self._tree.grid(row=1, column=0, sticky="nsew")

        sb = ttk.Scrollbar(frame, orient="vertical", command=self._tree.yview)
        sb.grid(row=1, column=1, sticky="ns")
        self._tree.configure(yscrollcommand=sb.set)

        self._tree.tag_configure("ok",   foreground=GREEN)
        self._tree.tag_configure("skip", foreground=YELLOW)
        self._tree.tag_configure("fail", foreground=RED)
        self._tree.tag_configure("wait", foreground=FG_DIM)

        btn_row = tk.Frame(frame, bg=BG_PANEL)
        btn_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        self._btn_add_files = ttk.Button(btn_row, text="+ Files",  style="Ghost.TButton", command=self._browse_files)
        self._btn_add_files.pack(side="left")
        
        self._btn_add_folder = ttk.Button(btn_row, text="+ Folder",   style="Ghost.TButton", command=self._browse_folder)
        self._btn_add_folder.pack(side="left", padx=4)
        
        self._btn_clear = ttk.Button(btn_row, text="x Clear",   style="Ghost.TButton", command=self._clear_files)
        self._btn_clear.pack(side="right")

        self._count_label = tk.Label(btn_row, text="0 files", bg=BG_PANEL, fg=FG_DIM, font=FONT_SM)
        self._count_label.pack(side="right", padx=8)

    def _build_settings_panel(self, parent):
        frame = ttk.LabelFrame(parent, text="Settings", padding=14)
        frame.grid(row=0, column=1, sticky="nsew", pady=4)

        def label(text, row):
            tk.Label(frame, text=text, bg=BG_PANEL, fg=FG_DIM, font=FONT_SM).grid(row=row, column=0, sticky="w", pady=(10, 2))

        label("Output Format", 0)
        self._fmt_var = tk.StringVar(self, value="jpeg")
        fmt_box = ttk.Combobox(frame, textvariable=self._fmt_var, values=["jpeg", "png"], state="readonly", width=10)
        fmt_box.grid(row=1, column=0, sticky="w")
        fmt_box.bind("<<ComboboxSelected>>", self._on_format_change)

        self._qual_title = tk.Label(frame, text="Quality: 90", bg=BG_PANEL, fg=FG_DIM, font=FONT_SM)
        self._qual_title.grid(row=2, column=0, sticky="w", pady=(10, 2))
        
        self._qual_var = tk.IntVar(self, value=90)
        self._qual_slider = ttk.Scale(frame, from_=1, to=100, variable=self._qual_var, orient="horizontal", length=170, command=lambda v: self._qual_title.config(text=f"Quality: {int(float(v))}"))
        self._qual_slider.grid(row=3, column=0, sticky="w")

        label("Max. Resolution (longest edge)", 4)
        res_row = tk.Frame(frame, bg=BG_PANEL)
        res_row.grid(row=5, column=0, sticky="w")
        
        self._resize_var = tk.StringVar(self, value="")
        tk.Entry(res_row, textvariable=self._resize_var, bg=BG_ENTRY, fg=FG, insertbackground=FG, relief="flat", width=8, font=FONT_UI).pack(side="left")
        tk.Label(res_row, text=" px  (empty = original)", bg=BG_PANEL, fg=FG_DIM, font=FONT_SM).pack(side="left")

        tk.Frame(frame, bg=BORDER, height=1).grid(row=6, column=0, sticky="ew", pady=12)

        label("Options", 7)
        self._auto_bright  = tk.BooleanVar(self, value=True)
        self._camera_wb    = tk.BooleanVar(self, value=True)
        self._half_size    = tk.BooleanVar(self, value=False)
        self._recursive    = tk.BooleanVar(self, value=False)
        self._overwrite    = tk.BooleanVar(self, value=False)

        for row, (text, var) in enumerate([
            ("Auto-Brightness",           self._auto_bright),
            ("Camera White Balance",      self._camera_wb),
            ("Half Resolution (fast)",    self._half_size),
            ("Include Subfolders",        self._recursive),
            ("Overwrite existing files",  self._overwrite),
        ], start=8):
            cb = tk.Checkbutton(
                frame, text=text, variable=var,
                bg=BG_PANEL, fg=FG, selectcolor=BG_ENTRY,
                activebackground=BG_PANEL, activeforeground=FG,
                font=FONT_UI, anchor="w",
            )
            cb.grid(row=row, sticky="w", pady=1)
        
        tk.Frame(frame, bg=BORDER, height=1).grid(row=14, column=0, sticky="ew", pady=12)

        label("Color Space", 15)
        self._colorspace_var = tk.StringVar(self, value="srgb")
        ttk.Combobox(
            frame,
            textvariable=self._colorspace_var,
            values=["srgb", "adobe", "wide", "prophoto"],
            state="readonly",
            width=10,
        ).grid(row=16, column=0, sticky="w")

    def _build_bottom(self):
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=20, pady=(6, 16))

        out_frame = tk.Frame(bottom, bg=BG)
        out_frame.pack(fill="x", pady=(0, 10))

        tk.Label(out_frame, text="Output Folder:", bg=BG, fg=FG_DIM, font=FONT_SM).pack(side="left")
        
        self._output_var = tk.StringVar(self, value="")
        tk.Entry(
            out_frame, textvariable=self._output_var, bg=BG_ENTRY, fg=FG, insertbackground=FG, relief="flat", font=FONT_UI,
        ).pack(side="left", fill="x", expand=True, padx=(8, 6))
        
        self._btn_browse_out = ttk.Button(out_frame, text="Browse...", style="Ghost.TButton", command=self._browse_output)
        self._btn_browse_out.pack(side="left")

        tk.Label(out_frame, text="(empty = same as input)", bg=BG, fg=FG_DIM, font=FONT_SM).pack(side="left", padx=8)

        action_row = tk.Frame(bottom, bg=BG)
        action_row.pack(fill="x")

        self._progress = ttk.Progressbar(action_row, mode="indeterminate", length=400)
        self._progress.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self._convert_btn = ttk.Button(action_row, text=">  Convert", style="Accent.TButton", command=self._start_convert)
        self._convert_btn.pack(side="right")

        self._status_var = tk.StringVar(self, value="Ready.")
        tk.Label(bottom, textvariable=self._status_var, bg=BG, fg=FG_DIM, font=FONT_SM).pack(anchor="w", pady=(6, 0))

    def _on_closing(self):
        """Triggered when the user clicks the window's close (X) button."""
        if self._running:
            self._cancel = True
            self._status_var.set("Canceling, please wait...")
            self._convert_btn.config(text="Closing...", state="disabled")
            self.after(500, self._force_quit)
        else:
            self._force_quit()

    def _force_quit(self):
        """Stops the mainloop, destroys the window, and force-kills the Python process."""
        self.quit()
        self.destroy()
        sys.exit(0)

    def _set_ui_state(self, state: str):
        """Enables or disables interactive UI elements."""
        self._btn_add_files.config(state=state)
        self._btn_add_folder.config(state=state)
        self._btn_clear.config(state=state)
        self._btn_browse_out.config(state=state)
        self._convert_btn.config(state=state)

    def _browse_files(self):
        if self._running: return
        exts = " ".join(f"*.{e.lstrip('.')}" for e in SUPPORTED_EXTENSIONS)
        paths = filedialog.askopenfilenames(
            title="Select RAW Files",
            filetypes=[("RAW Files", exts), ("All Files", "*.*")],
        )
        for p in paths:
            self._add_file(Path(p))
        self._refresh_count()

    def _browse_folder(self):
        if self._running: return
        folder = filedialog.askdirectory(title="Select Folder containing RAW Files")
        if folder:
            files = find_raw_files(Path(folder), recursive=self._recursive.get())
            for f in files:
                self._add_file(f)
            self._refresh_count()

    def _browse_output(self):
        if self._running: return
        folder = filedialog.askdirectory(title="Select Output Folder", mustexist=True)
        if folder:
            self._output_var.set(folder)

    def _on_drop(self, event):
        if self._running: return
        raw = self.tk.splitlist(event.data)
        for item in raw:
            p = Path(item)
            if p.is_dir():
                for f in find_raw_files(p, recursive=self._recursive.get()):
                    self._add_file(f)
            elif p.suffix.lower() in SUPPORTED_EXTENSIONS:
                self._add_file(p)
        self._refresh_count()

    def _add_file(self, path: Path):
        existing = {self._tree.item(i)["values"][0] for i in self._tree.get_children()}
        if path.name not in existing:
            self._tree.insert("", "end", values=(path.name, path.suffix.upper().lstrip("."), "-"), tags=("wait",))
            self._files.append(path)

    def _clear_files(self):
        if self._running: return
        self._tree.delete(*self._tree.get_children())
        self._files.clear()
        self._refresh_count()
        self._status_var.set("Ready.")

    def _refresh_count(self):
        n = len(self._files)
        self._count_label.config(text=f"{n} file{'s' if n != 1 else ''}")

    def _on_format_change(self, _=None):
        is_jpeg = self._fmt_var.get() == "jpeg"
        state = "normal" if is_jpeg else "disabled"
        self._qual_slider.config(state=state)
        self._qual_title.config(fg=FG if is_jpeg else FG_DIM)

    def _get_options(self) -> Optional[dict]:
        resize_str = self._resize_var.get().strip()
        resize = None
        if resize_str:
            try:
                resize = int(resize_str)
                if resize <= 0: raise ValueError
            except ValueError:
                self._status_var.set("! Resolution must be a positive number.")
                return None

        return dict(
            output_format=self._fmt_var.get(),
            quality=int(self._qual_var.get()),
            resize=resize,
            auto_bright=self._auto_bright.get(),
            use_camera_wb=self._camera_wb.get(),
            half_size=self._half_size.get(),
            overwrite=self._overwrite.get(),
            color_space=self._colorspace_var.get(),
        )

    def _start_convert(self):
        if self._running or not self._files:
            if not self._files: self._status_var.set("! No files selected.")
            return

        options = self._get_options()
        if options is None: return

        output_dir_str = self._output_var.get().strip()
        output_dir = Path(output_dir_str) if output_dir_str else None

        for item in self._tree.get_children():
            self._tree.set(item, "status", "...")
            self._tree.item(item, tags=("wait",))

        self._running = True
        self._cancel = False
        self._set_ui_state("disabled")
        self._progress.start(12)
        self._status_var.set(f"Converting {len(self._files)} file(s)...")

        def run():
            ok = skip = fail = 0

            for i, (file, item_id) in enumerate(zip(self._files, self._tree.get_children())):
                if self._cancel:
                    self.after(0, self._status_var.set, "Conversion canceled by user.")
                    break

                self.after(0, self._tree.set, item_id, "status", "...")

                result = convert_file(file, output_dir=output_dir, **options)

                if result["success"]:
                    ok += 1
                    self.after(0, self._update_row, item_id, "OK", "ok")
                elif result["error"] == "already exists":
                    skip += 1
                    self.after(0, self._update_row, item_id, "skipped", "skip")
                else:
                    fail += 1
                    self.after(0, self._update_row, item_id, "Error", "fail")

                self.after(0, self._status_var.set, f"[{i+1}/{len(self._files)}]  OK: {ok}  Skipped: {skip}  Errors: {fail}")

            self.after(0, self._on_done, ok, skip, fail)

        threading.Thread(target=run, daemon=True).start()

    def _update_row(self, item_id: str, status: str, tag: str):
        self._tree.set(item_id, "status", status)
        self._tree.item(item_id, tags=(tag,))

    def _on_done(self, ok: int, skip: int, fail: int):
        self._progress.stop()
        self._running = False
        self._cancel = False
        self._set_ui_state("normal")
        self._status_var.set(f"Done - OK: {ok}   Skipped: {skip}   Errors: {fail}")

if __name__ == "__main__":
    app = App()
    app.mainloop()
