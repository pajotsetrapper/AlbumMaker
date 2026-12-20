from __future__ import annotations

import re
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageColor, ImageDraw

from albummaker.model import DayGroup
from albummaker.print_album import (
    _SRGB_ICC,
    STYLES,
    _caption,
    _draw_text,
    _draw_photo_collage,
    _draw_story_page,
    _draw_title_page,
    _emoji_font,
    _fit_contain,
    _photo_area_in_box,
    _photo_collage_layout,
    _plan_photo_pages,
    _plan_photo_page_counts,
    _page_margin,
    _font,
    _minimum_supported_page_count,
    build_parser,
    export_album,
)
from albummaker.print_formats import (
    AlbumFormat,
    DEFAULT_FORMATS,
    album_format,
    cewe_spine_width_mm,
    formats_for_provider,
    fotofabriek_profile_spine_width_mm,
    fotofabriek_spine_width_mm,
)
from albummaker.versatiles import _map_view
from tests.helpers import TempDirMixin, make_jpeg, write_json


def setUpModule():
    # the planner remembers caption layouts; tests that patch text measuring must not see old ones
    from albummaker.print_album import _CAPTION_CACHE
    _CAPTION_CACHE.clear()


def setUp_clear_caption_cache(test):
    from albummaker.print_album import _CAPTION_CACHE
    _CAPTION_CACHE.clear()


class PrintAlbumTests(TempDirMixin, unittest.TestCase):
    def setUp(self):
        setUp_clear_caption_cache(self)

    def test_adjacent_days_without_story_text_share_a_photo_page(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00", size=(240, 320))
        make_jpeg(photos / "second.jpg", "2024:05:02 09:00:00", size=(240, 320))
        write_json(photos / "trip_content.json", {
            "photos": {
                "first.jpg": {"favorite": True},
                "second.jpg": {"favorite": True},
            },
        })
        output = root / "print"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--no-date-check",
            "--no-gpx", "--no-places", "--dpi", "72",
        ])
        collage_batches = []

        real_plan_pages = _plan_photo_pages

        def capture_batch(entries, *args, **kwargs):
            collage_batches.append([item.rel for item, _ in entries])
            return real_plan_pages(entries, *args, **kwargs)

        with patch("albummaker.print_album.VersaTilesRenderer"), patch(
                "albummaker.print_album._plan_photo_pages",
                side_effect=capture_batch):
            export_album(args)

        self.assertEqual(collage_batches[0], ["first.jpg", "second.jpg"])

    def test_export_contains_favourites_pages_maps_covers_and_exact_fotofabriek_geometry(self):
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
            "--provider", "fotofabriek", "--album-format", "a4-landscape",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class:
            renderer = renderer_class.return_value.__enter__.return_value
            renderer.render.side_effect = lambda width, height, *_args: Image.new(
                "RGB", (width, height), (39, 90, 120)
            )
            favourite_count, page_count = export_album(args)

        self.assertEqual(favourite_count, 2)
        self.assertEqual(page_count, 24)
        self.assertEqual(page_count % 2, 0)
        self.assertGreater(renderer.render.call_count, 0)
        with Image.open(output / "pages" / "page-001.jpg") as page:
            self.assertAlmostEqual(page.width / page.height, 303 / 216, delta=0.002)
            self.assertEqual(page.info["dpi"], (150, 150))
            self.assertTrue(page.info.get("icc_profile"))
            theme_pixel = page.getpixel((0, 0))
            self.assertLess(max(abs(a - b) for a, b in zip(theme_pixel, (244, 240, 231))), 10)
            map_pixel = page.getpixel((page.width // 2, page.height * 2 // 3))
            self.assertLess(max(abs(a - b) for a, b in zip(map_pixel, (39, 90, 120))), 25)
        photo_visible = False
        for path in sorted((output / "pages").glob("page-*.jpg")):
            with Image.open(path) as page:
                colors = page.getcolors(page.width * page.height)
                matching_pixels = sum(
                    count for count, color in colors
                    if max(abs(a - b) for a, b in zip(color, (90, 120, 200))) < 20
                )
                if matching_pixels > page.width * page.height * 0.1:
                    photo_visible = True
                    break
        self.assertTrue(photo_visible)
        interior = (output / "fotofabriek-interior.pdf").read_bytes()
        self.assertIn(f"/Count {page_count}".encode("ascii"), interior)
        self.assertIn(b"/MediaBox [0 0 858.898 612.283]", interior)
        cover = (output / "fotofabriek-cover.pdf").read_bytes()
        cover_box = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", cover)
        self.assertAlmostEqual(float(cover_box.group(1)), 646 * 72 / 25.4, places=2)
        self.assertTrue((output / "covers" / "front.jpg").is_file())
        self.assertTrue((output / "covers" / "back.jpg").is_file())
        export_info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
        self.assertIn("journal", export_info)
        self.assertIn("Lined notes pages added to meet Fotofabriek's page-count rules: 20", export_info)
        self.assertIn("© OpenStreetMap contributors", export_info)
        self.assertFalse(any(path.name.startswith(".pdf-page-") for path in (output / "pages").iterdir()))

    def test_fotofabriek_exports_exact_a4_pdfs_and_uses_its_page_minimum(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {
            "title": "Belgian Weekend",
            "photos": {"first.jpg": {"favorite": True}},
        })
        output = root / "fotofabriek"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--provider", "fotofabriek",
            "--album-format", "a4-portrait", "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "150",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer"):
            favourite_count, page_count = export_album(args)

        self.assertEqual(favourite_count, 1)
        self.assertEqual(page_count, 24)
        with Image.open(output / "pages" / "page-001.jpg") as page:
            self.assertAlmostEqual(page.width / page.height, 216 / 303, delta=0.002)
        interior = (output / "fotofabriek-interior.pdf").read_bytes()
        self.assertIn(b"/Count 24", interior)
        self.assertIn(b"/MediaBox [0 0 612.283 858.898]", interior)
        cover = (output / "fotofabriek-cover.pdf").read_bytes()
        cover_box = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", cover)
        self.assertIsNotNone(cover_box)
        self.assertAlmostEqual(float(cover_box.group(1)), 477 * 72 / 25.4, places=2)
        self.assertAlmostEqual(float(cover_box.group(2)), 342 * 72 / 25.4, places=2)
        self.assertTrue((output / "fotofabriek-cover.jpg").is_file())
        export_info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
        self.assertIn("Hardcover A4 staand; 24 pages; standard spine width 6 mm", export_info)
        self.assertIn("Fotofabriek PDF uploader", export_info)

    def test_fotofabriek_exports_softcover_with_softcover_spine_width(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {
            "photos": {"first.jpg": {"favorite": True}},
        })
        output = root / "softcover"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--provider", "fotofabriek",
            "--album-format", "a4-portrait-softcover", "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "72",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer"):
            favourite_count, page_count = export_album(args)

        self.assertEqual((favourite_count, page_count), (1, 24))
        interior = (output / "fotofabriek-interior.pdf").read_bytes()
        self.assertIn(b"/MediaBox [0 0 612.283 858.898]", interior)
        cover = (output / "fotofabriek-cover.pdf").read_bytes()
        cover_box = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", cover)
        self.assertIsNotNone(cover_box)
        self.assertAlmostEqual(float(cover_box.group(1)), 429 * 72 / 25.4, places=2)
        self.assertAlmostEqual(float(cover_box.group(2)), 303 * 72 / 25.4, places=2)
        export_info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
        self.assertIn(
            "Selected softcover format: Softcover A4 staand; 24 pages; "
            "standard spine width 3 mm",
            export_info,
        )

    def test_cewe_exports_template_geometry_and_exact_spine_width(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {
            "photos": {"first.jpg": {"favorite": True}},
        })
        output = root / "cewe"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--provider", "cewe",
            "--no-date-check", "--no-gpx", "--no-places", "--dpi", "60",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer"):
            self.assertEqual(export_album(args), (1, 26))

        interior = (output / "cewe-interior.pdf").read_bytes()
        self.assertIn(b"/Count 26", interior)
        self.assertIn(b"/MediaBox [0 0 581.102 765.354]", interior)
        cover = (output / "cewe-cover.pdf").read_bytes()
        cover_box = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", cover)
        self.assertIsNotNone(cover_box)
        self.assertAlmostEqual(float(cover_box.group(1)), 427 * 72 / 25.4, places=2)
        self.assertAlmostEqual(float(cover_box.group(2)), 275 * 72 / 25.4, places=2)
        export_info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
        self.assertIn("template spine width 7 mm", export_info)
        self.assertIn("Direct PDF upload/import acceptance by CEWE has not been verified", export_info)
        self.assertTrue((output / "cewe-cover.jpg").is_file())

    def test_a4_landscape_page_preview_matches_pdf_geometry(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {
            "photos": {"first.jpg": {"favorite": True}},
        })
        output = root / "a4-landscape"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--provider", "fotofabriek",
            "--album-format", "a4-landscape", "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "60",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer"):
            export_album(args)

        with Image.open(output / "pages" / "page-001.jpg") as page:
            self.assertAlmostEqual(page.width / page.height, 303 / 216, delta=0.003)

    def test_photo_page_uses_nearly_the_whole_page_without_a_picture_frame(self):
        canvas = Image.new("RGB", (800, 640), "white")
        style = STYLES["journal"]
        item = SimpleNamespace(width=3, height=2)
        with patch("albummaker.print_album._photo_image",
                   return_value=Image.new("RGB", (700, 500), "red")) as photo_image:
            count, remainders = _draw_photo_collage(
                canvas, [(item, "")], style, "journal", exact_count=1
            )

        requested_size = photo_image.call_args.args[1]
        self.assertGreater(requested_size[0], canvas.width * 0.9)
        self.assertGreater(requested_size[1], canvas.height * 0.8)
        self.assertEqual(count, 1)
        self.assertEqual(remainders, [])
        self.assertEqual(canvas.getpixel((canvas.width // 2, canvas.height // 2)), (255, 0, 0))
        canvas.close()

    def test_collage_adapts_to_photo_aspect_ratios(self):
        canvas = Image.new("RGB", (800, 640), "white")
        entries = [(SimpleNamespace(width=3, height=4), "") for _ in range(4)]
        count, boxes = _photo_collage_layout(entries, canvas.width, canvas.height)
        coverage = sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in boxes)

        with patch("albummaker.print_album._photo_image",
                   side_effect=lambda _item, size, _background:
                   Image.new("RGB", size, "blue")) as photo_image:
            drawn_count, _ = _draw_photo_collage(
                canvas, entries, STYLES["scrapbook"], "scrapbook"
            )

        self.assertEqual(drawn_count, count)
        self.assertGreater(count, 1)
        self.assertGreater(coverage, canvas.width * canvas.height * 0.7)
        for x1, y1, x2, y2 in boxes:
            self.assertAlmostEqual((x2 - x1) / (y2 - y1), 0.75, delta=0.01)
        self.assertEqual(photo_image.call_count, count)
        canvas.close()

    def test_too_small_last_collage_photo_is_deferred_to_its_own_page(self):
        entries = [
            (SimpleNamespace(width=3, height=2), ""),
            (SimpleNamespace(width=1, height=10), ""),
        ]
        used, boxes = _photo_collage_layout(entries, 800, 250, max_photos=3)
        deferred, deferred_boxes = _photo_collage_layout(entries[used:], 800, 640)

        self.assertEqual(used, 1)
        self.assertEqual(len(boxes), 1)
        self.assertEqual(deferred, 1)
        first_page_area = sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in boxes)
        next_page_area = sum(
            (x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in deferred_boxes
        )
        self.assertGreater(next_page_area, first_page_area / 3)

    def test_wide_and_standard_photo_stack_to_one_clean_block(self):
        entries = [
            (SimpleNamespace(width=12, height=5), ""),
            (SimpleNamespace(width=3, height=2), ""),
        ]
        count, boxes = _photo_collage_layout(
            entries, 800, 800, exact_count=2, allow_fallback=False
        )

        self.assertEqual(count, 2)
        # Stacked at equal width: shared left and right edges, no ragged side.
        self.assertEqual((boxes[0][0], boxes[0][2]), (boxes[1][0], boxes[1][2]))
        covered = sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in boxes)
        self.assertGreater(covered, 800 * 800 * 0.88)

    def test_photo_page_planner_uses_a_later_photo_to_fill_the_last_open_area(self):
        entries = [
            (SimpleNamespace(width=46, height=100), ""),
            (SimpleNamespace(width=22, height=10), ""),
            (SimpleNamespace(width=22, height=10), ""),
            (SimpleNamespace(width=2, height=1), ""),
        ]

        placed, _ = _photo_collage_layout(entries, 960, 768)
        self.assertEqual(_plan_photo_page_counts(entries, 960, 768), [4])
        self.assertEqual(placed, 4)

    def test_planner_can_make_a_later_portrait_the_lead_photo(self):
        entries = [
            (SimpleNamespace(width=22, height=10), ""),
            (SimpleNamespace(width=3, height=2), ""),
            (SimpleNamespace(width=46, height=100), ""),
        ]
        page_area = 958 * 766
        count, boxes = _photo_collage_layout(
            entries, 960, 768, exact_count=3,
            minimum_photo_area=page_area * 0.1, allow_fallback=False,
        )
        areas = [
            _photo_area_in_box(ratio, box) for ratio, box in zip((2.2, 1.5, 0.46), boxes)
        ]

        self.assertEqual(count, 3)
        self.assertEqual(_plan_photo_page_counts(entries, 960, 768), [3])
        self.assertGreater(sum(areas), page_area * 0.85)
        self.assertGreaterEqual(min(areas), page_area * 0.1)

    def test_three_wide_photos_align_the_collage_outer_edges(self):
        entries = [(SimpleNamespace(width=22, height=10), "") for _ in range(3)]
        page_area = 998 * 598
        count, boxes = _photo_collage_layout(
            entries, 1000, 600, exact_count=3,
            minimum_photo_area=page_area * 0.1, allow_fallback=False,
        )

        self.assertEqual(count, 3)
        self.assertEqual(boxes[0][0], boxes[1][0])
        self.assertEqual(boxes[0][2], boxes[2][2])
        self.assertLess(boxes[1][2], boxes[2][0])
        self.assertGreaterEqual(
            min(_photo_area_in_box(2.2, box) for box in boxes),
            page_area * 0.1,
        )

    def test_photo_page_planner_defers_a_companion_that_would_be_too_small(self):
        entries = [
            (SimpleNamespace(width=3, height=2), ""),
            (SimpleNamespace(width=1, height=10), ""),
        ]

        self.assertEqual(_plan_photo_page_counts(entries, 800, 250), [1, 1])

    def test_collage_rejects_a_photo_too_small_for_the_full_page(self):
        canvas = Image.new("RGB", (1200, 900), "white")
        entries = [
            (SimpleNamespace(width=22, height=10), ""),
            (SimpleNamespace(width=3, height=10), ""),
        ]
        with patch("albummaker.print_album._photo_image",
                   side_effect=lambda _item, size, _background:
                   Image.new("RGB", size, "blue")) as photo_image:
            count, _ = _draw_photo_collage(
                canvas, entries, STYLES["journal"], "journal",
                (0, 0, 600, 600),
                minimum_photo_area=canvas.width * canvas.height * 0.1,
            )

        self.assertEqual(count, 1)
        self.assertEqual(photo_image.call_count, 1)
        canvas.close()

    def test_rendered_collage_uses_planner_minimum_photo_area_without_fallback(self):
        entries = [
            (SimpleNamespace(width=22, height=10), ""),
            (SimpleNamespace(width=3, height=2), ""),
            (SimpleNamespace(width=46, height=100), ""),
        ]
        page_area = 958 * 766
        canvas = Image.new("RGB", (960, 768), "white")
        with patch("albummaker.print_album._photo_image",
                   side_effect=lambda *args: Image.new("RGB", args[1], "blue")) as photo_image:
            count, _ = _draw_photo_collage(
                canvas, entries, STYLES["journal"], "journal",
                exact_count=3, minimum_photo_area=page_area * 0.1,
                allow_fallback=False,
            )

        self.assertEqual(count, 3)
        rendered_areas = [
            size[0] * size[1] for size in
            (call.args[1] for call in photo_image.call_args_list)
        ]
        self.assertGreaterEqual(min(rendered_areas), page_area * 0.1)
        canvas.close()

    def test_collage_rejects_a_too_small_lead_photo(self):
        entries = [
            (SimpleNamespace(width=1, height=10), ""),
            (SimpleNamespace(width=22, height=10), ""),
        ]

        count, _ = _photo_collage_layout(
            entries, 1200, 900, minimum_photo_area=1200 * 900 * 0.1
        )

        self.assertEqual(count, 1)

    def test_photo_collage_preserves_aspect_ratio_and_story_page_reuses_space(self):
        source = Image.new("RGB", (4, 2), "red")
        fitted = _fit_contain(source, (100, 100), "white")
        self.assertEqual(fitted.getpixel((50, 0)), (255, 255, 255))
        self.assertEqual(fitted.getpixel((50, 50)), (255, 0, 0))
        source.close()
        fitted.close()

        canvas = Image.new("RGB", (1500, 1200), "white")
        day = DayGroup("2024-05-01", datetime(2024, 5, 1))
        item = SimpleNamespace(width=3, height=2)
        with patch("albummaker.print_album._photo_image",
                   side_effect=lambda _item, size, _background:
                   Image.new("RGB", size, "green")) as photo_image:
            _draw_story_page(canvas, day, "A day", "A short story.",
                             STYLES["journal"],
                             favourite_items=[(item, "") for _ in range(6)],
                             theme="journal")
        self.assertGreaterEqual(photo_image.call_count, 1)
        self.assertLessEqual(photo_image.call_count, 3)
        self.assertLess(_page_margin(canvas.width), canvas.width * 0.03)
        canvas.close()

    def test_too_small_story_photo_is_deferred_to_photo_pages(self):
        canvas = Image.new("RGB", (1500, 1200), "white")
        day = DayGroup("2024-05-01", datetime(2024, 5, 1))
        item = SimpleNamespace(width=1, height=20)
        with patch("albummaker.print_album._photo_image") as photo_image:
            _draw_story_page(
                canvas, day, "A day", "A short story.", STYLES["journal"],
                favourite_items=[(item, "")],
            )

        self.assertEqual(canvas.info["photos-used"], 0)
        photo_image.assert_not_called()
        canvas.close()

    def test_near_fit_story_text_compacts_to_avoid_a_sparse_continuation(self):
        canvas = Image.new("RGB", (1500, 1200), "white")
        day = DayGroup("2024-05-01", datetime(2024, 5, 1))
        description = "compact me"

        def wrap(*args):
            text = args[1]
            return ["story line"] * 28 if text == description else [text]

        with patch("albummaker.print_album._wrap", side_effect=wrap), \
                patch("albummaker.print_album._draw_map"):
            remaining = _draw_story_page(
                canvas, day, "A day", description, STYLES["journal"]
            )

        self.assertEqual(remaining, [])
        canvas.close()

    def test_photo_pages_let_pictures_closer_to_the_edge_than_text(self):
        from albummaker.print_album import PageGeometry, _plan_photo_pages
        geometry = PageGeometry(size=(1000, 700), text_inset=100, photo_inset=40, gap=10,
                                bleed=10, gutter=20)
        entries = [(SimpleNamespace(width=3, height=2), "") for _ in range(2)]
        pages = _plan_photo_pages(entries, geometry, "journal", spreads=False)

        for right_page in (False, True):
            offset_x, offset_y = geometry.photo_origin(right_page)
            boxes = [(b[0] + offset_x, b[1] + offset_y, b[2] + offset_x, b[3] + offset_y)
                     for page in pages for _i, _c, b in page.photos]
            self.assertTrue(boxes)
            self.assertLess(min(box[0] for box in boxes), geometry.text_inset)
            self.assertGreaterEqual(min(box[1] for box in boxes), geometry.photo_inset)
            self.assertLessEqual(max(box[3] for box in boxes), 700 - geometry.photo_inset)
            # Extra paper on the binding side: right edge on a left page,
            # left edge on a right page.
            if right_page:
                self.assertGreaterEqual(min(b[0] for b in boxes),
                                        geometry.photo_inset + geometry.gutter)
                self.assertLessEqual(max(b[2] for b in boxes), 1000 - geometry.photo_inset)
            else:
                self.assertGreaterEqual(min(b[0] for b in boxes), geometry.photo_inset)
                self.assertLessEqual(max(b[2] for b in boxes),
                                     1000 - geometry.photo_inset - geometry.gutter)

    def _gradient_photo(self, path, size):
        image = Image.new("RGB", size)
        pixels = image.load()
        for x in range(size[0]):
            shade = int(255 * x / (size[0] - 1))
            for y in range(size[1]):
                pixels[x, y] = (shade, 128, 255 - shade)
        image.save(path, quality=100, subsampling=0)

    def test_double_pages_start_on_left_pages_in_a_planned_album(self):
        from albummaker.print_album import PageGeometry, _plan_photo_pages
        geometry = PageGeometry(size=(1000, 700), text_inset=100, photo_inset=40, gap=10,
                                bleed=10, gutter=20)
        wide = SimpleNamespace(width=26, height=10)
        normal = SimpleNamespace(width=3, height=2)
        entries = [(wide, ""), (normal, ""), (normal, ""), (normal, ""), (wide, "")]
        for first_page in (2, 3):
            pages = _plan_photo_pages(entries, geometry, "journal", first_page)
            for offset, page in enumerate(pages):
                number = first_page + offset
                if page.kind == "spread" and page.half == 0:
                    self.assertEqual(number % 2, 0)
                    self.assertIs(pages[offset + 1].spread, page.spread)
                    self.assertEqual(pages[offset + 1].half, 1)

    def test_a_panorama_continues_seamlessly_across_the_fold(self):
        from albummaker.print_album import (
            PageGeometry, PagePlan, SpreadPlan, _render_page,
        )
        root = self.make_tmp()
        path = root / "pano.jpg"
        self._gradient_photo(path, (900, 300))
        geometry = PageGeometry(size=(500, 360), text_inset=60, photo_inset=30, gap=6,
                                bleed=10, gutter=10)
        trim_w, trim_h = geometry.trim_size
        item = SimpleNamespace(width=900, height=300, path=path)
        margin = geometry.photo_margin
        box = (trim_w - 360, 40, trim_w + 360, 280)  # crosses the fold (x = trim_w)
        spread = SpreadPlan([(item, "", (box[0] - margin, box[1] - margin,
                                         box[2] - margin, box[3] - margin))])
        style = STYLES["journal"]
        cache = {}
        with patch("albummaker.print_album.open_upright",
                   side_effect=lambda *a, **k: (Image.open(path).convert("RGB"), None)):
            left = _render_page(PagePlan("spread", spread=spread, half=0), geometry, style,
                                "journal", None, 150, "", "", [], 2, cache)
            right = _render_page(PagePlan("spread", spread=spread, half=1), geometry, style,
                                 "journal", None, 150, "", "", [], 3, cache)

        self.assertEqual(cache, {})
        y = 20 + geometry.bleed + 100
        last_left = left.getpixel((geometry.bleed + trim_w - 1, y))
        first_right = right.getpixel((geometry.bleed, y))
        for a, b in zip(last_left, first_right):
            self.assertLess(abs(a - b), 6)
        # the photo is really there on both sides, not just paper
        self.assertNotEqual(last_left, ImageColor.getrgb(style.paper))
        self.assertNotEqual(first_right, ImageColor.getrgb(style.paper))
        # bleed stays paper-coloured on both pages
        self.assertEqual(left.getpixel((2, 2)), ImageColor.getrgb(style.paper))

    def test_the_bleed_at_the_fold_continues_the_artwork_of_the_other_page(self):
        from albummaker.print_album import (
            PageGeometry, PagePlan, SpreadPlan, _render_page,
        )
        root = self.make_tmp()
        path = root / "pano.jpg"
        self._gradient_photo(path, (900, 300))
        geometry = PageGeometry(size=(500, 360), text_inset=60, photo_inset=30, gap=6,
                                bleed=10, gutter=10)
        trim_w, _trim_h = geometry.trim_size
        bleed = geometry.bleed
        item = SimpleNamespace(width=900, height=300, path=path)
        margin = geometry.photo_margin
        box = (trim_w - 360, 40, trim_w + 360, 280)  # crosses the fold (x = trim_w)
        spread = SpreadPlan([(item, "", (box[0] - margin, box[1] - margin,
                                         box[2] - margin, box[3] - margin))])
        style = STYLES["journal"]
        paper = ImageColor.getrgb(style.paper)
        cache = {}
        with patch("albummaker.print_album.open_upright",
                   side_effect=lambda *a, **k: (Image.open(path).convert("RGB"), None)):
            left = _render_page(PagePlan("spread", spread=spread, half=0), geometry, style,
                                "journal", None, 150, "", "", [], 2, cache)
            right = _render_page(PagePlan("spread", spread=spread, half=1), geometry, style,
                                 "journal", None, 150, "", "", [], 3, cache)
        self.assertEqual(left.size, geometry.size)
        self.assertEqual(right.size, geometry.size)
        y = 20 + bleed + 100
        for i in range(bleed):
            # left page's inner bleed = the right page's first columns, and vice versa
            inner_left = left.getpixel((bleed + trim_w + i, y))
            inner_right = right.getpixel((i, y))
            self.assertNotEqual(inner_left, paper)
            self.assertNotEqual(inner_right, paper)
            for a, b in zip(inner_left, right.getpixel((bleed + i, y))):
                self.assertLess(abs(a - b), 6)
            for a, b in zip(inner_right, left.getpixel((trim_w + i, y))):
                self.assertLess(abs(a - b), 6)
        # the outer, top and bottom bleed stay paper
        self.assertEqual(left.getpixel((2, y)), paper)
        self.assertEqual(right.getpixel((geometry.size[0] - 3, y)), paper)
        self.assertEqual(left.getpixel((bleed + 50, 2)), paper)

    def test_spread_level_accepts_the_levels_and_older_true_false(self):
        from albummaker.print_album import _spread_level
        self.assertEqual([_spread_level(v) for v in ("off", "few", "some", "many")],
                         ["off", "few", "some", "many"])
        self.assertEqual((_spread_level(True), _spread_level(False), _spread_level(None),
                          _spread_level("bogus")), ("some", "off", "some", "some"))

    def test_spreads_option_choices_and_the_old_flag(self):
        base = ["-i", "trip", "-o", "out"]
        self.assertIsNone(build_parser().parse_args(base).spreads)   # left open: the trip's saved level, else "some"
        self.assertEqual(build_parser().parse_args(base + ["--spreads", "few"]).spreads, "few")
        self.assertEqual(build_parser().parse_args(base + ["--no-spreads"]).spreads, "off")
        with self.assertRaises(SystemExit):
            build_parser().parse_args(base + ["--spreads", "lots"])

    def test_the_album_never_gets_more_double_pages_than_its_level_allows(self):
        from albummaker.print_album import PageGeometry, _plan_photo_pages
        from albummaker.print_layout import spread_budget
        geometry = PageGeometry(size=(1000, 700), text_inset=100, photo_inset=40, gap=10,
                                bleed=10, gutter=20)
        wide = SimpleNamespace(width=26, height=10)
        normal = SimpleNamespace(width=3, height=2)
        entries = [(wide, ""), (normal, ""), (normal, "")] * 8
        counts = {}
        for level in ("off", "few", "some", "many"):
            budget = spread_budget(level, len(entries))
            pages = _plan_photo_pages(entries, geometry, "journal", 2, False, level, budget)
            counts[level] = sum(1 for p in pages if p.kind == "spread" and p.half == 0)
            self.assertLessEqual(counts[level], budget)
        self.assertEqual(counts["off"], 0)
        self.assertLessEqual(counts["few"], counts["some"])
        self.assertLessEqual(counts["some"], counts["many"])

    def test_no_spreads_flag_keeps_panoramas_on_single_pages(self):
        root = self.make_tmp()
        photos = root / "trip"
        for index in range(4):
            make_jpeg(photos / f"p{index}.jpg", f"2024:05:01 0{index}:00:00", (50.0, 4.0),
                      size=(780, 300))
        write_json(photos / "trip_content.json", {
            "photos": {f"p{index}.jpg": {"favorite": True} for index in range(4)},
        })
        for flag in ([], ["--no-spreads"]):
            output = root / ("with" if not flag else "without")
            args = build_parser().parse_args([
                "-i", str(photos), "-o", str(output), "--no-date-check", "--no-gpx",
                "--no-places", "--dpi", "60", "--provider", "fotofabriek",
                "--album-format", "a4-landscape", *flag,
            ])
            self.assertEqual(args.spreads, "off" if flag else None)
            with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class:
                self._fake_renderer(renderer_class)
                export_album(args)
            self.assertTrue(any(output.rglob("*.pdf")))

    @staticmethod
    def _fake_renderer(renderer_class):
        renderer = renderer_class.return_value.__enter__.return_value
        renderer.render.side_effect = lambda w, h, *a: Image.new("RGB", (w, h), "blue")
        return renderer

    def _story_export(self, root, extra_args=()):
        photos = root / "trip"
        make_jpeg(photos / "a.jpg", "2024:05:01 09:00:00", (50.0, 4.0), size=(320, 240))
        make_jpeg(photos / "b.jpg", "2024:05:01 10:00:00", (50.1, 4.1), size=(240, 320))
        write_json(photos / "trip_content.json", {
            "days": {"2024-05-01": {"title": "Day one", "description": "A story."}},
            "photos": {"a.jpg": {"favorite": True}, "b.jpg": {"favorite": True}},
        })
        output = root / "print"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "60", *extra_args,
        ])
        return args, output

    def test_every_page_is_drawn_once_so_maps_render_once(self):
        root = self.make_tmp()
        args, output = self._story_export(
            root, ["--provider", "fotofabriek", "--album-format", "a4-landscape"]
        )
        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class:
            renderer = self._fake_renderer(renderer_class)
            _, page_count = export_album(args)

        # Title page map + story page map: one render each, not one per output file.
        # The back cover adds one trip map for covers/back.jpg and one for the cover PDF.
        self.assertEqual(renderer.render.call_count, 2 + 2)
        self.assertGreaterEqual(page_count, 24)
        self.assertEqual(len(list((output / "pages").glob("page-*.jpg"))), page_count)
        self.assertEqual(list((output / "pages").glob(".pdf-page-*")), [])

    def test_failed_export_cleans_up_so_it_can_be_run_again(self):
        root = self.make_tmp()
        args, output = self._story_export(root)
        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class, patch(
                "albummaker.print_album._write_image_pdf", side_effect=OSError("disk full")):
            self._fake_renderer(renderer_class)
            with self.assertRaises(OSError):
                export_album(args)
        self.assertFalse(output.exists())

        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class:
            self._fake_renderer(renderer_class)
            export_album(args)
        self.assertTrue(any(output.rglob("*.pdf")))

    def test_failed_export_into_an_existing_empty_folder_keeps_the_folder(self):
        root = self.make_tmp()
        args, output = self._story_export(root)
        output.mkdir()
        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class, patch(
                "albummaker.print_album._write_image_pdf", side_effect=OSError("disk full")):
            self._fake_renderer(renderer_class)
            with self.assertRaises(OSError):
                export_album(args)
        self.assertTrue(output.is_dir())
        self.assertEqual(list(output.iterdir()), [])

    def test_page_limit_is_checked_before_any_page_is_drawn(self):
        from albummaker.print_album import PagePlan
        root = self.make_tmp()
        args, output = self._story_export(
            root, ["--provider", "fotofabriek", "--album-format", "a4-landscape"]
        )
        with patch("albummaker.print_album.VersaTilesRenderer"), patch(
                "albummaker.print_album._plan_album",
                return_value=[PagePlan("lined")] * 500), patch(
                "albummaker.print_album._render_page") as render_page:
            with self.assertRaisesRegex(ValueError, "at most"):
                export_album(args)
        render_page.assert_not_called()
        self.assertFalse(output.exists())

    def test_a_too_long_album_explains_what_to_do(self):
        from albummaker.print_album import PagePlan
        root = self.make_tmp()
        args, output = self._story_export(
            root, ["--provider", "cewe", "--album-format", "large-landscape-hardcover",
                   "--no-auto-fit"])
        with patch("albummaker.print_album.VersaTilesRenderer"), patch(
                "albummaker.print_album._plan_album", return_value=[PagePlan("lined")] * 182):
            with self.assertRaises(ValueError) as caught:
                export_album(args)
        message = str(caught.exception)
        self.assertIn("at most 178 pages", message)
        self.assertIn("182", message)
        self.assertIn("4 too many", message)
        self.assertIn("fewer favourites", message)
        self.assertIn("Choose another book", message)
        self.assertIn("pages", message.split("Choose another book")[1])
        self.assertFalse(output.exists())

    def test_suggested_books_are_checked_against_the_real_plan(self):
        from albummaker.print_album import _suggest_books
        current = album_format("cewe", "large-landscape-hardcover")
        asked = []

        def plan_for(option, _geometry, level):
            asked.append((option.key, level))
            from albummaker.print_album import PagePlan
            # a pretend album: 182 pages on the current page size, fewer on bigger pages
            area = option.page_mm[0] * option.page_mm[1]
            return [PagePlan("lined")] * round(182 * (current.page_mm[0] * current.page_mm[1]) / area)

        found, checked, timed_out = _suggest_books(current, 182, plan_for, "some", True, 300)
        self.assertTrue(found)
        self.assertFalse(timed_out)
        self.assertLessEqual(len(found), 5)
        for item in found:
            self.assertLessEqual(item.pages, item.profile.max_pages)
            self.assertIsNot(item.profile, current)
        self.assertGreaterEqual(checked, len(found))
        # a bigger page that needs fewer pages is found even where the limit is below 182
        self.assertTrue(any(item.profile.max_pages < 182 for item in found))

    def test_the_search_reports_each_book_it_checks(self):
        from albummaker.print_album import _suggest_books, PagePlan
        current = album_format("cewe", "large-landscape-hardcover")
        seen = []
        _suggest_books(current, 182, lambda *_a: [PagePlan("lined")] * 999, "some", False, 300,
                       progress=lambda number, total, book: seen.append((number, total, book)))
        self.assertTrue(seen)
        self.assertEqual([number for number, _t, _b in seen], list(range(1, len(seen) + 1)))
        self.assertTrue(all(total >= number and book for number, total, book in seen))

    def test_the_search_can_go_on_when_the_time_is_up_if_the_user_agrees(self):
        from albummaker.print_album import _suggest_books, PagePlan
        current = album_format("cewe", "large-landscape-hardcover")
        asked = []

        def more(checked, total, found):
            asked.append((checked, total, found))
            return len(asked) == 1           # yes the first time, no the second time

        found, checked, timed_out = _suggest_books(
            current, 182, lambda *_a: [PagePlan("lined")] * 999, "some", False, 300,
            seconds=-1, more=more)
        self.assertEqual(len(asked), 2)
        self.assertEqual((checked, timed_out), (1, True))     # one book more, then stopped
        self.assertEqual(asked[0][0], 0)
        self.assertEqual(asked[1][0], 1)
        self.assertGreater(asked[0][1], 1)

    def test_suggestions_stop_when_time_is_up(self):
        from albummaker.print_album import _suggest_books, PagePlan
        current = album_format("cewe", "large-landscape-hardcover")
        found, checked, timed_out = _suggest_books(
            current, 182, lambda *_a: [PagePlan("lined")] * 999, "some", False, 300, seconds=-1)
        self.assertEqual((found, checked, timed_out), ([], 0, True))

    def test_a_second_export_takes_metadata_and_places_from_the_cache(self):
        import contextlib, io
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00", (50.0, 4.0), size=(240, 320))
        make_jpeg(photos / "second.jpg", "2024:05:02 09:00:00", (51.0, 5.0), size=(320, 240))
        write_json(photos / "trip_content.json", {"photos": {
            "first.jpg": {"favorite": True}, "second.jpg": {"favorite": True}}})
        cache = root / "cache"
        logs, pages = [], []
        for number in (1, 2):
            args = build_parser().parse_args([
                "-i", str(photos), "-o", str(root / f"print{number}"), "--no-date-check",
                "--no-gpx", "--dpi", "150", "--index-cache", str(cache)])
            out = io.StringIO()
            with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class, \
                    contextlib.redirect_stdout(out):
                renderer_class.return_value.__enter__.return_value.render.side_effect = (
                    lambda width, height, *_args: Image.new("RGB", (width, height), (39, 90, 120)))
                pages.append(export_album(args))
            logs.append(out.getvalue())
        self.assertIn("indexed image", logs[0])
        self.assertNotIn("indexed image", logs[1])
        self.assertIn("2 file(s) taken from the index cache.", logs[1])
        self.assertEqual(pages[0], pages[1])
        self.assertEqual(sorted(path.name for path in cache.iterdir()), ["trip.json", "trip.places.json"])
        make_jpeg(photos / "first.jpg", "2024:05:03 09:00:00", (50.0, 4.0), size=(240, 320))   # edited
        out = io.StringIO()
        with patch("albummaker.print_album.VersaTilesRenderer") as renderer_class, \
                contextlib.redirect_stdout(out):
            renderer_class.return_value.__enter__.return_value.render.side_effect = (
                lambda width, height, *_args: Image.new("RGB", (width, height), (39, 90, 120)))
            export_album(build_parser().parse_args([
                "-i", str(photos), "-o", str(root / "print3"), "--no-date-check", "--no-gpx",
                "--dpi", "150", "--index-cache", str(cache)]))
        self.assertIn("1 file(s) taken from the index cache.", out.getvalue())   # only the edited one is read

    def test_an_unusable_cache_folder_does_not_stop_the_export(self):
        import contextlib, io
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00", size=(240, 320))
        write_json(photos / "trip_content.json", {"photos": {"first.jpg": {"favorite": True}}})
        blocker = root / "cache"
        blocker.write_text("not a folder", encoding="utf-8")
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(root / "print"), "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "150", "--index-cache", str(blocker)])
        err = io.StringIO()
        with patch("albummaker.print_album.VersaTilesRenderer"), contextlib.redirect_stderr(err):
            self.assertEqual(export_album(args)[0], 1)
        self.assertIn("can't use --index-cache", err.getvalue())

    def test_a_photo_without_stored_size_is_opened_once_for_the_planner(self):
        from types import SimpleNamespace
        import albummaker.print_album as print_album
        from albummaker.print_album import _measured_aspect_ratio, _photo_aspect_ratio
        _measured_aspect_ratio.cache_clear()
        path = make_jpeg(self.make_tmp() / "wide.jpg", "2024:05:01 09:00:00", size=(300, 200))
        item = SimpleNamespace(path=path, width=None, height=None)
        with patch("albummaker.print_album.open_upright", wraps=print_album.open_upright) as opened:
            ratios = [_photo_aspect_ratio(item) for _ in range(5)]
            self.assertAlmostEqual(ratios[0], 1.5, places=1)
            self.assertEqual(ratios, [ratios[0]] * 5)
        self.assertEqual(opened.call_count, 1)

    def test_finished_pages_are_counted_in_order_for_the_desktop_app(self):
        import contextlib, io, threading
        from albummaker.print_album import _PageCounter
        counter, out = _PageCounter(40), io.StringIO()
        with contextlib.redirect_stdout(out):
            threads = [threading.Thread(target=lambda: [counter() for _ in range(10)]) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(out.getvalue().splitlines(), [f"@page {n}|40" for n in range(1, 41)])

    def test_an_album_that_is_too_long_is_planned_again_with_fewer_double_pages(self):
        from albummaker.print_album import PagePlan
        root = self.make_tmp()
        args, output = self._story_export(
            root, ["--provider", "fotofabriek", "--album-format", "a4-landscape",
                   "--spreads", "many"])
        limit = album_format("fotofabriek", "a4-landscape").max_pages
        lengths = {"many": limit + 6, "some": limit + 2, "few": limit - 2, "off": limit - 4}
        seen = []

        def plan(_geometry, _profile, _days, _favourites, _content, _style, _theme,
                 spreads="some", hints=None, shared=False, reorder=False):
            seen.append(spreads)
            return [PagePlan("lined")] * lengths[spreads]

        with patch("albummaker.print_album.VersaTilesRenderer"), patch(
                "albummaker.print_album._plan_album", side_effect=plan), patch(
                "albummaker.print_album._render_album_pages",
                side_effect=RuntimeError("fits; stop before drawing")), patch(
                "builtins.print") as printed:
            with self.assertRaisesRegex(RuntimeError, "fits"):
                export_album(args)
        self.assertIn("few", seen)
        self.assertNotIn("off", seen[seen.index("few"):][1:])   # the least reduction that fits wins
        self.assertTrue(any("reduced from 'many' to 'few'" in str(call)
                            for call in printed.call_args_list))

    def test_nothing_fits_even_without_double_pages_gives_the_guidance(self):
        from albummaker.print_album import PagePlan
        root = self.make_tmp()
        args, _output = self._story_export(
            root, ["--provider", "fotofabriek", "--album-format", "a4-landscape",
                   "--spreads", "some"])
        with patch("albummaker.print_album.VersaTilesRenderer"), patch(
                "albummaker.print_album._plan_album", return_value=[PagePlan("lined")] * 500):
            with self.assertRaisesRegex(ValueError, "even with panorama double pages turned off"):
                export_album(args)

    def test_photo_caption_does_not_invent_a_timestamp(self):
        with patch("albummaker.print_album.photo_entry", return_value={"caption": ""}):
            self.assertEqual(_caption(object(), {}), "")
        with patch("albummaker.print_album.photo_entry", return_value={"caption": "  A caption  "}):
            self.assertEqual(_caption(object(), {}), "A caption")

    def test_fotofabriek_formats_and_spine_widths_match_uploader_products(self):
        dimensions = {
            "a4-portrait": ((216, 303), (477, 342)),
            "a4-landscape": ((303, 216), (646, 253)),
            "35x29-landscape": ((356, 296), (758, 335)),
            "29x35-portrait": ((296, 356), (642, 395)),
            "a5-portrait": ((154, 216), (354, 255)),
            "a5-landscape": ((216, 154), (478, 193)),
            "21x21-square": ((216, 216), (478, 254)),
            "30x30-square": ((306, 306), (654, 343)),
            "a6-landscape": ((154, 111), (358, 150)),
            "15x15-square": ((154, 154), (354, 193)),
            "30x30-square-softcover": ((306, 306), (609, 306)),
            "a4-portrait-softcover": ((216, 303), (429, 303)),
            "a4-landscape-softcover": ((303, 216), (603, 216)),
            "a5-portrait-softcover": ((154, 216), (305, 216)),
            "a5-landscape-softcover": ((216, 154), (429, 154)),
            "21x21-square-softcover": ((216, 216), (429, 216)),
            "15x15-square-softcover": ((154, 154), (305, 154)),
            "a6-landscape-softcover": ((154, 111), (305, 111)),
        }
        for key, expected in dimensions.items():
            profile = album_format("fotofabriek", key)
            self.assertEqual((profile.page_mm, profile.cover_mm), expected)
        self.assertEqual(
            album_format("fotofabriek", "a4-portrait-softcover").spine_adjustment_mm,
            -3,
        )
        self.assertEqual(fotofabriek_spine_width_mm(24), 6)
        self.assertEqual(fotofabriek_spine_width_mm(36), 7)
        self.assertEqual(fotofabriek_spine_width_mm(200), 19)
        for page_count in (22, 202, 25):
            with self.assertRaises(ValueError):
                fotofabriek_spine_width_mm(page_count)

    def test_every_dropdown_groups_by_cover_type_then_small_to_large(self):
        from albummaker.print_formats import DEFAULT_FORMATS, PROVIDERS
        order = ["hardcover", "softcover", "layflat", "spiral"]
        self.assertEqual([key for key, _label in PROVIDERS],
                         ["fotofabriek", "cewe", "albelli", "smartphoto"])
        for provider, _label in PROVIDERS:
            formats = formats_for_provider(provider)
            self.assertIn(DEFAULT_FORMATS[provider], [profile.key for profile in formats])
            ranks = [(order.index(profile.cover_type), profile.page_mm[0] * profile.page_mm[1])
                     for profile in formats]
            self.assertEqual(ranks, sorted(ranks), provider)

    def test_fotofabriek_dropdown_formats_are_grouped_and_size_ordered(self):
        labels = [profile.label for profile in formats_for_provider("fotofabriek")]
        self.assertEqual(labels, [
            "Hardcover A6 liggend",
            "Hardcover 15 × 15 cm vierkant",
            "Hardcover A5 staand",
            "Hardcover A5 liggend",
            "Hardcover 21 × 21 cm vierkant",
            "Hardcover A4 staand",
            "Hardcover A4 liggend",
            "Hardcover 30 × 30 cm vierkant",
            "Hardcover 29 × 35 cm staand",
            "Hardcover 35 × 29 cm liggend",
            "Softcover A6 liggend",
            "Softcover 15 × 15 cm vierkant",
            "Softcover A5 staand",
            "Softcover A5 liggend",
            "Softcover 21 × 21 cm vierkant",
            "Softcover A4 staand",
            "Softcover A4 liggend",
            "Softcover 30 × 30 cm vierkant",
            "Vlakliggend 15 × 15 cm vierkant",
            "Vlakliggend A5 staand",
            "Vlakliggend A5 liggend",
            "Vlakliggend 21 × 21 cm vierkant",
            "Vlakliggend A4 staand",
            "Vlakliggend A4 liggend",
            "Vlakliggend 30 × 30 cm vierkant",
            "Vlakliggend 35 × 29 cm liggend",
        ])

    def test_fotofabriek_layflat_formats_and_spine_widths(self):
        landscape = album_format("fotofabriek", "a4-landscape-layflat")
        self.assertEqual(landscape.page_mm, (303, 216))      # uploader: interior incl. bleed
        self.assertEqual(landscape.cover_mm, (653, 253))     # uploader: cover incl. bleed
        self.assertEqual((landscape.min_pages, landscape.max_pages), (24, 140))
        for key, page, cover in (("a4-portrait-layflat", (216, 303), (484, 342)),
                                 ("a5-landscape-layflat", (216, 154), (477, 193)),
                                 ("30x30-square-layflat", (306, 306), (661, 343)),
                                 ("15x15-square-layflat", (154, 154), (351, 193)),
                                 ("35x29-landscape-layflat", (356, 296), (765, 335)),
                                 ("a5-portrait-layflat", (154, 216), (361, 255)),
                                 ("21x21-square-layflat", (216, 216), (483, 254))):
            profile = album_format("fotofabriek", key)     # read from the uploader
            self.assertEqual((profile.page_mm, profile.cover_mm), (page, cover))
        self.assertTrue(landscape.first_page_left)
        self.assertEqual(landscape.cover_type, "layflat")
        for pages, spine in ((24, 10), (28, 10), (30, 12), (52, 14), (54, 17),
                             (66, 17), (68, 20), (100, 24), (102, 27), (140, 33)):
            self.assertEqual(fotofabriek_profile_spine_width_mm(landscape, pages), spine)
        for pages in (22, 25, 142):
            with self.assertRaises(ValueError):
                fotofabriek_profile_spine_width_mm(landscape, pages)
        # the other formats keep the standard / softcover spine rules
        self.assertEqual(
            fotofabriek_profile_spine_width_mm(album_format("fotofabriek", "a4-portrait"), 36), 7)
        self.assertEqual(fotofabriek_profile_spine_width_mm(
            album_format("fotofabriek", "a4-portrait-softcover"), 24), 3)

    def test_fotofabriek_layflat_export_adds_blank_first_and_last_pages(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {
            "photos": {"first.jpg": {"favorite": True}},
        })
        output = root / "layflat"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--provider", "fotofabriek",
            "--album-format", "a4-landscape-layflat", "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "72",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer"):
            favourite_count, page_count = export_album(args)

        self.assertEqual((favourite_count, page_count), (1, 24))
        interior = (output / "fotofabriek-interior.pdf").read_bytes()
        self.assertEqual(interior.count(b"/Type /Page "), 24)
        self.assertEqual(len(list((output / "pages").glob("page-*.jpg"))), 22)
        self.assertFalse(list((output / "pages").glob(".*")))
        cover = (output / "fotofabriek-cover.pdf").read_bytes()
        cover_box = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", cover)
        self.assertAlmostEqual(float(cover_box.group(1)), 653 * 72 / 25.4, places=2)
        self.assertAlmostEqual(float(cover_box.group(2)), 253 * 72 / 25.4, places=2)
        export_info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
        self.assertIn("Selected layflat format: Vlakliggend A4 liggend; 24 pages; "
                      "layflat spine width 10 mm", export_info)
        self.assertIn("blank first page and a blank last page", export_info)
        # the photo has no GPS data, so there is no map page: the photo is plan page 1
        self.assertIn("Lined notes pages added to meet Fotofabriek's page-count rules: "
                      "21", export_info)
        self.assertIn('<td>first.jpg</td><td class=num>31</td>'
                      '<td class=num><a href="pages/page-001.jpg">2</a></td>', export_info)   # plan page 1 + blank front

    def test_cewe_spines_and_page_counts_match_available_templates(self):
        profile = album_format("cewe", "large-portrait-hardcover")
        self.assertEqual(profile.page_mm, (205, 270))
        self.assertEqual(profile.cover_mm, (427.5, 275))
        self.assertEqual(profile.min_pages, 26)
        self.assertEqual(profile.max_pages, 178)
        self.assertEqual(profile.page_increment, 4)
        self.assertEqual(cewe_spine_width_mm(profile, 26), 7.0)
        self.assertEqual(cewe_spine_width_mm(profile, 30), 7.0)
        self.assertEqual(cewe_spine_width_mm(profile, 42), 8.3)
        with self.assertRaisesRegex(ValueError, "does not list a spine width"):
            cewe_spine_width_mm(profile, 28)
        self.assertEqual(
            _minimum_supported_page_count(profile, 27),
            30,
        )
        self.assertEqual(
            _minimum_supported_page_count(AlbumFormat("test", "Test", min_pages=20), 21),
            22,
        )

    def test_cewe_dropdown_contains_only_formats_with_template_geometry(self):
        formats = formats_for_provider("cewe")
        self.assertEqual(len(formats), 11)
        labels = [profile.label for profile in formats]
        self.assertEqual(labels[:7], [
            "CEWE Compact liggend (19 × 15 cm) hardcover",
            "CEWE Medium vierkant (21 × 21 cm) hardcover",
            "CEWE Large staand (21 × 28 cm) hardcover",
            "CEWE Large liggend (28 × 21 cm) hardcover",
            "CEWE XL vierkant (30 × 30 cm) hardcover",
            "CEWE XXL staand (28 × 36 cm) hardcover",
            "CEWE XXL liggend (38 × 29 cm) hardcover",
        ])
        self.assertEqual(
            [profile.max_pages for profile in formats],
            [74, 154, 178, 178, 178, 178, 178, 74, 154, 154, 130],
        )

    def test_online_editor_formats_have_verified_page_sizes_and_page_limits(self):
        albelli = formats_for_provider("albelli")
        self.assertEqual(
            [(profile.key, profile.page_mm) for profile in albelli],
            [
                ("small-landscape", (130, 100)),
                ("medium-square", (140, 140)),
                ("medium-portrait", (150, 200)),
                ("medium-landscape", (200, 150)),
                ("large-square", (210, 210)),
                ("large-portrait", (210, 280)),
                ("large-landscape", (280, 210)),
                ("xl-square", (300, 300)),
                ("xl-portrait", (270, 360)),
                ("xl-landscape", (390, 290)),
                ("small-square", (100, 100)),
                ("medium-square-softcover", (140, 140)),
                ("medium-landscape-softcover", (200, 150)),
                ("large-square-softcover", (210, 210)),
                ("large-portrait-softcover", (210, 280)),
                ("large-landscape-softcover", (280, 210)),
                ("medium-square-layflat", (140, 140)),
                ("large-square-layflat", (210, 210)),
                ("large-portrait-layflat", (210, 280)),
                ("large-landscape-layflat", (280, 210)),
                ("xl-square-layflat", (300, 300)),
                ("xl-landscape-layflat", (390, 290)),
            ],
        )
        smartphoto = formats_for_provider("smartphoto")
        self.assertEqual(
            [(profile.key, profile.page_mm) for profile in smartphoto],
            [
                ("m-hardcover-landscape", (190, 136)),
                ("l-hardcover-square", (210, 213)),
                ("l-hardcover-landscape", (292, 210)),
                ("l-hardcover-portrait", (220, 281)),
                ("xl-hardcover-square", (276, 281)),
                ("xl-hardcover-landscape", (389.5, 281)),
                ("m-softcover-landscape", (180, 130)),
                ("l-softcover-square", (205, 205)),
                ("l-softcover-landscape", (283, 203)),
                ("l-softcover-portrait", (210, 275)),
                ("m-spiral-landscape", (180, 130)),
                ("l-spiral-square", (205, 205)),
                ("l-spiral-landscape", (283, 203)),
                ("l-spiral-portrait", (210, 275)),
            ],
        )
        for profile in (*albelli, *smartphoto):
            self.assertFalse(profile.pdf_output)
        self.assertEqual(
            [(profile.min_pages, profile.max_pages) for profile in albelli],
            [(24, 60 if profile.cover_type == "softcover"
                  or profile.key == "medium-square-layflat" else 160)
             for profile in albelli],
        )
        self.assertEqual(
            [(profile.min_pages, profile.max_pages) for profile in smartphoto],
            [(20, 100)] * len(smartphoto),
        )

    def test_smartphoto_export_writes_sized_jpg_pages_without_a_provider_pdf(self):
        root = self.make_tmp()
        photos = root / "trip"
        make_jpeg(photos / "first.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {
            "photos": {"first.jpg": {"favorite": True}},
        })
        output = root / "smartphoto"
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(output), "--provider", "smartphoto",
            "--album-format", "l-hardcover-landscape", "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "72",
        ])

        with patch("albummaker.print_album.VersaTilesRenderer"):
            self.assertEqual(export_album(args), (1, 20))

        with Image.open(output / "pages" / "page-001.jpg") as page:
            self.assertAlmostEqual(page.width / page.height, 292 / 210, delta=0.01)
        with Image.open(output / "covers" / "front.jpg") as cover:
            self.assertAlmostEqual(cover.width / cover.height, 292 / 210, delta=0.01)
        self.assertFalse((output / "smartphoto-interior.pdf").exists())
        export_info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
        self.assertIn("Upload the numbered JPGs in pages/", export_info)
        self.assertIn("292 × 210 mm", export_info)
        self.assertIn("No provider-ready PDF or wrap-cover file is generated", export_info)

    def test_print_themes_render_distinct_page_palettes(self):
        signatures = set()
        for style in STYLES.values():
            canvas = Image.new("RGB", (800, 640), style.paper)
            _draw_title_page(canvas, "Theme", "", [], style)
            signatures.add(canvas.getpixel((400, 500)))
            canvas.close()
        self.assertEqual(len(signatures), 4)

    def test_print_photos_fit_without_cropping_or_stretching(self):
        source = Image.new("RGB", (4, 2), "red")
        source.putpixel((0, 1), (0, 0, 255))
        fitted = _fit_contain(source, (4, 4), "white")

        self.assertEqual(fitted.size, (4, 4))
        self.assertEqual(fitted.getpixel((2, 0)), (255, 255, 255))
        self.assertEqual(fitted.getpixel((2, 1)), (255, 0, 0))
        self.assertEqual(fitted.getpixel((0, 2)), (0, 0, 255))
        self.assertEqual(fitted.getpixel((2, 3)), (255, 255, 255))
        source.close()
        fitted.close()

    def test_title_page_wraps_the_entire_subtitle(self):
        canvas = Image.new("RGB", (1500, 1200), "white")
        original_text = ImageDraw.ImageDraw.text
        drawn_text = []

        def capture_text(draw, xy, text, *args, **kwargs):
            drawn_text.append(str(text))
            return original_text(draw, xy, text, *args, **kwargs)

        subtitle = "long subtitle " * 15 + "END_MARKER"
        with patch.object(ImageDraw.ImageDraw, "text", capture_text):
            _draw_title_page(canvas, "Trip", subtitle, [], STYLES["journal"])

        self.assertIn("END_MARKER", " ".join(drawn_text))
        self.assertEqual(" ".join(drawn_text).count("subtitle"), 15)
        canvas.close()

    def test_emoji_text_uses_the_platform_color_emoji_font(self):
        if _emoji_font(64) is None:
            self.skipTest("No platform color emoji font is installed")
        canvas = Image.new("RGB", (100, 100), "white")
        _draw_text(ImageDraw.Draw(canvas), (0, 0), "🚗", _font(64), fill="#000000")

        colors = canvas.getcolors(100 * 100)
        colored_pixels = sum(
            count for count, color in colors
            if color[0] != color[1] or color[1] != color[2]
        )
        self.assertGreater(colored_pixels, 0)
        canvas.close()

    def test_story_page_continuations_keep_every_description_token(self):
        canvas = Image.new("RGB", (1500, 1200), "white")
        day = DayGroup("2024-05-01", datetime(2024, 5, 1))
        tokens = [f"TOKEN{index:04d}X" for index in range(1200)]
        remaining = " ".join(tokens)
        drawn_text = []
        original_text = ImageDraw.ImageDraw.text

        def capture_text(draw, xy, text, *args, **kwargs):
            drawn_text.append(str(text))
            return original_text(draw, xy, text, *args, **kwargs)

        with patch.object(ImageDraw.ImageDraw, "text", capture_text):
            page_count = 0
            while remaining:
                carry = _draw_story_page(
                    canvas, day, "A day", remaining, STYLES["journal"]
                )
                remaining = "\n".join(carry)
                page_count += 1
                self.assertLess(page_count, 30)

        self.assertEqual(tokens, re.findall(r"TOKEN\d{4}X", " ".join(drawn_text)))
        self.assertFalse(any(text.startswith("PAGE ") for text in drawn_text))
        canvas.close()

    def test_map_view_centers_and_fits_route_points(self):
        lon, lat, zoom = _map_view([(50.8, 4.3), (51.0, 4.5)], 800, 600)

        self.assertAlmostEqual(lon, 4.4, places=2)
        self.assertAlmostEqual(lat, 50.9, places=1)
        self.assertGreater(zoom, 5)
        self.assertLessEqual(zoom, 17)

    def test_map_view_handles_routes_crossing_the_antimeridian(self):
        lon, _, zoom = _map_view([(0, 179.9), (0, -179.9)], 800, 600)

        self.assertAlmostEqual(abs(lon), 180, places=1)
        self.assertGreater(zoom, 5)


class CoverTests(unittest.TestCase):
    def setUp(self):
        setUp_clear_caption_cache(self)

    def test_trip_year_covers_one_year_or_a_new_year_span(self):
        from albummaker.print_album import _trip_year
        day = lambda y: DayGroup(date_key=f"{y}-12-30", date_obj=datetime(y, 12, 30))
        self.assertEqual(_trip_year([day(2024)]), "2024")
        self.assertEqual(_trip_year([day(2023), day(2024)]), "2023\u20132024")
        self.assertEqual(_trip_year([]), "")

    def test_qr_code_encodes_the_albummaker_website(self):
        try:
            import cv2
            import numpy
        except ImportError:
            self.skipTest("OpenCV is not installed")
        from albummaker.print_album import ALBUMMAKER_URL, _qr_image
        code = _qr_image(ALBUMMAKER_URL, 300)
        decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(
            cv2.cvtColor(numpy.array(code), cv2.COLOR_RGB2BGR))
        self.assertEqual(decoded, "https://pajotsetrapper.github.io/AlbumMaker/")

    def test_spine_text_is_skipped_on_a_spine_too_narrow_to_read(self):
        from albummaker.print_album import _draw_spine
        style = STYLES["journal"]
        narrow = Image.new("RGB", (100, 2000), style.paper)
        wide = Image.new("RGB", (100, 2000), style.paper)
        self.assertFalse(_draw_spine(narrow, 0, 0, 30, 2000, "Trip", "2024", style, 300))
        self.assertTrue(_draw_spine(wide, 0, 0, 71, 2000, "Trip", "2024", style, 300))
        self.assertEqual(narrow.getextrema(), Image.new("RGB", (100, 2000), style.paper).getextrema())
        self.assertNotEqual(wide.crop((0, 0, 71, 2000)).getextrema(),
                            Image.new("RGB", (71, 2000), style.paper).getextrema())

    def test_spine_text_reports_what_was_drawn_even_when_the_title_is_shortened(self):
        from albummaker.print_album import _draw_spine
        style = STYLES["journal"]
        canvas = Image.new("RGB", (100, 700), style.paper)
        drawn = _draw_spine(canvas, 0, 0, 71, 700, "A very long trip title " * 6, "2024", style, 300)
        self.assertTrue(drawn.startswith("2024 · A very"))
        self.assertTrue(drawn.endswith("…"))
        self.assertLess(len(drawn), len("2024 · " + "A very long trip title " * 6))

    def test_extreme_panoramas_and_strips_do_not_crash_the_export(self):
        from albummaker.print_album import _fit_contain
        for size in ((0, 40), (40, 0), (0, 0), (-3, 20)):
            fitted = _fit_contain(Image.new("RGB", (3000, 10), "white"), size, "#ffffff")
            self.assertGreaterEqual(min(fitted.size), 1)
        root = Path(tempfile.mkdtemp(prefix="albummaker-test-"))
        self.addCleanup(__import__("shutil").rmtree, root, True)
        photos = root / "trip"
        sizes = [(10, 3000), (3000, 10), (1, 500), (500, 1), (320, 240)]
        content = {}
        for index, size in enumerate(sizes * 3):
            make_jpeg(photos / f"p{index}.jpg", f"2024:05:01 09:{index:02d}:00", size=size)
            content[f"p{index}.jpg"] = {"favorite": True, "caption": "A caption " * (index % 3 * 12)}
        write_json(photos / "trip_content.json", {"photos": content})
        args = build_parser().parse_args([
            "-i", str(photos), "-o", str(root / "out"), "--no-date-check", "--no-gpx",
            "--no-places", "--dpi", "72", "--provider", "fotofabriek", "--album-format", "a4-landscape"])
        with patch("albummaker.print_album.VersaTilesRenderer"):
            export_album(args)
        self.assertTrue((root / "out" / "fotofabriek-interior.pdf").exists())

    def test_a_ring_bound_smartphoto_export_says_there_is_no_spine(self):
        root = Path(tempfile.mkdtemp(prefix="albummaker-test-"))
        self.addCleanup(__import__("shutil").rmtree, root, True)
        photos = root / "trip"
        make_jpeg(photos / "a.jpg", "2024:05:01 09:00:00")
        write_json(photos / "trip_content.json", {"photos": {"a.jpg": {"favorite": True}}})
        for key, expected in (("l-spiral-landscape", True), ("l-hardcover-landscape", False)):
            out = root / key
            args = build_parser().parse_args([
                "-i", str(photos), "-o", str(out), "--no-date-check", "--no-gpx", "--no-places",
                "--dpi", "72", "--provider", "smartphoto", "--album-format", key])
            with patch("albummaker.print_album.VersaTilesRenderer"):
                export_album(args)
            info = (out / "EXPORT-INFO.html").read_text(encoding="utf-8")
            self.assertEqual("Ring (spiral) binding" in info, expected)

    def test_the_export_uses_the_choices_saved_for_the_trip_unless_told_otherwise(self):
        from albummaker.print_album import _use_saved_print_choices
        saved = {"print": {"provider": "cewe", "format": "large-portrait-hardcover", "spreads": "many"}}
        args = SimpleNamespace(provider=None, album_format=None, spreads=None)
        _use_saved_print_choices(args, saved)
        self.assertEqual((args.provider, args.album_format, args.spreads),
                         ("cewe", "large-portrait-hardcover", "many"))
        typed = SimpleNamespace(provider="albelli", album_format=None, spreads="off")
        _use_saved_print_choices(typed, saved)       # typed values win; the format is albelli's own
        self.assertEqual((typed.provider, typed.album_format, typed.spreads),
                         ("albelli", DEFAULT_FORMATS["albelli"], "off"))
        nothing = SimpleNamespace(provider=None, album_format=None, spreads=None)
        _use_saved_print_choices(nothing, {})
        self.assertEqual((nothing.provider, nothing.album_format, nothing.spreads),
                         ("fotofabriek", DEFAULT_FORMATS["fotofabriek"], "some"))
        broken = SimpleNamespace(provider=None, album_format=None, spreads=None)
        _use_saved_print_choices(broken, {"print": {"provider": "nobody", "format": 3, "spreads": "lots"}})
        self.assertEqual((broken.provider, broken.spreads), ("fotofabriek", "some"))

    def test_a_saved_choice_is_validated_and_saved_through_set_print_choices(self):
        from albummaker.content import print_choices, set_print_choices
        content = {"title": "Keep me"}
        self.assertEqual(set_print_choices(content, provider="smartphoto"),
                         {"provider": "smartphoto", "format": DEFAULT_FORMATS["smartphoto"]})
        set_print_choices(content, album_format="l-spiral-square", spreads="few")
        self.assertEqual(print_choices(content), {"provider": "smartphoto", "format": "l-spiral-square",
                                                 "spreads": "few"})
        set_print_choices(content, provider="albelli")           # another service: its own format
        self.assertEqual(print_choices(content)["format"], DEFAULT_FORMATS["albelli"])
        with self.assertRaises(ValueError):
            set_print_choices(content, album_format="l-spiral-square")   # not an Albelli format
        with self.assertRaises(ValueError):
            set_print_choices(content, provider="nobody")
        with self.assertRaises(ValueError):
            set_print_choices(content, spreads="lots")
        set_print_choices(content, provider="")                  # forget the service, keep the rest
        self.assertEqual(print_choices(content), {"spreads": "few"})
        self.assertEqual(content["title"], "Keep me")

    def test_a_word_wider_than_the_cell_is_broken_instead_of_overflowing(self):
        from albummaker.print_album import _font, _measure, _scratch_draw, _wrap
        draw, font = _scratch_draw(4), _font(30)
        word = "https://example.com/" + "a-very-long-path/" * 8 + "😀🎉"
        lines = _wrap(draw, f"See {word} now", font, 300)
        self.assertGreater(len(lines), 3)
        self.assertTrue(all(_measure(draw, line, font) <= 300 for line in lines))
        self.assertEqual("".join(lines).replace(" ", ""), f"See{word}now")
        self.assertIn("😀🎉", "".join(lines))

    def test_a_caption_remainder_keeps_its_paragraphs_and_joins_wrapped_lines(self):
        from albummaker.print_album import _caption_text, _scratch_draw
        draw = _scratch_draw(4)
        caption = "First paragraph " + "word " * 60 + "\n\nSecond paragraph ends here"
        _font, _lh, _pad, visible, remainder = _caption_text(draw, caption, 300, 80, 2000, "journal")
        self.assertTrue(visible)
        self.assertTrue(remainder.endswith("Second paragraph ends here"))
        self.assertIn("\n\n", remainder)
        # wrapped lines are joined with spaces again, not split into a line per wrapped line
        self.assertGreater(len(remainder.split("\n")[0].split()), 5)

    def test_map_credit_names_the_land_cover_source(self):
        from albummaker.print_album import MAP_CREDIT
        self.assertIn("OpenStreetMap", MAP_CREDIT)
        self.assertIn("ESA WorldCover", MAP_CREDIT)
        self.assertIn("CC BY 4.0", MAP_CREDIT)

    def test_an_existing_file_as_output_path_gets_a_clear_error(self):
        from albummaker.print_album import export_album
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "photos").mkdir()
            target = root / "a-file"
            target.write_text("x", encoding="utf-8")
            args = SimpleNamespace(input=root / "photos", output=target, provider="albelli",
                                   album_format=None, cover_only=False, content=None)
            with self.assertRaisesRegex(ValueError, "not a folder"):
                export_album(args)

    def test_clearing_a_failed_export_also_removes_the_folders_it_created(self):
        from albummaker.print_album import _clear_output
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "new-parent"
            output = first / "deeper" / "album"
            output.mkdir(parents=True)
            (output / "partial.jpg").write_bytes(b"x")
            _clear_output(output, True, first)
            self.assertFalse(first.exists())
            self.assertTrue(root.exists())

    def test_an_unknown_format_error_lists_the_valid_ones(self):
        from albummaker.print_formats import album_format
        with self.assertRaisesRegex(ValueError, "Available formats: .*a4-portrait"):
            album_format("fotofabriek", "nope")

    def test_map_preflight_stops_with_a_clear_message_when_offline(self):
        from albummaker.versatiles import VersaTilesRenderer
        with patch("albummaker.versatiles.check_renderer_runtime"), \
                patch("albummaker.versatiles.urllib.request.urlopen", side_effect=OSError("offline")):
            with self.assertRaisesRegex(ValueError, "need internet access"):
                VersaTilesRenderer.preflight()

    def test_map_preflight_passes_the_runtime_error_on(self):
        from albummaker.versatiles import VersaTilesRenderer
        with patch("albummaker.versatiles.check_renderer_runtime", side_effect=ValueError("no node")):
            with self.assertRaisesRegex(ValueError, "no node"):
                VersaTilesRenderer.preflight()

    def test_back_cover_keeps_the_photo_visible_and_draws_the_map_and_qr(self):
        from albummaker.print_album import _cover_canvas
        photo = Image.new("RGB", (600, 800), "#ff0000")
        day = DayGroup(date_key="2024-05-01", date_obj=datetime(2024, 5, 1))
        with patch("albummaker.print_album._photo_image", return_value=photo), \
                patch("albummaker.print_album._has_map_data", return_value=True), \
                patch("albummaker.print_album._draw_map") as draw_map:
            back = _cover_canvas((600, 800), object(), "Trip", "", STYLES["journal"], False,
                                 dpi=100, map_days=[day], renderer=object())
        draw_map.assert_called_once()
        # A light veil: the red photo still shows through at the edges.
        red, green, blue = back.getpixel((2, 400))
        self.assertGreater(red, green + 20)
        # Dark QR modules sit in the footer card.
        footer = back.crop((0, 560, 600, 800))
        self.assertLess(footer.convert("L").getextrema()[0], 40)

    def test_back_cover_without_gps_data_has_no_map(self):
        from albummaker.print_album import _cover_canvas
        with patch("albummaker.print_album._photo_image",
                   return_value=Image.new("RGB", (600, 800), "#336699")), \
                patch("albummaker.print_album._draw_map") as draw_map:
            _cover_canvas((600, 800), object(), "Trip", "", STYLES["cinema"], False,
                          dpi=100, map_days=[], renderer=object())
        draw_map.assert_not_called()


if __name__ == "__main__":
    unittest.main()
