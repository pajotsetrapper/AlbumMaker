from __future__ import annotations

import unittest

from PIL import Image

from albummaker.print_album import (
    BLURB_PAGE_POINTS,
    _SRGB_ICC,
    STYLES,
    _draw_title_page,
    build_parser,
    export_album,
)
from tests.helpers import TempDirMixin, make_jpeg, write_json


class PrintAlbumTests(TempDirMixin, unittest.TestCase):
    def test_export_contains_favourites_pages_maps_covers_and_exact_blurb_geometry(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00", (50.0, 4.0))
        make_jpeg(photos / "hidden.jpg", "2024:05:01 10:00:00", (50.1, 4.1))
        second = make_jpeg(photos / "second.jpg", "2024:05:02 09:00:00", (51.0, 5.0))
        with Image.open(second) as image:
            image.save(second, "JPEG", exif=image.info["exif"], icc_profile=_SRGB_ICC)
        write_json(photos / "trip_content.json", {
            "title": "Belgian Weekend",
            "subtitle": "A little road trip",
            "cover": "second.jpg",
            "days": {
                "2024-05-01": {"title": "First day", "description": "We followed the coast."},
                "2024-05-02": {"title": "Second day", "description": "A quiet morning in town."},
            },
            "photos": {
                "first.jpg": {"favorite": True, "caption": "The coast " + "and one more detail. " * 120},
                "hidden.jpg": {"favorite": True, "hidden": True},
                "second.jpg": {"favorite": True, "caption": "Morning light"},
            },
        })
        output = root / "print"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--template", "journal",
            "--no-date-check", "--no-gpx", "--no-places", "--dpi", "150",
            "--blurb-spine-width-pt", "4",
        ])

        favourite_count, page_count = export_album(args)

        self.assertEqual(favourite_count, 2)
        self.assertEqual(page_count, 20)
        self.assertEqual(page_count % 2, 0)
        with Image.open(output / "pages" / "page-001.jpg") as page:
            self.assertEqual(page.size, (1500, 1200))
            self.assertEqual(page.info["dpi"], (150, 150))
            self.assertTrue(page.info.get("icc_profile"))
        interior = (output / "blurb-interior.pdf").read_bytes()
        self.assertIn(f"/Count {page_count}".encode("ascii"), interior)
        self.assertIn(b"/MediaBox [0 0 693 594]", interior)
        cover = (output / "blurb-cover.pdf").read_bytes()
        self.assertIn(b"/MediaBox [0 0 1390 594]", cover)
        self.assertTrue((output / "covers" / "front.jpg").is_file())
        self.assertTrue((output / "covers" / "back.jpg").is_file())
        export_info = (output / "EXPORT-INFO.txt").read_text(encoding="utf-8")
        self.assertIn("journal", export_info)
        self.assertIn("Lined notes pages added for Blurb's 20-page minimum: 13", export_info)
        self.assertFalse(any(path.name.startswith(".pdf-page-") for path in (output / "pages").iterdir()))

    def test_print_themes_render_distinct_page_palettes(self):
        signatures = set()
        for style in STYLES.values():
            canvas = Image.new("RGB", (800, 640), style.paper)
            _draw_title_page(canvas, "Theme", "", [], style, 2)
            signatures.add(canvas.getpixel((400, 500)))
            canvas.close()
        self.assertEqual(len(signatures), 4)

    def test_blurb_page_size_is_the_verified_standard_landscape_size(self):
        self.assertEqual(BLURB_PAGE_POINTS, (693, 594))


if __name__ == "__main__":
    unittest.main()
