"""Tkinter GUI for the file sorter."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from .core import (
    FileEntry,
    SortingError,
    move_entries,
    move_group,
    scan_folders,
)
from .settings import (
    DEFAULT_MASKS,
    DEFAULT_SETTINGS_PATH,
    clean_masks,
    load_masks,
    parse_masks,
    save_masks,
)

COLORS = (
    "#D9EAF7",
    "#E2F0D9",
    "#FFF2CC",
    "#FCE4D6",
    "#E4DFEC",
    "#DDEBF7",
    "#E2EFDA",
    "#F8CBAD",
)
STATUS_LABELS = {
    "ready": "Готов",
    "ambiguous": "Несколько",
    "unmatched": "Без совпадения",
}


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, masks: list[str]):
        super().__init__(parent)
        self.title("Настройки масок")
        self.resizable(False, False)
        self.transient(parent)
        self.result: list[str] | None = None

        container = ttk.Frame(self, padding=12)
        container.pack(fill="both", expand=True)
        ttk.Label(
            container,
            text=(
                "%n% заменяется названием подпапки. Остальные символы маски точные. "
                "Новую маску или список через запятую можно ввести при добавлении."
            ),
        ).pack(anchor="w", pady=(0, 8))

        self.listbox = tk.Listbox(
            container,
            width=72,
            height=8,
            exportselection=False,
        )
        self.listbox.pack(fill="both", expand=True)
        for mask in masks:
            self.listbox.insert(tk.END, mask)

        edit_buttons = ttk.Frame(container)
        edit_buttons.pack(fill="x", pady=(8, 8))
        ttk.Button(edit_buttons, text="Добавить", command=self._add_mask).pack(
            side="left"
        )
        ttk.Button(edit_buttons, text="Изменить", command=self._edit_mask).pack(
            side="left", padx=(6, 0)
        )
        ttk.Button(edit_buttons, text="Удалить", command=self._remove_mask).pack(
            side="left", padx=(6, 0)
        )

        buttons = ttk.Frame(container)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="OK", command=self._on_ok).pack(side="right")
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(
            side="right", padx=(0, 6)
        )

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.grab_set()
        self.listbox.focus_set()

    def _add_mask(self) -> None:
        value = simpledialog.askstring(
            "Добавить маски",
            "Введите маску или несколько через запятую:",
            parent=self,
        )
        if not value:
            return
        new_masks = parse_masks(value)
        existing = list(self.listbox.get(0, tk.END))
        for mask in new_masks:
            if mask not in existing:
                self.listbox.insert(tk.END, mask)
                existing.append(mask)

    def _edit_mask(self) -> None:
        selection = self.listbox.curselection()
        if not selection:
            return
        index = selection[0]
        current = self.listbox.get(index)
        value = simpledialog.askstring(
            "Изменить маску",
            "Введите маску или несколько через запятую:",
            initialvalue=current,
            parent=self,
        )
        if value is None:
            return
        new_masks = parse_masks(value)
        self.listbox.delete(index)
        for offset, mask in enumerate(new_masks):
            self.listbox.insert(index + offset, mask)

    def _remove_mask(self) -> None:
        for index in reversed(self.listbox.curselection()):
            self.listbox.delete(index)

    def _on_ok(self) -> None:
        masks = clean_masks(self.listbox.get(0, tk.END))
        if not masks:
            messagebox.showwarning(
                "Настройки масок",
                "Должна быть указана хотя бы одна маска",
                parent=self,
            )
            return
        self.result = masks
        self.destroy()


class GroupPanel(ttk.LabelFrame):
    def __init__(self, parent: tk.Misc, folder_name: str, color: str, on_select, on_move):
        super().__init__(parent, text=folder_name)
        self.folder_name = folder_name
        self.color = color
        self.on_select = on_select
        self.on_move = on_move

        header = ttk.Frame(self)
        header.pack(fill="x", padx=6, pady=(4, 2))
        self.count_var = tk.StringVar(value="0 файлов")
        ttk.Label(header, textvariable=self.count_var).pack(side="left")
        ttk.Button(header, text="Выбрать", command=self.on_select).pack(side="right")
        ttk.Button(header, text="Переместить группу", command=self.on_move).pack(
            side="right", padx=(0, 6)
        )
        self.configure(relief="solid", borderwidth=2)
        self.configure(style=f"{color}.TLabelFrame")

    def set_count(self, count: int) -> None:
        self.count_var.set(f"{count} файл(ов)")


class FileSorterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("File Sorter")
        self.geometry("1100x700")
        self.minsize(800, 500)

        self.source_dir = tk.StringVar()
        self.destination_dir = tk.StringVar()
        self.masks: list[str] = self._load_masks()
        self.scan_result = None
        self.group_panels: dict[str, GroupPanel] = {}
        self.folder_colors: dict[str, str] = {}
        self.selected_files: set[Path] = set()

        self._build_ui()
        self._configure_styles()

    def _load_masks(self) -> list[str]:
        try:
            return load_masks()
        except Exception:
            return list(DEFAULT_MASKS)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        available = set(style.theme_names())
        if "vista" in available:
            style.theme_use("vista")
        elif "clam" in available:
            style.theme_use("clam")

        for index, color in enumerate(COLORS):
            style.configure(f"Group{index}.TLabelFrame", bordercolor=color, relief="solid")
            style.configure(f"Group{index}.TLabel", background=color)

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        folders_frame = ttk.LabelFrame(main, text="Папки", padding=8)
        folders_frame.pack(fill="x", pady=(0, 8))

        ttk.Label(folders_frame, text="Исходная папка:").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        ttk.Entry(folders_frame, textvariable=self.source_dir, width=60).grid(
            row=0, column=1, sticky="ew"
        )
        ttk.Button(folders_frame, text="Обзор…", command=self._choose_source).grid(
            row=0, column=2, padx=(6, 0)
        )

        ttk.Label(folders_frame, text="Папка с подпапками:").grid(
            row=1, column=0, sticky="w", padx=(0, 6), pady=(6, 0)
        )
        ttk.Entry(folders_frame, textvariable=self.destination_dir, width=60).grid(
            row=1, column=1, sticky="ew", pady=(6, 0)
        )
        ttk.Button(
            folders_frame, text="Обзор…", command=self._choose_destination
        ).grid(row=1, column=2, padx=(6, 0), pady=(6, 0))
        folders_frame.columnconfigure(1, weight=1)

        actions = ttk.Frame(main)
        actions.pack(fill="x", pady=(0, 8))
        ttk.Button(actions, text="Сканировать", command=self._scan).pack(side="left")
        ttk.Button(actions, text="Настройки масок", command=self._open_settings).pack(
            side="left", padx=(6, 0)
        )
        ttk.Button(actions, text="Переместить выбранные", command=self._move_selected).pack(
            side="left", padx=(6, 0)
        )
        self.status_var = tk.StringVar(value="Выберите папки и нажмите «Сканировать».")
        ttk.Label(actions, textvariable=self.status_var).pack(side="right")

        content = ttk.PanedWindow(main, orient="horizontal")
        content.pack(fill="both", expand=True)

        files_frame = ttk.LabelFrame(content, text="Файлы", padding=8)
        files_frame.rowconfigure(0, weight=1)
        files_frame.columnconfigure(0, weight=1)

        columns = ("file", "status", "matches", "assigned")
        self.files_tree = ttk.Treeview(files_frame, columns=columns, show="headings")
        self.files_tree.heading("file", text="Файл")
        self.files_tree.heading("status", text="Статус")
        self.files_tree.heading("matches", text="Совпадения")
        self.files_tree.heading("assigned", text="Назначено")
        self.files_tree.column("file", width=320)
        self.files_tree.column("status", width=120, anchor="center")
        self.files_tree.column("matches", width=220)
        self.files_tree.column("assigned", width=160)
        self.files_tree.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            files_frame, orient="vertical", command=self.files_tree.yview
        )
        scrollbar.pack(side="right", fill="y")
        self.files_tree.configure(yscrollcommand=scrollbar.set)
        self.files_tree.bind("<<TreeviewSelect>>", self._on_file_select)
        self.files_tree.bind("<Double-1>", self._on_file_double_click)

        groups_frame = ttk.LabelFrame(content, text="Группы", padding=8)
        self.groups_container = ttk.Frame(groups_frame)
        self.groups_container.pack(fill="both", expand=True)

        content.add(files_frame, weight=3)
        content.add(groups_frame, weight=2)

    def _choose_source(self) -> None:
        path = filedialog.askdirectory(title="Выберите исходную папку")
        if path:
            self.source_dir.set(path)

    def _choose_destination(self) -> None:
        path = filedialog.askdirectory(title="Выберите папку с подпапками")
        if path:
            self.destination_dir.set(path)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self, list(self.masks))
        self.wait_window(dialog)
        if dialog.result is not None:
            self.masks = dialog.result
            try:
                save_masks(self.masks)
            except Exception as exc:
                messagebox.showerror("Ошибка сохранения", str(exc), parent=self)
            if self.scan_result is not None:
                self._scan()

    def _scan(self) -> None:
        source = self.source_dir.get().strip()
        destination = self.destination_dir.get().strip()
        if not source or not destination:
            messagebox.showwarning(
                "Сканирование", "Выберите исходную папку и папку с подпапками", parent=self
            )
            return
        try:
            self.scan_result = scan_folders(source, destination, self.masks)
        except Exception as exc:
            messagebox.showerror("Ошибка сканирования", str(exc), parent=self)
            return
        self.selected_files.clear()
        self._refresh_files()
        self._refresh_groups()
        ready = sum(1 for entry in self.scan_result.files if entry.status == "ready")
        ambiguous = sum(
            1 for entry in self.scan_result.files if entry.status == "ambiguous"
        )
        self.status_var.set(
            f"Найдено файлов: {len(self.scan_result.files)}; готово: {ready}; "
            f"требуют выбора: {ambiguous}."
        )

    def _refresh_files(self) -> None:
        self.files_tree.delete(*self.files_tree.get_children())
        if self.scan_result is None:
            return
        for entry in self.scan_result.files:
            matches = ", ".join(entry.matches) if entry.matches else "—"
            assigned = entry.destination_folder or "—"
            self.files_tree.insert(
                "",
                "end",
                iid=str(entry.path),
                values=(entry.path.name, STATUS_LABELS[entry.status], matches, assigned),
            )
        self._apply_file_colors()

    def _apply_file_colors(self) -> None:
        if self.scan_result is None:
            return
        for entry in self.scan_result.files:
            item = str(entry.path)
            if not self.files_tree.exists(item):
                continue
            if entry.status == "ambiguous":
                color = "#F8D7DA"
            elif entry.status == "unmatched":
                color = "#E2E3E5"
            else:
                folder = entry.destination_folder
                color = self.folder_colors.get(folder, "#FFFFFF")
            self.files_tree.item(item, tags=(color,))
        for color in {self.folder_colors.get(e.destination_folder, "#FFFFFF") for e in self.scan_result.files if e.destination_folder} | {"#F8D7DA", "#E2E3E5"}:
            self.files_tree.tag_configure(color, background=color)

    def _refresh_groups(self) -> None:
        for child in self.groups_container.winfo_children():
            child.destroy()
        self.group_panels.clear()
        self.folder_colors.clear()
        if self.scan_result is None:
            return

        groups: dict[str, list[FileEntry]] = {name: [] for name in self.scan_result.folders}
        for entry in self.scan_result.files:
            if entry.destination_folder:
                groups.setdefault(entry.destination_folder, []).append(entry)

        row = 0
        for index, folder_name in enumerate(self.scan_result.folders):
            entries = groups.get(folder_name, [])
            color = COLORS[index % len(COLORS)]
            self.folder_colors[folder_name] = color
            panel = GroupPanel(
                self.groups_container,
                folder_name,
                color,
                on_select=lambda name=folder_name: self._select_group(name),
                on_move=lambda name=folder_name: self._move_group(name),
            )
            panel.grid(row=row, column=0, sticky="ew", pady=(0, 6))
            panel.set_count(len(entries))
            row += 1
        self.groups_container.columnconfigure(0, weight=1)
        self._apply_file_colors()

    def _selected_entries(self) -> list[FileEntry]:
        if self.scan_result is None:
            return []
        selected = {
            Path(item) for item in self.files_tree.selection() if self.files_tree.exists(item)
        }
        return [entry for entry in self.scan_result.files if entry.path in selected]

    def _on_file_select(self, _event=None) -> None:
        self.selected_files = {
            Path(item) for item in self.files_tree.selection() if self.files_tree.exists(item)
        }

    def _on_file_double_click(self, _event=None) -> None:
        entries = self._selected_entries()
        if len(entries) == 1:
            self._assign_entry(entries[0])

    def _select_group(self, folder_name: str) -> None:
        if self.scan_result is None:
            return
        items = [
            str(entry.path)
            for entry in self.scan_result.files
            if entry.destination_folder == folder_name
        ]
        if items:
            self.files_tree.selection_set(items)
            self.files_tree.focus(items[0])

    def _assign_entry(self, entry: FileEntry) -> None:
        if self.scan_result is None:
            return
        folder = simpledialog.askstring(
            "Назначить папку",
            f"Введите название подпапки для «{entry.path.name}»:\n"
            + "Доступные: " + ", ".join(self.scan_result.folders),
            parent=self,
        )
        if folder is None:
            return
        folder = folder.strip()
        if folder not in self.scan_result.folders:
            messagebox.showwarning(
                "Назначить папку",
                f"Подпапка «{folder}» не найдена",
                parent=self,
            )
            return
        entry.assign(folder)
        self._refresh_files()
        self._refresh_groups()
        self.status_var.set(f"Файл «{entry.path.name}» назначен в «{folder}».")

    def _reset_assignment(self, entry: FileEntry) -> None:
        entry.reset_assignment()
        self._refresh_files()
        self._refresh_groups()

    def _move_selected(self) -> None:
        entries = self._selected_entries()
        if not entries:
            messagebox.showinfo(
                "Перемещение", "Выберите файлы для перемещения", parent=self
            )
            return
        if self.scan_result is None:
            return
        try:
            moved = move_entries(entries, self.scan_result.destination)
        except SortingError as exc:
            messagebox.showerror("Ошибка перемещения", str(exc), parent=self)
            return
        self._scan()
        messagebox.showinfo(
            "Перемещение",
            f"Перемещено файлов: {len(moved)}",
            parent=self,
        )

    def _move_group(self, folder_name: str) -> None:
        if self.scan_result is None:
            return
        try:
            moved = move_group(
                self.scan_result.files, self.scan_result.destination, folder_name
            )
        except SortingError as exc:
            messagebox.showerror("Ошибка перемещения", str(exc), parent=self)
            return
        self._scan()
        messagebox.showinfo(
            "Перемещение группы",
            f"Перемещено файлов в «{folder_name}»: {len(moved)}",
            parent=self,
        )


def main() -> None:
    app = FileSorterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
