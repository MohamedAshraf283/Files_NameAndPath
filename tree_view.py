import os
import csv
import threading
import tkinter as tk
from dataclasses import dataclass
from enum import Enum
from tkinter import filedialog, messagebox, ttk

from openpyxl import Workbook


# =========================
# CONFIGURATION (edit here)
# =========================
CONFIG = {
    "app_title": "File Extractor Tool",
    "window_size": "900x560",
    "default_include_subdirs": True,
    "default_output_mode": "paths",   # names | paths | both
    "default_export_format": "txt",   # txt | csv | xlsx
    "default_tree_mode": False,
    "encoding": "utf-8",
    "tree_indent": "    ",            # 4 spaces
    "csv_delimiter": ",",
    "xlsx_sheet_name": "Files",
    "max_preview_items": 4000,        
    "preview_batch_size": 200,        # insert rows in batches
}


# =========================
# Domain models
# =========================
class OutputMode(str, Enum):
    NAMES = "names"
    PATHS = "paths"
    BOTH = "both"


class ExportFormat(str, Enum):
    TXT = "txt"
    CSV = "csv"
    XLSX = "xlsx"


@dataclass(frozen=True)
class ScanItem:
    item_type: str   # "dir" | "file"
    level: int
    name: str
    path: str


@dataclass(frozen=True)
class ExtractOptions:
    folder: str
    include_subdirs: bool
    output_mode: OutputMode
    tree_mode: bool


# =========================
# Core scanning + formatting
# =========================
def file_name(file_path: str) -> str:
    return os.path.basename(file_path)


def format_for_txt(file_path: str, mode: OutputMode, indent: str = "") -> list[str]:
    """
    Returns list of lines to write to TXT.
    - NAMES: [<name>]
    - PATHS: [<full path>]
    - BOTH:  [name : <name>, path : <path>]
    """
    name = file_name(file_path)
    if mode == OutputMode.NAMES:
        return [f"{indent}{name}"]
    if mode == OutputMode.PATHS:
        return [f"{indent}{file_path}"]
    # BOTH (two lines)
    return [
        f"{indent}name : {name}",
        f"{indent}path : {file_path}",
    ]


def scan_as_flat_items(options: ExtractOptions):
    folder = options.folder
    if options.include_subdirs:
        for root, _, files in os.walk(folder):
            for fn in files:
                p = os.path.join(root, fn)
                yield ScanItem(item_type="file", level=0, name=file_name(p), path=p)
    else:
        for fn in os.listdir(folder):
            p = os.path.join(folder, fn)
            if os.path.isfile(p):
                yield ScanItem(item_type="file", level=0, name=file_name(p), path=p)


def scan_as_tree_items(options: ExtractOptions):
    folder = os.path.abspath(options.folder)
    base_depth = folder.rstrip(os.sep).count(os.sep)

    # root dir
    yield ScanItem(item_type="dir", level=0, name=os.path.basename(folder) or folder, path=folder)

    if not options.include_subdirs:
        for fn in os.listdir(folder):
            p = os.path.join(folder, fn)
            if os.path.isdir(p):
                yield ScanItem(item_type="dir", level=1, name=os.path.basename(p), path=p)
            elif os.path.isfile(p):
                yield ScanItem(item_type="file", level=1, name=file_name(p), path=p)
        return

    for root, _, files in os.walk(folder):
        root_depth = root.rstrip(os.sep).count(os.sep)
        level = root_depth - base_depth

        if root != folder:
            yield ScanItem(item_type="dir", level=level, name=os.path.basename(root), path=root)

        for fn in files:
            p = os.path.join(root, fn)
            yield ScanItem(item_type="file", level=level + 1, name=file_name(p), path=p)


def iter_scan_items(options: ExtractOptions):
    return scan_as_tree_items(options) if options.tree_mode else scan_as_flat_items(options)


def count_items(options: ExtractOptions) -> int:
    return sum(1 for _ in iter_scan_items(options))


# =========================
# Exporters
# =========================
def export_txt(save_file: str, items, options: ExtractOptions) -> int:
    written = 0
    indent_unit = CONFIG["tree_indent"]

    with open(save_file, "w", encoding=CONFIG["encoding"]) as f:
        for it in items:
            if options.tree_mode:
                indent = indent_unit * it.level
                if it.item_type == "dir":
                    f.write(f"{indent}[DIR] {it.name}\n")
                    written += 1
                    continue

                for line in format_for_txt(it.path, options.output_mode, indent=indent):
                    f.write(line + "\n")
                    written += 1

                # optional blank line between files in BOTH mode to improve readability
                if options.output_mode == OutputMode.BOTH:
                    f.write("\n")
            else:
                # flat mode (files only)
                for line in format_for_txt(it.path, options.output_mode, indent=""):
                    f.write(line + "\n")
                    written += 1
                if options.output_mode == OutputMode.BOTH:
                    f.write("\n")

    return written


def export_csv(save_file: str, items, options: ExtractOptions) -> int:
    """
    CSV: columns always structured
      type, level, name, path
    """
    written = 0
    with open(save_file, "w", newline="", encoding=CONFIG["encoding"]) as f:
        writer = csv.writer(f, delimiter=CONFIG["csv_delimiter"])
        writer.writerow(["type", "level", "name", "path"])

        for it in items:
            writer.writerow([it.item_type, it.level, it.name, it.path])
            written += 1

    return written


def export_xlsx(save_file: str, items, options: ExtractOptions) -> int:
    wb = Workbook()
    ws = wb.active
    ws.title = CONFIG["xlsx_sheet_name"]

    ws.append(["type", "level", "name", "path"])
    written = 0

    for it in items:
        ws.append([it.item_type, it.level, it.name, it.path])
        written += 1

    wb.save(save_file)
    return written


def export_items(save_file: str, export_format: ExportFormat, options: ExtractOptions, progress_cb=None) -> int:
    total = count_items(options)

    def wrapped_items():
        current = 0
        for it in iter_scan_items(options):
            current += 1
            if progress_cb:
                progress_cb(current, total)
            yield it

    if export_format == ExportFormat.TXT:
        return export_txt(save_file, wrapped_items(), options)
    if export_format == ExportFormat.CSV:
        return export_csv(save_file, wrapped_items(), options)
    if export_format == ExportFormat.XLSX:
        return export_xlsx(save_file, wrapped_items(), options)
    raise ValueError("Unsupported export format")


# =========================
# UI
# =========================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(CONFIG["app_title"])
        self.geometry(CONFIG["window_size"])
        self.resizable(True, True)

        # Variables
        self.folder_path = tk.StringVar()
        self.save_path = tk.StringVar()
        self.include_subdirs_var = tk.BooleanVar(value=CONFIG["default_include_subdirs"])
        self.tree_mode_var = tk.BooleanVar(value=CONFIG["default_tree_mode"])
        self.output_mode_var = tk.StringVar(value=CONFIG["default_output_mode"])
        self.export_format_var = tk.StringVar(value=CONFIG["default_export_format"])

        # Progress
        self.progress_var = tk.IntVar(value=0)
        self.status_var = tk.StringVar(value="Ready")

        # Preview state
        self._preview_loading = False
        self._preview_count = 0

        self._build_ui()

    def _build_ui(self):
        outer = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        outer.pack(fill=tk.BOTH, expand=True)

        # Left panel (controls)
        left = ttk.Frame(outer, padding=12)
        outer.add(left, weight=2)

        # Right panel (preview)
        right = ttk.Frame(outer, padding=12)
        outer.add(right, weight=3)

        # ===== Controls =====
        ttk.Label(left, text="Folder Path:").grid(row=0, column=0, sticky="w")
        ttk.Entry(left, textvariable=self.folder_path, width=55).grid(row=1, column=0, sticky="we", pady=(6, 8))
        ttk.Button(left, text="Select Folder", command=self.choose_folder).grid(row=1, column=1, padx=8)

        ttk.Checkbutton(left, text="Include files from subdirectories", variable=self.include_subdirs_var).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 4)
        )
        ttk.Checkbutton(left, text="Tree Mode (folder structure)", variable=self.tree_mode_var).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )

        ttk.Label(left, text="Output Mode:").grid(row=4, column=0, sticky="w")
        mode_frame = ttk.Frame(left)
        mode_frame.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 10))
        ttk.Radiobutton(mode_frame, text="Names only", variable=self.output_mode_var, value=OutputMode.NAMES.value).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Radiobutton(mode_frame, text="Paths only", variable=self.output_mode_var, value=OutputMode.PATHS.value).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Radiobutton(mode_frame, text="Both (name/path)", variable=self.output_mode_var, value=OutputMode.BOTH.value).pack(side=tk.LEFT)

        fmt_frame = ttk.Frame(left)
        fmt_frame.grid(row=6, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(fmt_frame, text="Export Format:").pack(side=tk.LEFT, padx=(0, 10))
        ttk.Combobox(
            fmt_frame,
            textvariable=self.export_format_var,
            values=[ExportFormat.TXT.value, ExportFormat.CSV.value, ExportFormat.XLSX.value],
            state="readonly",
            width=10
        ).pack(side=tk.LEFT)

        ttk.Label(left, text="Save File Path:").grid(row=7, column=0, sticky="w")
        ttk.Entry(left, textvariable=self.save_path, width=55).grid(row=8, column=0, sticky="we", pady=(6, 8))
        ttk.Button(left, text="Select Save Location", command=self.choose_save_location).grid(row=8, column=1, padx=8)

        # Progress
        self.progress = ttk.Progressbar(left, orient="horizontal", mode="determinate", maximum=1, variable=self.progress_var)
        self.progress.grid(row=9, column=0, columnspan=2, sticky="we", pady=(10, 6))
        ttk.Label(left, textvariable=self.status_var).grid(row=10, column=0, columnspan=2, sticky="w")

        # Buttons
        btns = ttk.Frame(left)
        btns.grid(row=11, column=0, columnspan=2, sticky="we", pady=(12, 0))

        self.preview_btn = ttk.Button(btns, text="Load Preview", command=self.load_preview)
        self.preview_btn.pack(side=tk.LEFT)

        self.clear_preview_btn = ttk.Button(btns, text="Clear Preview", command=self.clear_preview)
        self.clear_preview_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.run_btn = ttk.Button(btns, text="Run Extraction", command=self.on_run)
        self.run_btn.pack(side=tk.RIGHT)

        left.columnconfigure(0, weight=1)

        # ===== Preview =====
        ttk.Label(right, text="Preview:").pack(anchor="w")

        # Treeview columns: Type, Name, Path
        cols = ("type", "name", "path")
        self.tree = ttk.Treeview(right, columns=cols, show="tree headings")
        self.tree.heading("#0", text="Structure")
        self.tree.heading("type", text="Type")
        self.tree.heading("name", text="Name")
        self.tree.heading("path", text="Path")

        self.tree.column("#0", width=220, stretch=True)
        self.tree.column("type", width=70, stretch=False, anchor="w")
        self.tree.column("name", width=220, stretch=True, anchor="w")
        self.tree.column("path", width=420, stretch=True, anchor="w")

        yscroll = ttk.Scrollbar(right, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(right, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        self.tree.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        xscroll.pack(fill=tk.X)

        self.preview_status = ttk.Label(right, text="No preview loaded.")
        self.preview_status.pack(anchor="w", pady=(8, 0))

    # ===== Helpers =====
    def choose_folder(self):
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            self.folder_path.set(folder)

    def choose_save_location(self):
        fmt = (self.export_format_var.get().strip().lower() or CONFIG["default_export_format"])
        ext = f".{fmt}"
        filetypes = [("Text Files", "*.txt"), ("CSV Files", "*.csv"), ("Excel Files", "*.xlsx")]

        file = filedialog.asksaveasfilename(
            title="Select Save Location",
            defaultextension=ext,
            filetypes=filetypes
        )
        if file:
            self.save_path.set(file)

    def _validate(self) -> tuple[bool, str]:
        folder = self.folder_path.get().strip()
        save_file = self.save_path.get().strip()
        if not folder or not os.path.isdir(folder):
            return False, "Please select a valid folder first."
        if not save_file:
            return False, "Please specify a save location for the file."
        return True, ""

    def get_extract_options(self) -> ExtractOptions:
        folder = self.folder_path.get().strip()
        return ExtractOptions(
            folder=folder,
            include_subdirs=self.include_subdirs_var.get(),
            output_mode=OutputMode(self.output_mode_var.get().strip()),
            tree_mode=self.tree_mode_var.get(),
        )

    def _detect_export_format(self, save_file: str) -> ExportFormat:
        fmt = (self.export_format_var.get().strip().lower() or "")
        if fmt in (e.value for e in ExportFormat):
            return ExportFormat(fmt)
        _, ext = os.path.splitext(save_file.lower())
        ext = ext.lstrip(".")
        if ext in (e.value for e in ExportFormat):
            return ExportFormat(ext)
        return ExportFormat.TXT

    def _set_busy(self, busy: bool):
        state = tk.DISABLED if busy else tk.NORMAL
        self.run_btn.config(state=state)
        self.preview_btn.config(state=state)
        self.clear_preview_btn.config(state=state)

    def _progress_update_safe(self, current: int, total: int):
        def _apply():
            self.progress.configure(maximum=total if total > 0 else 1)
            self.progress_var.set(current)
            self.status_var.set(f"Processing... {current}/{total}")
        self.after(0, _apply)

    # ===== Preview =====
    def clear_preview(self):
        # delete all top-level items; TreeView will delete children automatically
        for item in self.tree.get_children(""):
            self.tree.delete(item)
        self.preview_status.config(text="No preview loaded.")
        self._preview_count = 0


    def load_preview(self):
        folder = self.folder_path.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showerror("Error", "Please select a valid folder first.")
            return
        if self._preview_loading:
            return

        options = self.get_extract_options()
        self.clear_preview()

        self._preview_loading = True
        self._set_busy(True)
        self.preview_status.config(text="Loading preview...")

        def worker():
            try:
                base_folder = os.path.abspath(options.folder)
                max_items = CONFIG["max_preview_items"]

                # Collect raw items first (cheap)
                items = []
                for it in iter_scan_items(options):
                    items.append(it)
                    if len(items) >= max_items:
                        break

                def apply_to_ui():
                    try:
                        self.clear_preview()

                        # id generator for TreeView iids (never use paths as iids on Windows)
                        next_id = 1
                        def new_iid():
                            nonlocal next_id
                            iid = f"n{next_id}"
                            next_id += 1
                            return iid

                        path_to_iid: dict[str, str] = {}

                        # Insert root
                        root_iid = new_iid()
                        path_to_iid[base_folder] = root_iid
                        self.tree.insert(
                            parent="",
                            index="end",
                            iid=root_iid,
                            text=os.path.basename(base_folder) or base_folder,
                            values=("DIR", os.path.basename(base_folder) or base_folder, base_folder),
                        )

                        def ensure_dir_chain(dir_path: str) -> str:
                            """
                            Ensure the whole parent chain exists in TreeView.
                            Returns iid for dir_path.
                            """
                            dir_path = os.path.abspath(dir_path)
                            if dir_path in path_to_iid:
                                return path_to_iid[dir_path]

                            parent_path = os.path.abspath(os.path.dirname(dir_path.rstrip(os.sep)))

                            # Stop at root boundary
                            if os.path.commonpath([base_folder, dir_path]) != base_folder:
                                # outside root → attach to root
                                parent_iid = root_iid
                            else:
                                if parent_path == dir_path or parent_path == dir_path.rstrip(os.sep):
                                    parent_iid = root_iid
                                elif parent_path == base_folder:
                                    parent_iid = root_iid
                                else:
                                    parent_iid = ensure_dir_chain(parent_path)

                            iid = new_iid()
                            path_to_iid[dir_path] = iid
                            self.tree.insert(
                                parent=parent_iid,
                                index="end",
                                iid=iid,
                                text=os.path.basename(dir_path) or dir_path,
                                values=("DIR", os.path.basename(dir_path) or dir_path, dir_path),
                            )
                            return iid

                        inserted = 1  # root already inserted

                        # Insert items
                        for it in items:
                            if it.item_type == "dir":
                                if options.tree_mode:
                                    ensure_dir_chain(it.path)
                                    inserted += 1
                                # flat mode: ignore directories
                                continue

                            # files
                            if options.tree_mode:
                                parent_dir = os.path.dirname(it.path)
                                parent_iid = ensure_dir_chain(parent_dir)
                            else:
                                parent_iid = root_iid

                            self.tree.insert(
                                parent=parent_iid,
                                index="end",
                                iid=new_iid(),
                                text=it.name,
                                values=("FILE", it.name, it.path),
                            )
                            inserted += 1

                        # Open root by default so you see contents
                        self.tree.item(root_iid, open=True)

                        self._preview_loading = False
                        self._set_busy(False)
                        self._preview_count = inserted
                        extra = " (limited)" if len(items) >= max_items else ""
                        self.preview_status.config(text=f"Preview loaded: {inserted} items{extra}.")

                    except Exception as e:
                        self._preview_loading = False
                        self._set_busy(False)
                        self.preview_status.config(text="Preview failed.")
                        messagebox.showerror("Error", f"Preview UI error:\n{str(e)}")

                # Apply once on UI thread (no batching)
                self.after(0, apply_to_ui)

            except Exception as e:
                def err():
                    self._preview_loading = False
                    self._set_busy(False)
                    self.preview_status.config(text="Preview failed.")
                    messagebox.showerror("Error", f"Preview worker error:\n{str(e)}")
                self.after(0, err)

        threading.Thread(target=worker, daemon=True).start()



    # ===== Run Extraction =====
    def on_run(self):
        ok, err = self._validate()
        if not ok:
            messagebox.showerror("Error", err)
            return

        folder = self.folder_path.get().strip()
        save_file = self.save_path.get().strip()

        try:
            options = self.get_extract_options()
        except Exception:
            messagebox.showerror("Error", "Invalid options selected.")
            return

        export_format = self._detect_export_format(save_file)

        self._set_busy(True)
        self.progress_var.set(0)
        self.status_var.set("Starting...")

        def worker():
            try:
                written = export_items(
                    save_file=save_file,
                    export_format=export_format,
                    options=options,
                    progress_cb=self._progress_update_safe,
                )

                def done_ok():
                    self.status_var.set("Done.")
                    self._set_busy(False)
                    messagebox.showinfo(
                        "Success",
                        f"Exported {written} lines/rows.\nFormat: {export_format.value.upper()}\nLocation: {save_file}"
                    )
                self.after(0, done_ok)

            except Exception as e:
                def done_err():
                    self.status_var.set("Failed.")
                    self._set_busy(False)
                    messagebox.showerror("Error", f"An error occurred:\n{str(e)}")
                self.after(0, done_err)

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    App().mainloop()