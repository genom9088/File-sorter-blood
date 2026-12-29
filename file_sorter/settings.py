"""Persistent application settings."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

DEFAULT_MASKS = ("%n%",)
DEFAULT_SETTINGS_PATH = Path.home() / ".file_sorter" / "settings.json"


def parse_masks(value: str) -> list[str]:
    return [mask.strip() for mask in value.split(",") if mask.strip()]


def clean_masks(masks: Iterable[str]) -> list[str]:
    result: list[str] = []
    for mask in masks:
        if not isinstance(mask, str):
            raise ValueError("Маска должна быть строкой")
        mask = mask.strip()
        if mask and mask not in result:
            result.append(mask)
    return result


def load_masks(path: Path = DEFAULT_SETTINGS_PATH) -> list[str]:
    path = Path(path)
    if not path.exists():
        return list(DEFAULT_MASKS)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать настройки: {exc}") from exc

    if isinstance(data, dict):
        raw_masks = data.get("masks", [])
    elif isinstance(data, list):
        raw_masks = data
    else:
        raise ValueError("Файл настроек имеет неверный формат")

    if isinstance(raw_masks, str):
        raw_masks = parse_masks(raw_masks)
    if not isinstance(raw_masks, list):
        raise ValueError("Поле masks должно быть списком")

    masks = clean_masks(raw_masks)
    if not masks:
        raise ValueError("Должна быть указана хотя бы одна маска")
    return masks


def save_masks(masks: Iterable[str], path: Path = DEFAULT_SETTINGS_PATH) -> None:
    masks = clean_masks(masks)
    if not masks:
        raise ValueError("Должна быть указана хотя бы одна маска")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"masks": masks}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
