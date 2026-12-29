"""Tests for settings persistence."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from file_sorter.settings import (
    DEFAULT_MASKS,
    clean_masks,
    load_masks,
    parse_masks,
    save_masks,
)


class ParseMasksTests(unittest.TestCase):
    def test_split_by_comma(self) -> None:
        self.assertEqual(parse_masks("%n%, [a.%n%], [%n%]"), ["%n%", "[a.%n%]", "[%n%]"])

    def test_strip_whitespace(self) -> None:
        self.assertEqual(parse_masks("  %n%  ,  [%n%]  "), ["%n%", "[%n%]"])

    def test_empty_parts_removed(self) -> None:
        self.assertEqual(parse_masks("%n%,, [%n%]"), ["%n%", "[%n%]"])

    def test_empty_string(self) -> None:
        self.assertEqual(parse_masks(""), [])


class CleanMasksTests(unittest.TestCase):
    def test_removes_duplicates(self) -> None:
        self.assertEqual(clean_masks(["%n%", "%n%", "[%n%]"]), ["%n%", "[%n%]"])

    def test_removes_empty(self) -> None:
        self.assertEqual(clean_masks(["", "  ", "%n%"]), ["%n%"])

    def test_non_string_raises(self) -> None:
        with self.assertRaises(ValueError):
            clean_masks([123])  # type: ignore


class LoadSaveMasksTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "settings.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_load_missing_returns_default(self) -> None:
        self.assertEqual(load_masks(self.path), list(DEFAULT_MASKS))

    def test_save_and_load(self) -> None:
        masks = ["%n%", "[a.%n%]", "[%n%]"]
        save_masks(masks, self.path)
        self.assertEqual(load_masks(self.path), masks)

    def test_load_dict_format(self) -> None:
        self.path.write_text(json.dumps({"masks": ["%n%", "[%n%]"]}))
        self.assertEqual(load_masks(self.path), ["%n%", "[%n%]"])

    def test_load_list_format(self) -> None:
        self.path.write_text(json.dumps(["%n%", "[%n%]"]))
        self.assertEqual(load_masks(self.path), ["%n%", "[%n%]"])

    def test_load_string_masks(self) -> None:
        self.path.write_text(json.dumps({"masks": "%n%, [%n%]"}))
        self.assertEqual(load_masks(self.path), ["%n%", "[%n%]"])

    def test_load_empty_masks_raises(self) -> None:
        self.path.write_text(json.dumps({"masks": []}))
        with self.assertRaises(ValueError):
            load_masks(self.path)

    def test_load_invalid_json_raises(self) -> None:
        self.path.write_text("not json")
        with self.assertRaises(ValueError):
            load_masks(self.path)

    def test_save_empty_raises(self) -> None:
        with self.assertRaises(ValueError):
            save_masks([], self.path)

    def test_save_creates_directory(self) -> None:
        nested = Path(self.tmp.name) / "sub" / "settings.json"
        save_masks(["%n%"], nested)
        self.assertTrue(nested.exists())


if __name__ == "__main__":
    unittest.main()
