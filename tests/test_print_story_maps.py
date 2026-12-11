from __future__ import annotations

import math
import random
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from PIL import Image, ImageColor

from albummaker.model import DayGroup
from albummaker.print_album import (
    STYLES,
    PageGeometry,
    _caption_strip,
    _caption_strips,
    _draw_photo_boxes,
    _map_points,
    _photo_collage_layout,
    _plan_photo_pages,
    _plan_story_page,
    _split_cell,
)
from albummaker.print_layout import layout_photos
from albummaker.versatiles import (
    _angle_between,
    _great_circle,
    _map_view,
    map_aspect,
    prepare_map,
)

STYLE = STYLES["journal"]


def photo(index: int, ratio: float = 1.5, gps: bool = True, path=None):
    return SimpleNamespace(
        width=int(ratio * 1000), height=1000, has_gps=gps, lat=37.8 + index * 0.01,
        lon=-122.4 + index * 0.01, dt_is_fallback=False, rel=f"p{index}.jpg", path=path,
    )


def day_with(items, track=None):
    return DayGroup("2026-07-03", datetime(2026, 7, 3), items=items, track=track or [])


class CaptionStripTests(unittest.TestCase):
    def test_a_caption_strip_goes_under_the_photo_and_keeps_its_ratio(self):
        layout = layout_photos([1.5, 1.5], 2000, 1000, 20, 0, strips=[80, 0])
        first, second = layout.boxes
        image, strip = _split_cell(first, 1.5)
        self.assertAlmostEqual((image[2] - image[0]) / (image[3] - image[1]), 1.5, delta=0.01)
        self.assertAlmostEqual(strip[3] - strip[1], 80, delta=2)
        # the photo without a caption has no strip
        self.assertEqual(_split_cell(second, 1.5)[1][3] - _split_cell(second, 1.5)[1][1], 0)

    def test_coverage_counts_the_photo_only(self):
        plain = layout_photos([1.5], 2000, 1000, 20, 0)
        captioned = layout_photos([1.5], 2000, 1000, 20, 0, strips=[100])
        self.assertLess(captioned.coverage, plain.coverage)
        x1, y1, x2, y2 = captioned.boxes[0]
        self.assertAlmostEqual(captioned.coverage, (x2 - x1) * (y2 - y1 - 100) / 2e6, delta=0.01)

    def test_a_short_caption_gets_one_line_and_a_long_one_more(self):
        short = _caption_strip("Golden Gate Bridge", 3000, "journal")
        long = _caption_strip("A very long caption " * 12, 3000, "journal")
        self.assertGreater(short, 0)
        self.assertGreater(long, short * 2)
        self.assertEqual(_caption_strip("", 3000, "journal"), 0)

    def test_a_short_caption_never_spills_onto_a_notes_page(self):
        geometry = PageGeometry(size=(1500, 1050), text_inset=110, photo_inset=45, gap=12,
                                bleed=10, gutter=20)
        for ratio in (0.75, 1.0, 1.33, 1.5, 1.78):
            entries = [(photo(1, ratio), "Golden Gate Bridge in the fog")]
            pages = _plan_photo_pages(entries, geometry, "journal", spreads="off")
            self.assertEqual([page.kind for page in pages], ["photos"], ratio)

    def test_a_caption_is_drawn_under_the_photo_not_over_it(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "red.jpg"
            Image.new("RGB", (600, 400), (200, 20, 20)).save(path, quality=100)
            item = SimpleNamespace(width=600, height=400, path=path)
            canvas = Image.new("RGB", (900, 700), STYLE.paper)
            strip = _caption_strip("Under the photo", 900, "journal")
            cell = (100, 100, 700, 100 + 400 + strip)
            _draw_photo_boxes(canvas, [(item, "Under the photo", cell)], STYLE, "journal")

            def is_red(pixel):
                return pixel[0] > 150 and pixel[1] < 80

            self.assertTrue(is_red(canvas.getpixel((300, 495))))   # last photo row
            self.assertFalse(is_red(canvas.getpixel((300, 505))))  # caption strip
            paper = ImageColor.getrgb(STYLE.paper)
            strip_pixels = [canvas.getpixel((x, y)) for x in range(100, 700)
                            for y in range(502, 100 + 400 + strip)]
            self.assertNotEqual(set(strip_pixels), {paper})        # caption text is there

    def test_collage_layout_leaves_room_for_the_captions(self):
        entries = [(photo(1), "A caption"), (photo(2), "")]
        strips = _caption_strips(entries, 1500, "journal")
        count, boxes = _photo_collage_layout(entries, 1400, 700, exact_count=2,
                                             allow_fallback=False, strips=strips)
        self.assertEqual(count, 2)
        for (item, _caption), box, strip in zip(entries, boxes, strips):
            image, below = _split_cell(box, item.width / item.height)
            self.assertAlmostEqual(below[3] - below[1], strip, delta=2)


class StoryPageTests(unittest.TestCase):
    size = (3035, 2007)
    sentence = ("Met jetlag en al, deze ochtend vol goede moed opgestaan om ons eerste "
                "American breakfast te trotseren. ")

    def plan(self, repeat, items=None, show_map=True, track=None):
        items = items if items is not None else [photo(i, r) for i, r in
                                                 enumerate([1.33, 0.75, 1.5, 1.33, 1.78, 1.33])]
        day = day_with(items, track)
        return _plan_story_page(self.size, day, "A day", self.sentence * repeat, STYLE,
                                [(item, "") for item in items], "journal", None, show_map)

    def test_a_short_story_keeps_the_map_beside_the_text(self):
        plan = self.plan(3)
        self.assertEqual(plan.layout, "side")
        self.assertIsNotNone(plan.map_box)
        self.assertTrue(plan.photos)

    def test_a_long_story_keeps_its_map_and_still_gets_photos(self):
        plan = self.plan(14)
        self.assertEqual(plan.layout, "band")
        self.assertIsNotNone(plan.map_box)
        self.assertTrue(plan.photos)
        self.assertEqual(plan.remaining, [])

    def test_the_band_map_sits_at_the_bottom_right_clear_of_text_and_photos(self):
        plan = self.plan(14)
        left, top, right, bottom = plan.map_box
        text_bottom = plan.text_top + len(plan.lines) * plan.line_height
        self.assertLessEqual(text_bottom, top)
        for _item, _caption, box in plan.photos:
            self.assertTrue(box[2] <= left or box[1] >= bottom or box[3] <= top)
        self.assertLessEqual(right, self.size[0])
        self.assertLessEqual(bottom, self.size[1])

    def test_a_day_without_gps_gets_no_map_panel(self):
        items = [photo(i, gps=False) for i in range(4)]
        plan = self.plan(6, items)
        self.assertIsNone(plan.map_box)
        self.assertEqual(plan.layout, "none")
        self.assertTrue(plan.photos)

    def test_continuation_pages_have_no_map(self):
        plan = self.plan(6, show_map=False)
        self.assertIsNone(plan.map_box)

    def test_photos_never_overlap_the_text_or_the_page_edge(self):
        for repeat in (2, 6, 10, 14, 20):
            plan = self.plan(repeat)
            text_bottom = plan.text_top + len(plan.lines) * plan.line_height
            for _item, _caption, box in plan.photos:
                self.assertGreaterEqual(box[1], text_bottom)
                self.assertLessEqual(box[3], self.size[1])
                self.assertLessEqual(box[2], self.size[0])

    def test_every_option_is_scored_and_the_best_is_kept(self):
        plan = self.plan(14)
        scores = {layout: score for layout, score, _lines, _photos in plan.alternatives}
        self.assertAlmostEqual(plan.score, max(score for _l, score, *_ in plan.alternatives),
                               delta=0.001)
        self.assertIn("side", scores)
        self.assertIn("none", scores)


class RoutePreparationTests(unittest.TestCase):
    def test_gps_track_replaces_the_photo_route(self):
        items = [photo(i) for i in range(4)]
        track = [[(37.80 + i * 0.001, -122.40) for i in range(20)]]
        tracks, photos = _map_points([day_with(items, track)])
        self.assertEqual(len(tracks), 1)
        self.assertEqual(len(tracks[0]), 20)
        self.assertEqual(len(photos), 4)

    def test_photo_route_is_used_without_a_track(self):
        tracks, _photos = _map_points([day_with([photo(i) for i in range(4)])])
        self.assertEqual(len(tracks), 1)
        self.assertEqual(len(tracks[0]), 4)

    def test_gps_jitter_is_removed_but_the_shape_stays(self):
        rng = random.Random(1)
        track = [(37.80 + i * 0.0004 + rng.uniform(-1e-5, 1e-5),
                  -122.41 + i * 0.0003 + rng.uniform(-1e-5, 1e-5)) for i in range(200)]
        prepared, _markers, _points = prepare_map([track], [])
        self.assertLess(len(prepared[0]), 20)
        self.assertEqual(prepared[0][0], track[0])
        self.assertEqual(prepared[0][-1], track[-1])

    def test_long_legs_follow_the_great_circle(self):
        brussels, san_francisco = (50.9, 4.3), (37.77, -122.42)
        prepared, _m, points = prepare_map([[brussels, san_francisco]], [brussels, san_francisco])
        arc = prepared[0]
        self.assertGreater(len(arc), 10)
        self.assertEqual(arc[0], brussels)
        self.assertEqual(arc[-1], san_francisco)
        # a flight bends towards the pole, well north of both ends
        self.assertGreater(max(lat for lat, _lon in arc), 60)
        total = sum(_angle_between(a, b) for a, b in zip(arc, arc[1:]))
        self.assertAlmostEqual(total, _angle_between(brussels, san_francisco), delta=0.5)

    def test_the_map_view_includes_the_whole_arc(self):
        brussels, san_francisco = (50.9, 4.3), (37.77, -122.42)
        _t, _m, points = prepare_map([[brussels, san_francisco]], [brussels, san_francisco])
        _lon, _lat, zoom_with_arc = _map_view(points, 1000, 800)
        _lon, _lat, zoom_ends_only = _map_view([brussels, san_francisco], 1000, 800)
        self.assertLessEqual(zoom_with_arc, zoom_ends_only)

    def test_short_legs_stay_straight(self):
        a, b = (50.80, 4.30), (50.90, 4.40)
        self.assertEqual(len(prepare_map([[a, b]], [a, b])[0][0]), 2)
        self.assertEqual(_great_circle(a, b), [a, b])

    def test_markers_that_would_overlap_are_merged(self):
        spread_out = [(50.0 + i * 0.5, 4.0 + i * 0.5) for i in range(5)]
        cluster = [(49.0 + 0.0001 * i, 3.0 + 0.0001 * i) for i in range(10)]
        _t, markers, _p = prepare_map([], spread_out + cluster)
        self.assertEqual(len(markers), 6)

    def test_map_aspect_tells_wide_from_tall_routes(self):
        wide = [(50.0, 4.0), (50.2, 9.0)]
        tall = [(45.0, 4.0), (52.0, 4.2)]
        self.assertGreater(map_aspect([wide], wide), 1.5)
        self.assertLess(map_aspect([tall], tall), 0.7)
        self.assertIsNone(map_aspect([], []))

    def test_renderer_always_draws_a_flat_map(self):
        script = Path(__file__).resolve().parents[1] / "albummaker" / "static" / "versatiles_renderer.mjs"
        text = script.read_text(encoding="utf-8")
        self.assertIn('style.projection = { type: "mercator" }', text)
        self.assertLess(text.index("style.projection"), text.index("new PNGMapRenderer"))


if __name__ == "__main__":
    unittest.main()
