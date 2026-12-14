#!/usr/bin/env python3
"""Tests for kdp-preflight.py.

Run from this directory: python3 -m unittest test_kdp_preflight -v
The hyphenated filename (matching build-book.py) is loaded by path.
"""

import importlib.util
import pathlib
import unittest

_spec = importlib.util.spec_from_file_location(
    "kdp_preflight", pathlib.Path(__file__).with_name("kdp-preflight.py")
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

build_checklist = _mod.build_checklist
cover_size_in = _mod.cover_size_in
effective_pages = _mod.effective_pages
gutter_guidance = _mod.gutter_guidance
main = _mod.main
parse_trim = _mod.parse_trim
spine_width_in = _mod.spine_width_in


class SpineTests(unittest.TestCase):
    def test_white_200_pages(self):
        self.assertAlmostEqual(spine_width_in(200, "white"), 0.4504, places=6)

    def test_cream_300_pages(self):
        self.assertAlmostEqual(spine_width_in(300, "cream"), 0.75, places=6)

    def test_premium_color(self):
        self.assertAlmostEqual(
            spine_width_in(300, "premium-color"), 0.7041, places=6
        )

    def test_groundwood_and_standard_color(self):
        self.assertAlmostEqual(spine_width_in(100, "groundwood"), 0.235, places=6)
        self.assertAlmostEqual(
            spine_width_in(100, "standard-color"), 0.2252, places=6
        )

    def test_odd_pages_round_up_to_even(self):
        self.assertEqual(effective_pages(201), 202)
        self.assertAlmostEqual(
            spine_width_in(201, "white"), spine_width_in(202, "white"), places=9
        )

    def test_out_of_range_pages_rejected(self):
        for pages in (0, 23, 829, 2000):
            with self.assertRaises(ValueError):
                spine_width_in(pages, "white")

    def test_unknown_paper_rejected(self):
        with self.assertRaises(ValueError):
            spine_width_in(200, "glossy")


class GutterTests(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(gutter_guidance(24)["gutter_min_in"], 0.375)
        self.assertEqual(gutter_guidance(150)["gutter_min_in"], 0.375)
        self.assertEqual(gutter_guidance(151)["gutter_min_in"], 0.5)
        self.assertEqual(gutter_guidance(300)["gutter_min_in"], 0.5)
        self.assertEqual(gutter_guidance(301)["gutter_min_in"], 0.625)
        self.assertEqual(gutter_guidance(500)["gutter_min_in"], 0.625)
        self.assertEqual(gutter_guidance(501)["gutter_min_in"], 0.75)
        self.assertEqual(gutter_guidance(700)["gutter_min_in"], 0.75)
        self.assertEqual(gutter_guidance(701)["gutter_min_in"], 0.875)
        self.assertEqual(gutter_guidance(828)["gutter_min_in"], 0.875)

    def test_outside_margin_depends_on_bleed(self):
        self.assertEqual(gutter_guidance(200)["outside_top_bottom_min_in"], 0.25)
        self.assertEqual(
            gutter_guidance(200, bleed=True)["outside_top_bottom_min_in"], 0.375
        )

    def test_suggested_gutter_is_minimum_plus_eighth(self):
        g = gutter_guidance(200)
        self.assertAlmostEqual(g["gutter_suggested_in"], 0.625, places=6)


class CoverTests(unittest.TestCase):
    def test_full_wrap_6x9_300_white(self):
        cover = cover_size_in(6, 9, 300, "white")
        self.assertAlmostEqual(cover["spine_in"], 0.6756, places=4)
        self.assertAlmostEqual(cover["cover_width_in"], 12.9256, places=4)
        self.assertAlmostEqual(cover["cover_height_in"], 9.25, places=4)
        self.assertTrue(cover["spine_text_allowed"])

    def test_thin_book_no_spine_text(self):
        self.assertFalse(cover_size_in(6, 9, 50, "cream")["spine_text_allowed"])

    def test_parse_trim(self):
        self.assertEqual(parse_trim("6x9"), (6.0, 9.0))
        self.assertEqual(parse_trim("5.5x8.5"), (5.5, 8.5))
        for bad in ("6", "axb", "0x9", ""):
            with self.assertRaises(ValueError):
                parse_trim(bad)


class ChecklistTests(unittest.TestCase):
    def test_checklist_contains_computed_numbers(self):
        text = build_checklist(300, paper="cream", trim="6x9", title="Novel")
        self.assertIn("KDP paperback preflight: Novel", text)
        self.assertIn("0.7500 in", text)          # spine, cream 300 pages
        self.assertIn("13.0000 x 9.2500 in", text)  # full cover
        self.assertIn("- [ ]", text)
        self.assertIn("barcode", text.lower())

    def test_checklist_thin_book_warns_about_spine_text(self):
        text = build_checklist(50, paper="white")
        self.assertIn("No spine text", text)

    def test_cli_spine_and_checklist_exit_zero(self):
        self.assertEqual(main(["spine", "--pages", "200", "--paper", "white"]), 0)
        self.assertEqual(main(["gutter", "--pages", "200", "--json"]), 0)
        self.assertEqual(main(["checklist", "--pages", "200"]), 0)

    def test_cli_bad_pages_exit_two(self):
        self.assertEqual(main(["spine", "--pages", "10"]), 2)


if __name__ == "__main__":
    unittest.main()
