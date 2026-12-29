"""Name normalization and mask-based file/folder matching."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Iterator

PLACEHOLDER = "%n%"
_LETTER = r"[^\W\d_]"


def normalize_name(value: str) -> str:
    """Apply the normalization rules shared by file, folder names and masks."""
    return value.replace("_", " ").replace(".", "")


def normalize_masks(masks: Iterable[str] | str) -> tuple[str, ...]:
    if isinstance(masks, str):
        masks = masks.split(",")
    return tuple(mask.strip() for mask in masks if mask.strip())


def _compile_mask(mask: str, folder_name: str) -> re.Pattern[str] | None:
    normalized_mask = normalize_name(mask)
    normalized_folder = normalize_name(folder_name)
    if not normalized_mask or not normalized_folder:
        return None

    parts = normalized_mask.split(PLACEHOLDER)
    pattern = re.escape(parts[0])
    for part in parts[1:]:
        pattern += re.escape(normalized_folder) + re.escape(part)

    return re.compile(
        rf"(?<!{_LETTER}){pattern}(?!{_LETTER})",
        re.IGNORECASE,
    )


def file_name_candidates(file_name: str) -> Iterator[str]:
    """Yield normalized full names and stems so extensions do not hide matches."""
    full_name = normalize_name(file_name)
    yield full_name

    stem, _ = os.path.splitext(file_name)
    normalized_stem = normalize_name(stem)
    if normalized_stem != full_name:
        yield normalized_stem


def matches_mask(file_name: str, folder_name: str, mask: str) -> bool:
    """Return whether a file name matches one folder mask.

    File names, folder names and mask literal parts are all normalized
    (underscore to space, dot removed) before matching. The complete mask
    occurrence must be bounded by non-letter characters. Matching is
    case-insensitive and literal mask characters are regex-escaped.
    """
    pattern = _compile_mask(mask, folder_name)
    if pattern is None:
        return False
    return any(pattern.search(candidate) for candidate in file_name_candidates(file_name))


def find_matching_folders(
    file_name: str,
    folder_names: Iterable[str],
    masks: Iterable[str] | str,
) -> list[str]:
    masks = normalize_masks(masks)
    if not masks:
        return []
    return [
        folder_name
        for folder_name in folder_names
        if any(matches_mask(file_name, folder_name, mask) for mask in masks)
    ]
