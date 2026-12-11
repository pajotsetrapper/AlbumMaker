from __future__ import annotations

import contextlib
import io
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from albummaker.print_album import (
    PagePlan,
    SpreadPlan,
    StoryPlan,
    _pdf_text,
    _resolution_notes,
    _resolution_report,
    _write_image_pdf,
    build_parser,
    export_album,
)
from tests.helpers import TempDirMixin, make_jpeg, write_json


def check_xref(data: bytes) -> int:
    """Every xref entry must point at its own 'N 0 obj'; returns the object count."""
    start = int(re.search(rb"startxref\n(\d+)\n%%EOF", data).group(1))
    assert data[start:start + 4] == b"xref"
    header = re.match(rb"xref\n0 (\d+)\n", data[start:])
    count = int(header.group(1))
    entries = data[start + header.end():].split(b"\n")[1:count]   # skip the free entry
    for number, entry in enumerate(entries, 1):
        offset = int(entry[:10])
        assert data[offset:].startswith(f"{number} 0 obj".encode()), number
    return count


class PdfWriterTests(TempDirMixin, unittest.TestCase):
    def pages(self, root: Path, count: int = 2):
        paths = []
        for index in range(count):
            path = root / f"p{index}.jpg"
            Image.new("RGB", (40, 30), (index * 60, 80, 120)).save(path)
            paths.append((path, (200.0, 150.0)))
        return paths

    def test_the_pdf_has_a_valid_cross_reference_table(self):
        root = self.make_tmp()
        out = root / "a.pdf"
        _write_image_pdf(out, self.pages(root, 3), "Zomer", 9)
        data = out.read_bytes()
        self.assertEqual(check_xref(data), 3 + 3 * 3 + 1)   # catalog, pages, 3 x 3, info, free entry
        self.assertIn(b"/Count 3", data)

    def test_pages_get_trim_and_bleed_boxes_when_there_is_bleed(self):
        root = self.make_tmp()
        out = root / "a.pdf"
        _write_image_pdf(out, self.pages(root, 1), "", 9)
        data = out.read_bytes()
        self.assertIn(b"/MediaBox [0 0 200 150]", data)
        self.assertIn(b"/BleedBox [0 0 200 150]", data)
        self.assertIn(b"/TrimBox [9 9 191 141]", data)

    def test_no_boxes_without_bleed(self):
        root = self.make_tmp()
        out = root / "a.pdf"
        _write_image_pdf(out, self.pages(root, 1))
        data = out.read_bytes()
        self.assertNotIn(b"/TrimBox", data)
        self.assertNotIn(b"/BleedBox", data)

    def test_document_information_names_the_title_and_producer(self):
        root = self.make_tmp()
        out = root / "a.pdf"
        _write_image_pdf(out, self.pages(root, 1), "Coppens (Far West)")
        data = out.read_bytes()
        self.assertIn(rb"/Title (Coppens \(Far West\))", data)
        self.assertRegex(data, rb"/Producer \(AlbumMaker [\d.]+\)")
        self.assertRegex(data, rb"/CreationDate \(D:\d{14}Z\)")
        self.assertRegex(data, rb"/Info \d+ 0 R")

    def test_a_non_ascii_title_is_stored_as_utf16(self):
        self.assertEqual(_pdf_text("café – 2026").startswith(b"<feff"), True)
        self.assertEqual(_pdf_text("plain"), b"(plain)")

    def test_creation_date_follows_source_date_epoch(self):
        root = self.make_tmp()
        out = root / "a.pdf"
        with patch.dict("os.environ", {"SOURCE_DATE_EPOCH": "1788000000"}):
            _write_image_pdf(out, self.pages(root, 1))
        self.assertIn(b"/CreationDate (D:20260829", out.read_bytes())


def item(rel: str, width: int, height: int):
    return SimpleNamespace(rel=rel, width=width, height=height)


class ResolutionReportTests(unittest.TestCase):
    def test_effective_dpi_is_the_pixels_over_the_printed_width(self):
        plans = [PagePlan("photos", photos=[
            (item("sharp.jpg", 3000, 2000), "", (0, 0, 1500, 1000)),
            (item("soft.jpg", 600, 400), "", (0, 1000, 1500, 2000)),
        ])]
        report = _resolution_report(plans, 300)
        self.assertEqual([entry[1] for entry in report], ["soft.jpg", "sharp.jpg"])
        self.assertAlmostEqual(report[0][0], 120, delta=0.5)
        self.assertAlmostEqual(report[1][0], 600, delta=0.5)

    def test_the_caption_strip_does_not_count_as_photo(self):
        # a 1500 x 1000 cell holding a 3:2 photo with a 100 px caption strip
        plans = [PagePlan("photos", photos=[(item("a.jpg", 1500, 1000), "x", (0, 0, 1500, 1100))])]
        self.assertAlmostEqual(_resolution_report(plans, 300)[0][0], 300, delta=0.5)

    def test_story_and_spread_photos_are_included_and_counted_once(self):
        photo = item("pano.jpg", 2000, 800)
        story = StoryPlan((10, 10), None, "t", "d", True, None, 20, 30, 0, [], [],
                          photos=[(item("s.jpg", 900, 600), "", (0, 0, 900, 600))])
        spread = SpreadPlan([(photo, "", (0, 0, 4000, 1600))])
        plans = [PagePlan("story", story=story),
                 PagePlan("spread", spread=spread, half=0),
                 PagePlan("spread", spread=spread, half=1)]
        report = _resolution_report(plans, 300)
        self.assertEqual(sorted(entry[1] for entry in report), ["pano.jpg", "s.jpg"])
        self.assertEqual({entry[1]: entry[2] for entry in report}, {"s.jpg": 1, "pano.jpg": 2})

    def test_the_lowest_resolution_of_a_photo_wins(self):
        plans = [
            PagePlan("photos", photos=[(item("a.jpg", 1000, 1000), "", (0, 0, 500, 500))]),
            PagePlan("photos", photos=[(item("a.jpg", 1000, 1000), "", (0, 0, 2000, 2000))]),
        ]
        report = _resolution_report(plans, 300)
        self.assertEqual(len(report), 1)
        self.assertAlmostEqual(report[0][0], 150, delta=0.5)
        self.assertEqual(report[0][2], 2)

    def test_notes_list_the_soft_photos_and_the_threshold(self):
        report = [(120.0, "soft.jpg", 3), (250.0, "ok.jpg", 1)]
        notes = _resolution_notes(report, 200)
        self.assertIn("lowest 120 DPI (soft.jpg, page 3)", notes[0])
        self.assertTrue(any("1 photo(s) print below 200 DPI" in line for line in notes))
        self.assertTrue(any("soft.jpg: 120 DPI on page 3" in line for line in notes))
        self.assertTrue(any("No photo prints below" in line
                            for line in _resolution_notes([(250.0, "ok.jpg", 1)], 200)))
        self.assertEqual(_resolution_notes([], 200), [])


class ExportTests(TempDirMixin, unittest.TestCase):
    def trip(self, small: bool = False):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "a.jpg", "2024:05:01 09:00:00", (50.0, 4.0),
                  size=(150, 100) if small else (1200, 800))
        make_jpeg(photos / "b.jpg", "2024:05:01 10:00:00", (50.1, 4.1), size=(1200, 800))
        write_json(photos / "trip_content.json", {
            "title": "Zomer – café",
            "photos": {"a.jpg": {"favorite": True}, "b.jpg": {"favorite": True}},
        })
        return root, photos

    def args(self, root, photos, name, *extra):
        return build_parser().parse_args([
            "-i", str(photos), "-o", str(root / name), "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "60", "--provider", "fotofabriek",
            "--album-format", "a4-landscape", *extra,
        ])

    def export(self, args):
        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class:
            renderer = renderer_class.return_value.__enter__.return_value
            renderer.render.side_effect = lambda w, h, *a: Image.new("RGB", (w, h), "blue")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = export_album(args)
        return result, output.getvalue()

    def test_the_interior_pdf_has_trim_boxes_a_title_and_a_valid_structure(self):
        root, photos = self.trip()
        _result, _out = self.export(self.args(root, photos, "full"))
        data = (root / "full" / "fotofabriek-interior.pdf").read_bytes()
        check_xref(data)
        self.assertIn(b"/MediaBox [0 0 858.898 612.283]", data)
        self.assertRegex(data, rb"/TrimBox \[8\.5\d+ 8\.5\d+ 850\.\d+ 603\.\d+\]")
        self.assertIn(b"/Title <feff", data)       # the title has non-ASCII characters
        cover = (root / "full" / "fotofabriek-cover.pdf").read_bytes()
        self.assertNotIn(b"/TrimBox", cover)

    def test_a_photo_with_too_few_pixels_is_reported_and_warned_about(self):
        root, photos = self.trip(small=True)
        _result, printed = self.export(self.args(root, photos, "soft", "--min-dpi", "300"))
        info = (root / "soft" / "EXPORT-INFO.txt").read_text(encoding="utf-8")
        self.assertIn("Photo resolution", info)
        self.assertIn("a.jpg", info)
        self.assertIn("may look soft", info)
        self.assertIn("Warning:", printed)
        self.assertIn("a.jpg", printed)

    def test_no_warning_when_the_threshold_is_zero(self):
        root, photos = self.trip(small=True)
        _result, printed = self.export(self.args(root, photos, "quiet", "--min-dpi", "0"))
        self.assertNotIn("Warning:", printed)

    def test_the_inset_note_matches_the_layout(self):
        root, photos = self.trip()
        self.export(self.args(root, photos, "notes"))
        info = (root / "notes" / "EXPORT-INFO.txt").read_text(encoding="utf-8")
        self.assertIn("Interior text is inset at least 20 mm", info)
        self.assertNotIn("text and photos are inset at least 20 mm", info)

    def test_cover_only_makes_the_same_cover_without_drawing_the_interior(self):
        root, photos = self.trip()
        (_count, full_pages), _ = self.export(self.args(root, photos, "full"))
        with patch("albummaker.print_album._render_page") as render_page:
            (_count, cover_pages), _ = self.export(
                self.args(root, photos, "cover", "--cover-only"))
        render_page.assert_not_called()

        cover_dir = root / "cover"
        self.assertEqual(cover_pages, full_pages)
        self.assertTrue((cover_dir / "fotofabriek-cover.pdf").is_file())
        self.assertTrue((cover_dir / "covers" / "front.jpg").is_file())
        self.assertFalse((cover_dir / "fotofabriek-interior.pdf").exists())
        self.assertFalse((cover_dir / "pages").exists())
        box = lambda path: re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", path.read_bytes()).groups()
        self.assertEqual(box(cover_dir / "fotofabriek-cover.pdf"),
                         box(root / "full" / "fotofabriek-cover.pdf"))

    def test_blurb_cover_only_needs_a_spine_width(self):
        root, photos = self.trip()
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(root / "blurb"), "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "60", "--provider", "blurb", "--cover-only",
        ])
        with self.assertRaisesRegex(ValueError, "spine"):
            export_album(args)
        self.assertFalse((root / "blurb").exists())

        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(root / "blurb2"), "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "60", "--provider", "blurb", "--cover-only",
            "--blurb-spine-width-pt", "9",
        ])
        self.export(args)
        self.assertTrue((root / "blurb2" / "blurb-cover.pdf").is_file())
        self.assertFalse((root / "blurb2" / "blurb-interior.pdf").exists())


if __name__ == "__main__":
    unittest.main()
