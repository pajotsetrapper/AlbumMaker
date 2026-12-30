# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Print album robustness: emoji and other scripts, text sizes, story continuation,
colour profiles, the page memory budget, cover titles, and the map renderer process."""

import sys
import tempfile
import textwrap
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image, ImageDraw

from albummaker import print_album as P
from albummaker import versatiles as V


def _draw(width=2000):
    return ImageDraw.Draw(Image.new("RGB", (width, 200), "white"))


class EmojiAndScriptTests(unittest.TestCase):
    def test_emoji_at_a_size_the_bitmap_font_lacks_are_drawn_in_colour(self):
        # Apple Color Emoji / Noto Color Emoji only load at a few pixel sizes; 37 is none of them
        if P._emoji_font(37) is None:
            self.skipTest("no emoji font on this computer")
        image = Image.new("RGB", (200, 80), "white")
        P._draw_text(ImageDraw.Draw(image), (10, 10), "🙂", font=P._font(37), fill="black")
        colours = {pixel for pixel in image.getdata() if len(set(pixel)) > 1}
        self.assertTrue(colours, "the emoji was not drawn in colour")
        self.assertGreater(P._measure(_draw(), "🙂", P._font(37)), 20)

    def test_characters_the_page_font_lacks_use_a_font_that_has_them(self):
        font = P._font(40)
        if P._has_glyph(font, "日"):
            self.skipTest("the page font has CJK glyphs itself")
        if P._fallback_font("日", 40) is None:
            self.skipTest("no CJK font on this computer")
        runs = P._text_runs("Tokyo 日本", font)
        self.assertEqual(runs[0][1], font)
        self.assertIsNot(runs[-1][1], font)
        self.assertEqual(runs[-1][0], "日本")

    def test_latin_text_stays_one_run(self):
        font = P._font(40)
        self.assertEqual(P._text_runs("Café in Zürich", font), [("Café in Zürich", font, False)])


class TextSizeTests(unittest.TestCase):
    def tearDown(self):
        P._set_text_dpi(P.DPI)

    def test_captions_and_story_text_have_a_minimum_size_in_points(self):
        P._set_text_dpi(300)
        small_page = 1200                 # an A6-like page at 300 DPI
        font, _line, _pad = P._caption_format(small_page, "classic")
        self.assertGreaterEqual(font.size, round(7 * 300 / 72))
        font_size = P._fit_story_text(_draw(small_page), "Some text", (small_page, 1700),
                                      1000, 0, 1500)[0]
        self.assertGreaterEqual(font_size, round(9 * 300 / 72))

    def test_the_minimum_follows_the_resolution(self):
        P._set_text_dpi(600)
        font, _line, _pad = P._caption_format(2400, "classic")
        self.assertGreaterEqual(font.size, round(7 * 600 / 72))


class StoryContinuationTests(unittest.TestCase):
    def test_text_left_over_is_the_source_text_not_the_wrapped_lines(self):
        story = " ".join(f"word{n}" for n in range(400)) + "\n\nSecond paragraph here."
        result = P._fit_story_text(_draw(), story, (2000, 1400), 600, 0, 300)
        lines, remaining_text = result[2], result[5]
        self.assertTrue(remaining_text)
        # one paragraph that was only wrapped comes back as one line, ready to wrap again
        first, _sep, rest = remaining_text.partition("\n")
        self.assertNotIn("\n", first)
        self.assertEqual(rest.strip(), "Second paragraph here.")
        shown = " ".join(lines).split()
        self.assertEqual(shown + remaining_text.split(), story.split())


class ClipLinesTests(unittest.TestCase):
    def test_cut_lines_end_in_an_ellipsis_that_fits(self):
        draw, font = _draw(), P._font(30)
        lines = ["one two three", "four five six", "seven eight nine", "ten eleven"]
        clipped = P._clip_lines(draw, lines, font, 400, 3)
        self.assertEqual(len(clipped), 3)
        self.assertTrue(clipped[-1].endswith("…"))
        self.assertLessEqual(P._measure(draw, clipped[-1], font), 400)
        self.assertEqual(P._clip_lines(draw, lines[:2], font, 400, 3), lines[:2])


class ColourProfileTests(unittest.TestCase):
    def test_a_broken_colour_profile_prints_as_srgb_instead_of_stopping(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jpg"
            # says it is an RGB profile (so it is kept when the photo is opened), but is garbage
            broken = b"\0" * 16 + b"RGB " + b"\xff" * 300
            Image.new("RGB", (64, 48), (200, 30, 30)).save(path, icc_profile=broken)
            P.BAD_COLOUR_PROFILES.clear()
            with mock.patch("sys.stderr"):
                image = P._photo_image(SimpleNamespace(path=path), (64, 48), "#ffffff")
            self.assertEqual(image.size, (64, 48))
            self.assertIn(path, P.BAD_COLOUR_PROFILES)
            image.close()
            P.BAD_COLOUR_PROFILES.clear()

    def test_a_profile_is_turned_into_a_transform_once(self):
        from PIL import ImageCms
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        P._ICC_TRANSFORMS.clear()
        with mock.patch.object(P.ImageCms, "buildTransform", wraps=ImageCms.buildTransform) as build:
            self.assertIsNotNone(P._srgb_transform(profile, "RGB"))
            self.assertIsNotNone(P._srgb_transform(profile, "RGB"))
        self.assertEqual(build.call_count, 1)


class PageBudgetTests(unittest.TestCase):
    def test_big_pages_are_drawn_fewer_at_a_time(self):
        with mock.patch.object(P, "_RENDER_WORKERS", 16):
            self.assertEqual(P._PageBudget((100, 100)).slots, 16)
            huge = P._PageBudget((14000, 10000))         # a large book at 600 DPI
            self.assertEqual(huge.slots, 1)

    def test_a_double_page_never_waits_for_more_slots_than_exist(self):
        with mock.patch.object(P, "_RENDER_WORKERS", 4):
            budget = P._PageBudget((14000, 10000))
        done = threading.Event()

        def spread():
            budget.release(budget.acquire(2))
            done.set()

        threading.Thread(target=spread, daemon=True).start()
        self.assertTrue(done.wait(5))


class MapBoxTests(unittest.TestCase):
    def test_a_map_squeezed_off_the_page_is_left_out(self):
        canvas = Image.new("RGB", (400, 400), "white")
        day = SimpleNamespace(track=[], items=[SimpleNamespace(
            lat=50.0, lon=4.0, has_gps=True, dt_is_fallback=False)], route_info=None)
        renderer = mock.Mock()
        P._draw_map(canvas, (20, 380, 380, 360), [day], P.STYLES["classic"], renderer)
        renderer.render.assert_not_called()


# A stand-in for the Node.js renderer: crashes or hangs on its first start (as chosen by
# the MODE file), answers properly after that, and prints stray output before each answer.
_FAKE_RENDERER = textwrap.dedent("""
    import json, sys, time
    from pathlib import Path
    from PIL import Image
    state = Path(__file__).with_suffix(".state")
    mode = Path(__file__).with_suffix(".mode").read_text()
    first_run = not state.exists()
    state.write_text("started")
    for line in sys.stdin:
        request = json.loads(line)
        if first_run and mode == "crash":
            sys.exit(3)
        if first_run and mode == "hang":
            time.sleep(60)
        print("a library talking on stdout", flush=True)
        print(json.dumps({"ok": True, "id": request["id"] + 1000}), flush=True)   # someone else's
        Image.new("RGB", (request["width"], request["height"]), "green").save(request["output"])
        print(json.dumps({"ok": True, "id": request["id"]}), flush=True)
""")


class RendererProcessTests(unittest.TestCase):
    def renderer(self, mode: str):
        tmp = Path(tempfile.mkdtemp())
        script = tmp / "fake.py"
        script.write_text(_FAKE_RENDERER)
        script.with_suffix(".mode").write_text(mode)
        renderer = V.VersaTilesRenderer()
        renderer._script = script        # use the stand-in instead of the bundled .mjs
        return renderer

    def render(self, renderer):
        style = SimpleNamespace(route="#f00", accent="#0f0", panel="#fff")
        with mock.patch.object(V, "_node_executable", return_value=Path(sys.executable)):
            return renderer.render(300, 200, 96, [], [(50.0, 4.0), (50.1, 4.1)], style)

    def test_a_renderer_that_crashed_is_started_again(self):
        with self.renderer("crash") as renderer:
            with self.render(renderer) as image:
                self.assertEqual(image.getpixel((5, 5)), (0, 128, 0))
            with self.render(renderer) as image:           # and keeps working
                self.assertEqual(image.size, (300, 200))

    def test_a_renderer_that_hangs_is_stopped_and_started_again(self):
        with self.renderer("hang") as renderer:
            renderer.RENDER_TIMEOUT = 2
            with self.render(renderer) as image:
                self.assertEqual(image.getpixel((5, 5)), (0, 128, 0))

    def test_nothing_is_opened_before_the_first_map(self):
        renderer = V.VersaTilesRenderer()
        self.assertIsNone(renderer._stderr)
        self.assertIsNone(renderer._process)
        renderer.close()


if __name__ == "__main__":
    unittest.main()
