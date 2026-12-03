#!/usr/bin/env python3
"""Notable Interface - a tiny always-on-top Win95-style notes app with a file system.

- Floats above every other window (-topmost)
- Win95-style tree of folders and writing files (real .txt files in ./notes)
- Double-click a folder to expand it, double-click a writing file to open it
- Toggle button (top-left, next to the tint slider) jumps between the file
  system and the writing file you were in before
- Add File / Add Folder / Delete / Rename buttons; new items are named
  "Newfile 1/2/3" and "Newfolder 1/2/3", counting up from existing ones;
  Rename pops up a small dialog with Cancel and Rename buttons
- "Auto Reset.txt" sits directly under Notable Interface: it can't be deleted or
  renamed, and it resets itself to empty every 5th time the app is booted;
  while it is selected or open, a status row under the tint slider counts
  down the launches left and offers a "Delete Page" button that wipes its
  text on demand (trying to delete it instead pops a retro
  "Error / Task Failed succesfully" dialog)
- Autosaves your text to the open writing file and remembers position/size
- Slider on top adjusts the see-through tint live from 0% to 100%
  (every launch opens at 80%)

Run:  python scratchpad.py
"""

import json
import shutil
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

# When frozen into an .exe, keep notes/state next to the executable instead of
# inside PyInstaller's temporary unpack folder (which is wiped on exit).
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent
STATE_FILE = APP_DIR / "scratchpad_state.json"
NOTES_DIR = APP_DIR / "notes"   # writing files live here as real .txt files
ROOT_IID = "ROOT"               # tree id of the top-level "Notable Interface" node

SAVE_DELAY_MS = 300
GEOMETRY_DELAY_MS = 600
GRIP = 8
MIN_W, MIN_H = 140, 90
ALPHA = 0.8                     # every launch opens at 80% opacity
SLIDER_COLOR = "#87cefa"        # light blue slider
MIN_ALPHA_PCT = 5                # lowest the tint slider will go
CHROME = "#c0c0c0"              # classic Windows 95 gray
ILLEGAL_NAME_CHARS = '\\/:*?"<>|'   # characters Windows forbids in names
RESET_FILE_NAME = "Auto Reset.txt"   # protected file that wipes itself
RESET_EVERY = 5                      # ...on every 5th app launch

# ---- tiny 16x16 icons, drawn as ASCII pixel art ---------------------------

NOTE_ROWS = [  # sheet of paper with a pencil
    "................",
    "..#########.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#k#oooooo#....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#########.....",
    "................",
]
NOTE_PALETTE = {"#": "#808080", "w": "#ffffff", "k": "#000000", "o": "#ff8c00"}

FOLDER_ROWS = [
    "................",
    "..#########.....",
    "..#yyyyyyy#.....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".#yyyyyyyyy#....",
    ".###########....",
    "................",
]
FOLDER_PALETTE = {"#": "#000000", "y": "#ffd700"}

FILE_ROWS = [  # white sheet with a folded corner
    "................",
    "..#########.....",
    "..#wwwwwww#.....",
    "..#wwwwwww#.....",
    "..#wwwwww##.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#wwwww#.#.....",
    "..#########.....",
    "................",
]
FILE_PALETTE = {"#": "#808080", "w": "#ffffff"}


def _resource(name):
    """Path to a bundled data file (works from source and from the .exe)."""
    base = getattr(sys, "_MEIPASS", None)
    if base is not None:
        p = Path(base) / name
        if p.exists():
            return p
    return APP_DIR / name


def load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def make_icon(rows, palette):
    """Build a 16x16 PhotoImage from ASCII pixel rows ('.' = transparent)."""
    img = tk.PhotoImage(width=16, height=16)
    img.put([" ".join(palette.get(ch, CHROME) for ch in row) for row in rows])
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                try:
                    img.transparency_set(x, y, True)
                except tk.TclError:
                    pass
    return img


class Scratchpad:
    def __init__(self, root):
        self.root = root
        self._save_job = None
        self._geometry_job = None
        self._drag = None
        self.view = None
        self.last_file = None  # most recently opened writing file (persists)
        self._boots = 0        # how many times the app has been launched
        self._reset_file = None

        NOTES_DIR.mkdir(exist_ok=True)

        state = load_state()
        self._migrate_old_text(state)
        self._handle_reset_file(state)

        root.title("Notable Interface")
        root.geometry(state.get("geometry", "380x260"))
        root.attributes("-topmost", True)  # stays above everything else
        root.attributes("-alpha", ALPHA)    # every launch starts at 80% opacity
        root.configure(bg=CHROME)
        try:
            # same notepad icon as the desktop shortcut, in the taskbar too
            root.iconbitmap(str(_resource("scratchpad.ico")))
        except tk.TclError:
            pass  # icon file missing - fall back to the default window icon

        self._build_icons()
        self._build_ui()

        last = state.get("last_file")
        if last:
            p = APP_DIR / Path(last)
            if p.is_file():
                self.last_file = p

        if self.last_file is not None:
            self._open_file(self.last_file)
        else:
            self._show_fs()
        self._save()

    # ---- migration ---------------------------------------------------------

    def _migrate_old_text(self, state):
        """Save the pre-file-system text as a real writing file, once."""
        old = state.pop("text", "")
        if old and not list(NOTES_DIR.glob("*.txt")):
            f = NOTES_DIR / "My Notes.txt"
            f.write_text(old, encoding="utf-8")
            state["last_file"] = f.relative_to(APP_DIR).as_posix()

    # ---- the auto-reset file -----------------------------------------------

    def _handle_reset_file(self, state):
        """Create/protect the auto-reset file and wipe it every RESET_EVERYth boot."""
        try:
            self._boots = int(state.get("boots", 0)) + 1
        except (TypeError, ValueError):
            self._boots = 1
        self._reset_file = NOTES_DIR / RESET_FILE_NAME
        try:
            if not self._reset_file.exists():
                self._reset_file.write_text("", encoding="utf-8")
            if self._boots % RESET_EVERY == 0:
                self._reset_file.write_text("", encoding="utf-8")
        except OSError:
            pass  # never crash the app over a write failure

    # ---- ui ----------------------------------------------------------------

    def _build_icons(self):
        self.icon_note = make_icon(NOTE_ROWS, NOTE_PALETTE)
        self.icon_folder = make_icon(FOLDER_ROWS, FOLDER_PALETTE)
        self.icon_file = make_icon(FILE_ROWS, FILE_PALETTE)

    def _build_ui(self):
        r = self.root

        # ---- top area: toggle button + tint slider, status row below ----
        self.top_area = tk.Frame(r, bg=CHROME)
        self.top_area.pack(side="top", fill="x")

        self.topbar = tk.Frame(self.top_area, bg=CHROME)
        self.topbar.pack(side="top", fill="x", padx=10, pady=(10, 2))

        self.toggle_btn = tk.Button(
            self.topbar,
            command=self._toggle_view,
            bg=CHROME,
            activebackground=CHROME,
            relief="raised",
            bd=2,
            font=("MS Sans Serif", 8),
            highlightthickness=0,
        )
        self.toggle_btn.pack(side="left", padx=(0, 8))

        self.slider = tk.Scale(
            self.topbar,
            from_=MIN_ALPHA_PCT,   # can't go below 5% - the window never vanishes
            to=100,
            orient="horizontal",
            command=self._set_alpha,
            showvalue=False,
            bg=SLIDER_COLOR,          # light blue slider
            fg="#000000",
            activebackground="#b3e0ff",
            troughcolor="#808080",
            highlightthickness=0,
            bd=2,                # raised bevel, matching the toolbar buttons
            relief="raised",
            sliderrelief="raised",
            sliderlength=16,
        )
        self.slider.set(int(ALPHA * 100))
        self.slider.pack(side="left", fill="x", expand=True)

        # Status row directly under the slider, shown only while the protected
        # auto-reset file is selected (in the tree) or open (in the editor):
        # countdown of launches left before it clears itself, plus a button
        # that deletes everything written in the file right away.
        self.hintbar = tk.Frame(self.top_area, bg=CHROME)
        self.reset_hint = tk.Label(self.hintbar, text="", bg=CHROME,
                                   fg="#000000", font=("MS Sans Serif", 8))
        self.reset_hint.pack(side="left")
        self.clear_reset_btn = tk.Button(
            self.hintbar, text="Delete Page", command=self._clear_reset_page,
            bg=CHROME, activebackground=CHROME, relief="raised", bd=2,
            font=("MS Sans Serif", 8), highlightthickness=0, width=10)
        self.clear_reset_btn.pack(side="right", padx=(8, 0))

        # ---- editor view: sunken 90s frame around the black text field ----
        self.editor_view = tk.Frame(r, bg=CHROME)
        self.field_frame = tk.Frame(self.editor_view, bg=CHROME, relief="sunken", borderwidth=2)
        self.field_frame.pack(fill="both", expand=True, padx=10, pady=(2, 10))

        self.text = tk.Text(
            self.field_frame,
            wrap="word",
            undo=True,
            bg="#000000",            # black field
            fg="#ffffff",            # white text
            insertbackground="#ffffff",
            selectbackground="#000080",  # Win95 navy selection
            selectforeground="#ffffff",
            borderwidth=0,
            highlightthickness=0,
            padx=6,
            pady=6,
            font=("Courier New", 11),
        )
        self.text.pack(fill="both", expand=True)
        self.text.bind(
            "<KeyRelease>",
            lambda _e: self._schedule(self._save, SAVE_DELAY_MS, "_save_job"),
        )

        # ---- file system view: toolbar + Win95 tree ----
        self.fs_view = tk.Frame(r, bg=CHROME)

        toolbar = tk.Frame(self.fs_view, bg=CHROME)
        toolbar.pack(side="top", fill="x", padx=10, pady=(4, 2))
        for label, cmd in (("Add File", self._add_file),
                           ("Add Folder", self._add_folder),
                           ("Rename", self._rename),
                           ("Delete", self._delete)):
            b = tk.Button(toolbar, text=label, command=cmd, bg=CHROME,
                          activebackground=CHROME, relief="raised", bd=2,
                          font=("MS Sans Serif", 8), highlightthickness=0)
            b.pack(side="left", padx=(0, 4))

        treewrap = tk.Frame(self.fs_view, bg=CHROME, relief="sunken", borderwidth=2)
        treewrap.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        style = ttk.Style(r)
        try:
            style.theme_use("classic")  # the authentic 90s look
        except tk.TclError:
            pass
        style.configure("Scratch.Treeview",
                        background=CHROME,
                        fieldbackground=CHROME,
                        foreground="#000000",
                        rowheight=19,
                        font=("MS Sans Serif", 8))
        style.map("Scratch.Treeview",
                  background=[("selected", "#000080")],
                  foreground=[("selected", "#ffffff")])

        self.tree = ttk.Treeview(treewrap, style="Scratch.Treeview",
                                 show="tree", selectmode="browse")
        sb = ttk.Scrollbar(treewrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_counter())

        self.tree.insert("", "end", iid=ROOT_IID, text="Notable Interface",
                         image=self.icon_note, open=True)

        # Custom grip strips on every edge/corner: bigger resize hitbox.
        self._build_grips()

        # Autosave on window close, and remember position/size.
        r.protocol("WM_DELETE_WINDOW", self._on_close)
        r.bind("<Configure>",
               lambda _e: self._schedule(self._remember_geometry, GEOMETRY_DELAY_MS, "_geometry_job"))

    # ---- view switching ----------------------------------------------------

    def _show_fs(self):
        self._flush_save()
        self.view = "fs"
        self.editor_view.pack_forget()
        self.fs_view.pack(fill="both", expand=True)
        self._refresh_tree()
        self._update_toggle()
        self._update_counter()
        self.root.title("Notable Interface - Files")

    def _show_editor(self):
        self.view = "editor"
        self.fs_view.pack_forget()
        self.editor_view.pack(fill="both", expand=True)
        self._update_toggle()
        self._update_counter()
        self.text.focus_set()

    def _toggle_view(self):
        if self.view == "editor":
            self._show_fs()
        elif self.last_file is not None and self.last_file.is_file():
            self._open_file(self.last_file)

    def _update_toggle(self):
        if self.view == "editor":
            self.toggle_btn.configure(text="  Files", image=self.icon_folder, state="normal")
        elif self.last_file is not None and self.last_file.is_file():
            self.toggle_btn.configure(text=f"  {self.last_file.stem}",
                                      image=self.icon_note, state="normal")
        else:
            self.toggle_btn.configure(text="  Notes", image=self.icon_note, state="disabled")

    def _open_file(self, path):
        path = Path(path)
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            content = ""
        self.last_file = path
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self._show_editor()
        self.root.title(f"Notable Interface - {path.stem}")
        self._save()

    def _update_counter(self):
        """Status row under the slider - only for the protected auto-reset file."""
        show = False
        if self._reset_file is not None:
            if self.view == "fs":
                sel = self.tree.selection()
                show = bool(sel) and Path(sel[0]) == self._reset_file
            elif self.last_file == self._reset_file:
                show = True
        if not show:
            self.hintbar.pack_forget()
            return
        n = RESET_EVERY - (self._boots % RESET_EVERY)
        when = "the next launch" if n == 1 else f"{n} launches"
        self.reset_hint.configure(
            text=f"{Path(RESET_FILE_NAME).stem}: resets in {when}")
        self.hintbar.pack(side="top", fill="x", padx=10, pady=(0, 2))
        self.clear_reset_btn.configure(state="normal")

    def _clear_reset_page(self):
        """Delete everything currently written in the auto-reset file."""
        if self._reset_file is None:
            return
        if not messagebox.askyesno(
                "Delete Page", "Delete everything written in Auto Reset?"):
            return
        try:
            self._reset_file.write_text("", encoding="utf-8")
        except OSError:
            messagebox.showerror("Delete Page", "Could not clear Auto Reset.")
            return
        if self.last_file == self._reset_file:
            self.text.delete("1.0", "end")   # keep the open editor in sync

    # ---- retro error popup ------------------------------------------------

    def _error_task_failed(self):
        """90s-style 'Error' dialog ("Task Failed succesfully"), fully custom
        so it looks like the retro OS screenshot instead of a modern box."""
        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.overrideredirect(True)      # no OS chrome: we draw the whole thing
        dlg.attributes("-topmost", True)
        dlg.transient(self.root)

        W, TITLE_H = 320, 25
        face = "#d4d0c8"                # classic 90s dialog face gray

        # ---- blue gradient title bar with glossy top edge ----
        title = tk.Canvas(dlg, width=W, height=TITLE_H, bd=0, highlightthickness=0)
        title.pack(side="top")
        title.pack_propagate(False)
        start, end = (10, 45, 145), (70, 140, 235)
        stripes = W // 2
        for i in range(stripes):
            t = i / max(1, stripes - 1)
            col = "#%02x%02x%02x" % tuple(
                int(a + (b - a) * t) for a, b in zip(start, end))
            title.create_rectangle(i * 2, 0, i * 2 + 2, TITLE_H, fill=col, outline=col)
        title.create_rectangle(0, 0, W, 2, fill="#a5c9f7", outline="")
        title.create_text(9, 5, text="Error", anchor="nw",
                          font=("MS Sans Serif", 11, "bold"), fill="#000000")
        title.create_text(8, 4, text="Error", anchor="nw",
                          font=("MS Sans Serif", 11, "bold"), fill="#ffffff")

        def _close(_e=None):
            dlg.destroy()

        # fake X close button, top-right of the title bar
        bx = W - 22
        title.create_rectangle(bx, 3, bx + 17, 20, fill="#c9d8f0", outline="#2f5fa0")
        title.create_line(bx + 5, 7, bx + 12, 16, fill="#ffffff", width=2, tags="x")
        title.create_line(bx + 12, 7, bx + 5, 16, fill="#ffffff", width=2, tags="x")
        title.tag_bind("x", "<Button-1>", _close)

        # let the title bar drag the dialog around
        drag = {}
        title.bind("<ButtonPress-1>",
                   lambda e: drag.update(x=e.x_root - dlg.winfo_x(),
                                         y=e.y_root - dlg.winfo_y()))
        title.bind("<B1-Motion>",
                   lambda e: dlg.geometry(f"+{e.x_root - drag['x']}+"
                                          f"{e.y_root - drag['y']}"))

        # ---- body: red X icon + message + OK button ----
        body = tk.Frame(dlg, bg=face)
        body.pack(fill="both", expand=True)
        inner = tk.Frame(body, bg=face)
        inner.pack(fill="x", padx=16, pady=(14, 4))

        icon = tk.Canvas(inner, width=36, height=36, bd=0, bg=face, highlightthickness=0)
        icon.pack(side="left")
        icon.create_oval(2, 2, 34, 34, fill="#c00000", outline="#7f0000")
        icon.create_oval(5, 5, 31, 31, fill="", outline="#ffffff", width=1)
        icon.create_line(11, 11, 25, 25, fill="#ffffff", width=4)
        icon.create_line(25, 11, 11, 25, fill="#ffffff", width=4)

        msg = tk.Label(inner, text="Task Failed succesfully", bg=face,
                       fg="#000000", font=("MS Sans Serif", 11),
                       anchor="w", justify="left")
        msg.pack(side="left", padx=(14, 0), pady=(9, 0))

        ok = tk.Button(body, text="OK", command=_close, width=10, bg=CHROME,
                       activebackground=CHROME, relief="raised", bd=2,
                       font=("MS Sans Serif", 8), highlightthickness=0)
        ok.pack(pady=(0, 12))

        dlg.bind("<Return>", _close)
        dlg.bind("<Escape>", _close)

        # center over the main window, then go modal
        dlg.update_idletasks()
        w = dlg.winfo_reqwidth()
        h = dlg.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - h) // 2
        dlg.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
        dlg.deiconify()
        dlg.grab_set()
        ok.focus_set()

    # ---- file system -------------------------------------------------------

    def _refresh_tree(self, extra_open=()):
        open_paths = set()
        for iid in self.tree.get_children(ROOT_IID):
            self._collect_open(iid, open_paths)
        for iid in self.tree.get_children(ROOT_IID):
            self.tree.delete(iid)
        self._insert_dir(ROOT_IID, NOTES_DIR)
        for p in list(open_paths) + [str(a) for a in extra_open]:
            if p != ROOT_IID and self.tree.exists(p):
                self.tree.item(p, open=True)

    def _collect_open(self, iid, acc):
        if self.tree.item(iid, "open"):
            acc.add(iid)
        for c in self.tree.get_children(iid):
            self._collect_open(c, acc)

    def _insert_dir(self, parent_iid, folder):
        try:
            items = sorted(folder.iterdir(),
                           key=lambda p: (0 if p.name.lower() == RESET_FILE_NAME.lower() else 1,
                                          not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for child in items:
            if child.is_dir():
                iid = str(child)
                self.tree.insert(parent_iid, "end", iid=iid, text=child.name,
                                 image=self.icon_folder)
                self._insert_dir(iid, child)
            elif child.suffix.lower() == ".txt":
                iid = str(child)
                self.tree.insert(parent_iid, "end", iid=iid, text=child.stem,
                                 image=self.icon_file)

    def _on_double(self, event):
        iid = self.tree.identify("item", event.x, event.y)
        if not iid or iid == ROOT_IID:
            return
        p = Path(iid)
        if p.is_dir():
            self.tree.item(iid, open=not self.tree.item(iid, "open"))
        elif p.is_file():
            self._open_file(p)

    def _current_dir(self):
        sel = self.tree.selection()
        if sel and sel[0] != ROOT_IID:
            p = Path(sel[0])
            if p.is_dir():
                return p
            return p.parent
        return NOTES_DIR

    def _next_name(self, d, prefix, is_dir):
        n = 0
        try:
            for child in d.iterdir():
                if is_dir:
                    name = child.name
                    ok = child.is_dir() and name.startswith(prefix + " ")
                else:
                    name = child.stem
                    ok = (child.is_file() and child.suffix.lower() == ".txt"
                          and name.startswith(prefix + " "))
                if ok:
                    rest = name[len(prefix) + 1:]
                    if rest.isdigit():
                        n = max(n, int(rest))
        except OSError:
            pass
        return f"{prefix} {n + 1}"

    def _reveal(self, p):
        self._refresh_tree(extra_open=p.parents)
        if self.tree.exists(str(p)):
            self.tree.selection_set(str(p))
            self.tree.see(str(p))
        self.tree.focus_set()

    def _add_file(self):
        d = self._current_dir()
        p = d / f"{self._next_name(d, 'Newfile', is_dir=False)}.txt"
        try:
            p.write_text("", encoding="utf-8")
        except OSError:
            return
        self._reveal(p)

    def _add_folder(self):
        d = self._current_dir()
        p = d / self._next_name(d, "Newfolder", is_dir=True)
        try:
            p.mkdir()
        except OSError:
            return
        self._reveal(p)

    def _delete(self):
        sel = self.tree.selection()
        if not sel:
            return
        if sel[0] == ROOT_IID or Path(sel[0]) == NOTES_DIR:
            return  # never delete the root
        p = Path(sel[0])
        is_dir = p.is_dir()
        if self._reset_file is not None and p == self._reset_file:
            self._error_task_failed()   # protected: retro "Task Failed succesfully"
            return
        if not messagebox.askyesno("Delete", f"Delete {p.name}?"):
            return
        try:
            if is_dir:
                shutil.rmtree(p)
            else:
                p.unlink()
        except OSError:
            messagebox.showerror("Delete", f"Could not delete {p.name}.")
            return
        if self.last_file is not None and self.last_file == p:
            self.last_file = None
        self._refresh_tree()

    # ---- rename dialog -----------------------------------------------------

    def _rename(self):
        sel = self.tree.selection()
        if not sel or sel[0] == ROOT_IID:
            return
        p = Path(sel[0])
        if p == NOTES_DIR or not p.exists():
            return  # never rename the notes root itself
        if self._reset_file is not None and p == self._reset_file:
            messagebox.showinfo(
                "Rename", f"\"{p.name}\" is protected - it resets itself every "
                          f"{RESET_EVERY} launches and can't be renamed.")
            return
        self._rename_dialog(p)

    def _rename_dialog(self, path):
        """Small popup asking for the new name, with Cancel and Rename buttons."""
        is_dir = path.is_dir()
        current = path.name if is_dir else path.stem
        dlg = tk.Toplevel(self.root)
        dlg.title("Rename")
        dlg.configure(bg=CHROME)
        dlg.resizable(False, False)
        dlg.attributes("-topmost", True)
        dlg.transient(self.root)

        body = tk.Frame(dlg, bg=CHROME)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        tk.Label(body, text=f"New name for {path.name}:", bg=CHROME,
                 fg="#000000", font=("MS Sans Serif", 8)).pack(anchor="w")
        entry = tk.Entry(body, width=30, bg="#ffffff", fg="#000000",
                         relief="sunken", bd=2,
                         font=("MS Sans Serif", 9), insertbackground="#000000")
        entry.pack(fill="x", pady=(4, 10))
        entry.insert(0, current)

        def _apply(_e=None):
            self._apply_rename(dlg, path, entry.get().strip(), is_dir)

        def _cancel(_e=None):
            dlg.destroy()

        row = tk.Frame(body, bg=CHROME)
        row.pack(anchor="e")
        for text, cmd in (("Rename", _apply), ("Cancel", _cancel)):
            b = tk.Button(row, text=text, command=cmd, bg=CHROME,
                          activebackground=CHROME, relief="raised", bd=2,
                          font=("MS Sans Serif", 8), highlightthickness=0,
                          width=9)
            b.pack(side="left", padx=(0, 5))

        entry.bind("<Return>", _apply)
        entry.bind("<Escape>", _cancel)
        dlg.bind("<Escape>", _cancel)

        # Hide until sized, then center it over the main window.
        dlg.withdraw()
        dlg.update_idletasks()
        w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
        r = self.root
        x = r.winfo_rootx() + (r.winfo_width() - w) // 2
        y = r.winfo_rooty() + (r.winfo_height() - h) // 2
        dlg.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
        dlg.deiconify()
        dlg.grab_set()          # modal: the main window waits for this one
        entry.focus_set()
        entry.select_range(0, "end")   # pre-selected, so typing replaces it
        entry.icursor("end")

    def _apply_rename(self, dlg, path, new_name, is_dir):
        if not new_name:
            messagebox.showwarning("Rename", "Name cannot be empty.", parent=dlg)
            return
        if any(c in ILLEGAL_NAME_CHARS for c in new_name) or new_name.endswith((".", " ")):
            messagebox.showwarning(
                "Rename", "That name contains characters Windows doesn't allow.", parent=dlg)
            return
        name = new_name if is_dir else f"{new_name}.txt"
        target = path.parent / name
        if str(target).lower() != str(path).lower() and target.exists():
            messagebox.showwarning(
                "Rename", f"A {(target.is_dir() and 'folder' or 'file')} named "
                          f"\"{name}\" already exists.", parent=dlg)
            return
        try:
            path.rename(target)
        except OSError:
            messagebox.showerror("Rename", f"Could not rename {path.name}.", parent=dlg)
            return
        # Keep track of the open file if it (or its folder) was renamed.
        if self.last_file is not None:
            try:
                rel = self.last_file.relative_to(path)
                self.last_file = target / rel
            except ValueError:
                if self.last_file == path:
                    self.last_file = target
        dlg.destroy()
        self._reveal(target)

    # ---- resize grips ------------------------------------------------------

    def _build_grips(self):
        r = self.root
        G = GRIP

        top   = self._make_grip("n",  "sb_v_double_arrow")
        bot   = self._make_grip("s",  "sb_v_double_arrow")
        left  = self._make_grip("w",  "sb_h_double_arrow")
        right = self._make_grip("e",  "sb_h_double_arrow")
        nw    = self._make_grip("nw", "top_left_corner")
        ne    = self._make_grip("ne", "top_right_corner")
        sw    = self._make_grip("sw", "bottom_left_corner")
        se    = self._make_grip("se", "bottom_right_corner")

        top.place(x=0, rely=0, relwidth=1.0, height=G)
        bot.place(x=0, rely=1.0, y=-G, relwidth=1.0, height=G)
        left.place(x=0, y=0, width=G, relheight=1.0)
        right.place(relx=1.0, x=-G, y=0, width=G, relheight=1.0)
        nw.place(x=0, y=0, width=G, height=G)
        ne.place(relx=1.0, x=-G, y=0, width=G, height=G)
        sw.place(x=0, rely=1.0, y=-G, width=G, height=G)
        se.place(relx=1.0, x=-G, rely=1.0, y=-G, width=G, height=G)

    def _make_grip(self, side, cursor):
        g = tk.Frame(self.root, cursor=cursor, bg=CHROME, width=GRIP, height=GRIP)
        g.side = side
        g.bind("<ButtonPress-1>", self._resize_press)
        g.bind("<B1-Motion>", self._resize_drag)
        return g

    def _resize_press(self, event):
        r = self.root
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._drag = (
            event.widget.side,
            event.x_root, event.y_root,
            r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height(),
        )

    def _resize_drag(self, event):
        if self._drag is None:
            return
        side, sx, sy, x0, y0, w0, h0 = self._drag
        dx = event.x_root - sx
        dy = event.y_root - sy
        x, y, w, h = x0, y0, w0, h0
        if "e" in side:
            w = w0 + dx
        if "s" in side:
            h = h0 + dy
        if "w" in side:
            w = w0 - dx
        if "n" in side:
            h = h0 - dy
        w = max(MIN_W, w)
        h = max(MIN_H, h)
        if "w" in side:
            x = x0 + (w0 - w)  # keep right edge fixed if width is clamped
        if "n" in side:
            y = y0 + (h0 - h)  # keep bottom edge fixed if height is clamped
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    # ---- tint slider ------------------------------------------------------

    def _set_alpha(self, value):
        pct = max(MIN_ALPHA_PCT, int(value))   # safety floor, whatever sets it
        self.root.attributes("-alpha", pct / 100.0)

    # ---- saving -----------------------------------------------------------

    def _schedule(self, fn, delay_ms, attr):
        job = getattr(self, attr)
        if job is not None:
            self.root.after_cancel(job)
        setattr(self, attr, self.root.after(delay_ms, lambda: (fn(), setattr(self, attr, None))))

    def _flush_save(self):
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
            self._save_job = None
        self._save()

    def _remember_geometry(self):
        # winfo_geometry() during startup can report 1x1 before layout settles; ignore tiny sizes.
        if self.root.winfo_width() > 1 and self.root.winfo_height() > 1:
            self._save()

    def _save(self):
        if self.last_file is not None:
            try:
                self.last_file.write_text(self.text.get("1.0", "end-1c"), encoding="utf-8")
            except OSError:
                pass  # don't crash the app over a write failure
        data = {"geometry": self.root.winfo_geometry(), "boots": self._boots}
        if self.last_file is not None:
            data["last_file"] = self.last_file.relative_to(APP_DIR).as_posix()
        try:
            STATE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _on_close(self):
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    Scratchpad(root)
    root.mainloop()