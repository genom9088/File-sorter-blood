"""Tests for name normalization and mask matching."""

from __future__ import annotations

import unittest

from file_sorter.matching import (
    find_matching_folders,
    matches_mask,
    normalize_masks,
    normalize_name,
)


class NormalizeNameTests(unittest.TestCase):
    def test_underscore_becomes_space(self) -> None:
        self.assertEqual(normalize_name("my_file"), "my file")

    def test_dot_is_removed(self) -> None:
        self.assertEqual(normalize_name("file.txt"), "filetxt")

    def test_combined(self) -> None:
        self.assertEqual(normalize_name("my_file.name"), "my filename")


class NormalizeMasksTests(unittest.TestCase):
    def test_string_input(self) -> None:
        self.assertEqual(normalize_masks("%n%, [a.%n%]"), ("%n%", "[a.%n%]"))

    def test_iterable_input(self) -> None:
        self.assertEqual(normalize_masks([" %n% ", "[%n%]"]), ("%n%", "[%n%]"))

    def test_empty_masks_removed(self) -> None:
        self.assertEqual(normalize_masks(["", "  ", "%n%"]), ("%n%",))


class MatchesMaskTests(unittest.TestCase):
    def test_placeholder_matches_whole_folder_name(self) -> None:
        self.assertTrue(matches_mask("photo.jpg", "photo", "%n%"))

    def test_placeholder_does_not_match_substring_of_word(self) -> None:
        self.assertFalse(matches_mask("photography.jpg", "photo", "%n%"))

    def test_placeholder_does_not_match_different_word(self) -> None:
        self.assertFalse(matches_mask("photo.jpg", "photos", "%n%"))

    def test_mask_with_literal_affixes(self) -> None:
        # Mask "a.%n%" is normalized to "a%n%", pattern becomes "aphoto".
        # File "a.photo.jpg" -> full "aphotojpg", stem "a.photo" -> "aphoto".
        self.assertTrue(matches_mask("a.photo.jpg", "photo", "a.%n%"))
        self.assertFalse(matches_mask("photo.jpg", "photo", "a.%n%"))

    def test_bracket_mask(self) -> None:
        # Mask "[%n%]" is normalized to "[%n%]" (no dots/underscores to replace).
        # File "[photo].jpg" -> full "[photo]jpg", stem "[photo]" -> "[photo]".
        self.assertTrue(matches_mask("[photo].jpg", "photo", "[%n%]"))

    def test_case_insensitive(self) -> None:
        self.assertTrue(matches_mask("PHOTO.jpg", "photo", "%n%"))

    def test_underscore_and_dot_normalization(self) -> None:
        self.assertTrue(matches_mask("my_photo.jpg", "my photo", "%n%"))
        self.assertTrue(matches_mask("photo.jpg", "ph.o.to", "%n%"))

    def test_stem_candidate_matches_without_extension(self) -> None:
        self.assertTrue(matches_mask("photo.jpeg", "photo", "%n%"))

    def test_mask_with_underscore(self) -> None:
        # Mask "a_%n%" is normalized to "a %n%", pattern becomes "a photo".
        # File "a_photo.jpg" -> stem "a_photo" -> "a photo".
        self.assertTrue(matches_mask("a_photo.jpg", "photo", "a_%n%"))


class FindMatchingFoldersTests(unittest.TestCase):
    def test_returns_all_matching_folders(self) -> None:
        folders = ["photo", "images", "photo_edit"]
        result = find_matching_folders("photo.jpg", folders, ["%n%"])
        # "photo.jpg" stem "photo" matches "photo" exactly.
        # "photo_edit" normalized is "photo edit" - the file stem "photo"
        # does not contain "photo edit", so it does not match.
        self.assertEqual(result, ["photo"])

    def test_no_masks_returns_empty(self) -> None:
        self.assertEqual(find_matching_folders("photo.jpg", ["photo"], []), [])

    def test_multiple_masks(self) -> None:
        folders = ["photo", "pic"]
        result = find_matching_folders("photo.jpg", folders, ["%n%", "[%n%]"])
        self.assertEqual(result, ["photo"])

    def test_matches_multiple_folders(self) -> None:
        folders = ["photo", "photo_edit", "images"]
        # File "photo_edit.jpg" -> stem "photo_edit" -> normalized "photo edit".
        # Folder "photo" -> "photo" is a whole word in "photo edit".
        # Folder "photo_edit" -> "photo edit" exact match.
        result = find_matching_folders("photo_edit.jpg", folders, ["%n%"])
        self.assertEqual(result, ["photo", "photo_edit"])


if __name__ == "__main__":
    unittest.main()
