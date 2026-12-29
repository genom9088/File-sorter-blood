"""Folder scanning and file moving operations."""

from __future__ import annotations

import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .matching import find_matching_folders, normalize_masks


class SortingError(Exception):
    """Raised when a requested sorting operation cannot be completed safely."""


@dataclass
class FileEntry:
    path: Path
    matches: tuple[str, ...] = ()
    assigned_folder: str | None = None
    manual_assignment: bool = False

    @property
    def destination_folder(self) -> str | None:
        if self.manual_assignment:
            return self.assigned_folder
        if len(self.matches) == 1:
            return self.matches[0]
        return None

    @property
    def status(self) -> str:
        if self.manual_assignment:
            return "ready" if self.assigned_folder else "unmatched"
        if len(self.matches) == 1:
            return "ready"
        if len(self.matches) > 1:
            return "ambiguous"
        return "unmatched"

    def assign(self, folder_name: str) -> None:
        if not folder_name:
            raise ValueError("Папка назначения не указана")
        self.assigned_folder = folder_name
        self.manual_assignment = True

    def reset_assignment(self) -> None:
        self.assigned_folder = None
        self.manual_assignment = False


@dataclass
class ScanResult:
    source: Path
    destination: Path
    folders: tuple[str, ...]
    files: list[FileEntry]


def scan_folders(
    source: str | Path,
    destination: str | Path,
    masks: Iterable[str] | str,
) -> ScanResult:
    source = Path(source).expanduser()
    destination = Path(destination).expanduser()
    masks = normalize_masks(masks)

    if not source.is_dir():
        raise SortingError(f"Исходная папка не существует: {source}")
    if not destination.is_dir():
        raise SortingError(f"Папка назначения не существует: {destination}")
    if not masks:
        raise SortingError("Настройте хотя бы одну маску")

    folder_names = tuple(
        sorted(
            (path.name for path in destination.iterdir() if path.is_dir()),
            key=str.casefold,
        )
    )
    source_files = sorted(
        (path for path in source.iterdir() if path.is_file()),
        key=lambda path: path.name.casefold(),
    )

    files = [
        FileEntry(
            path=path,
            matches=tuple(find_matching_folders(path.name, folder_names, masks)),
        )
        for path in source_files
    ]
    return ScanResult(source, destination, folder_names, files)


def move_entries(
    entries: Iterable[FileEntry],
    destination: str | Path,
    overwrite: bool = False,
) -> list[Path]:
    """Move ready entries after validating the complete operation.

    No file is moved if any entry is unassigned, ambiguous, missing, or would
    overwrite an existing file.
    """
    entries = list(entries)
    if not entries:
        return []

    destination = Path(destination).expanduser()
    operations: list[tuple[FileEntry, Path]] = []
    targets: set[Path] = set()

    for entry in entries:
        folder_name = entry.destination_folder
        if not folder_name:
            raise SortingError(
                f"Файл «{entry.path.name}» заблокирован: назначьте папку вручную"
            )
        if not entry.path.is_file():
            raise SortingError(f"Файл не существует: {entry.path}")

        folder_path = destination / folder_name
        if not folder_path.is_dir():
            raise SortingError(f"Подпапка не существует: {folder_path}")

        target = folder_path / entry.path.name
        if entry.path.resolve() == target.resolve():
            continue
        target_key = target.resolve()
        if target_key in targets:
            raise SortingError(f"Несколько файлов имеют один путь назначения: {target}")
        if target.exists() and not overwrite:
            raise SortingError(f"Файл уже существует: {target}")
        targets.add(target_key)
        operations.append((entry, target))

    moved: list[Path] = []
    for entry, target in operations:
        shutil.move(str(entry.path), str(target))
        moved.append(target)
    return moved


def move_group(
    entries: Iterable[FileEntry],
    destination: str | Path,
    folder_name: str,
    overwrite: bool = False,
) -> list[Path]:
    entries = list(entries)
    group = [entry for entry in entries if entry.destination_folder == folder_name]
    if not group:
        raise SortingError(f"В группе «{folder_name}» нет готовых файлов")
    return move_entries(group, destination, overwrite=overwrite)
