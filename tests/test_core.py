"""Tests for scanning and moving files."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from file_sorter.core import (
    FileEntry,
    SortingError,
    move_entries,
    move_group,
    scan_folders,
)


class FileEntryTests(unittest.TestCase):
    def test_single_match_is_ready(self) -> None:
        entry = FileEntry(path=Path("file.txt"), matches=("photos",))
        self.assertEqual(entry.status, "ready")
        self.assertEqual(entry.destination_folder, "photos")

    def test_multiple_matches_are_ambiguous(self) -> None:
        entry = FileEntry(path=Path("file.txt"), matches=("photos", "images"))
        self.assertEqual(entry.status, "ambiguous")
        self.assertIsNone(entry.destination_folder)

    def test_no_matches_is_unmatched(self) -> None:
        entry = FileEntry(path=Path("file.txt"))
        self.assertEqual(entry.status, "unmatched")
        self.assertIsNone(entry.destination_folder)

    def test_manual_assignment_overrides(self) -> None:
        entry = FileEntry(path=Path("file.txt"), matches=("photos", "images"))
        entry.assign("images")
        self.assertEqual(entry.status, "ready")
        self.assertEqual(entry.destination_folder, "images")

    def test_reset_assignment(self) -> None:
        entry = FileEntry(path=Path("file.txt"), matches=("photos",))
        entry.assign("other")
        entry.reset_assignment()
        self.assertEqual(entry.status, "ready")
        self.assertEqual(entry.destination_folder, "photos")


class ScanFoldersTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        self.source.mkdir()
        self.destination.mkdir()
        (self.destination / "photos").mkdir()
        (self.destination / "documents").mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_scan_finds_files_and_folders(self) -> None:
        (self.source / "photo.jpg").write_text("data")
        (self.source / "report.pdf").write_text("data")
        result = scan_folders(self.source, self.destination, ["%n%"])
        self.assertEqual(len(result.files), 2)
        self.assertEqual(set(result.folders), {"photos", "documents"})

    def test_scan_matches_files_to_folders(self) -> None:
        (self.source / "photos.jpg").write_text("data")
        (self.source / "documents.pdf").write_text("data")
        result = scan_folders(self.source, self.destination, ["%n%"])
        photo_entry = next(e for e in result.files if e.path.name == "photos.jpg")
        self.assertEqual(photo_entry.matches, ("photos",))
        report_entry = next(e for e in result.files if e.path.name == "documents.pdf")
        self.assertEqual(report_entry.matches, ("documents",))

    def test_missing_source_raises(self) -> None:
        with self.assertRaises(SortingError):
            scan_folders(self.root / "missing", self.destination, ["%n%"])

    def test_missing_destination_raises(self) -> None:
        with self.assertRaises(SortingError):
            scan_folders(self.source, self.root / "missing", ["%n%"])

    def test_no_masks_raises(self) -> None:
        with self.assertRaises(SortingError):
            scan_folders(self.source, self.destination, [])


class MoveEntriesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        self.source.mkdir()
        (self.destination / "photos").mkdir(parents=True)
        (self.destination / "documents").mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _create_file(self, name: str) -> Path:
        path = self.source / name
        path.write_text("data")
        return path

    def test_move_ready_entry(self) -> None:
        path = self._create_file("photo.jpg")
        entry = FileEntry(path=path, matches=("photos",))
        moved = move_entries([entry], self.destination)
        self.assertEqual(len(moved), 1)
        self.assertFalse(path.exists())
        self.assertTrue((self.destination / "photos" / "photo.jpg").exists())

    def test_move_ambiguous_raises(self) -> None:
        path = self._create_file("photo.jpg")
        entry = FileEntry(path=path, matches=("photos", "documents"))
        with self.assertRaises(SortingError):
            move_entries([entry], self.destination)
        self.assertTrue(path.exists())

    def test_move_unmatched_raises(self) -> None:
        path = self._create_file("file.txt")
        entry = FileEntry(path=path)
        with self.assertRaises(SortingError):
            move_entries([entry], self.destination)

    def test_move_manual_assignment(self) -> None:
        path = self._create_file("photo.jpg")
        entry = FileEntry(path=path, matches=("photos", "documents"))
        entry.assign("documents")
        moved = move_entries([entry], self.destination)
        self.assertEqual(len(moved), 1)
        self.assertTrue((self.destination / "documents" / "photo.jpg").exists())

    def test_existing_target_raises(self) -> None:
        path = self._create_file("photo.jpg")
        (self.destination / "photos" / "photo.jpg").write_text("existing")
        entry = FileEntry(path=path, matches=("photos",))
        with self.assertRaises(SortingError):
            move_entries([entry], self.destination)

    def test_overwrite_allowed(self) -> None:
        path = self._create_file("photo.jpg")
        (self.destination / "photos" / "photo.jpg").write_text("existing")
        entry = FileEntry(path=path, matches=("photos",))
        moved = move_entries([entry], self.destination, overwrite=True)
        self.assertEqual(len(moved), 1)
        self.assertEqual(
            (self.destination / "photos" / "photo.jpg").read_text(), "data"
        )

    def test_duplicate_targets_raise(self) -> None:
        path1 = self._create_file("photo.jpg")
        path2 = self.source / "sub" / "photo.jpg"
        path2.parent.mkdir()
        path2.write_text("data2")
        entry1 = FileEntry(path=path1, matches=("photos",))
        entry2 = FileEntry(path=path2, matches=("photos",))
        with self.assertRaises(SortingError):
            move_entries([entry1, entry2], self.destination)


class MoveGroupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        self.source.mkdir()
        (self.destination / "photos").mkdir(parents=True)
        (self.destination / "documents").mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_move_group(self) -> None:
        path1 = self.source / "photo1.jpg"
        path1.write_text("data1")
        path2 = self.source / "photo2.jpg"
        path2.write_text("data2")
        path3 = self.source / "report.pdf"
        path3.write_text("data3")
        entries = [
            FileEntry(path=path1, matches=("photos",)),
            FileEntry(path=path2, matches=("photos",)),
            FileEntry(path=path3, matches=("documents",)),
        ]
        moved = move_group(entries, self.destination, "photos")
        self.assertEqual(len(moved), 2)
        self.assertTrue((self.destination / "photos" / "photo1.jpg").exists())
        self.assertTrue((self.destination / "photos" / "photo2.jpg").exists())
        self.assertTrue(path3.exists())

    def test_move_empty_group_raises(self) -> None:
        with self.assertRaises(SortingError):
            move_group([], self.destination, "photos")


if __name__ == "__main__":
    unittest.main()
