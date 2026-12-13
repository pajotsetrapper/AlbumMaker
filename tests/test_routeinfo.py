# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Route info on the maps: parsing, climbing, formatting, the site and the printed album."""

import argparse
import tempfile
import unittest
from pathlib import Path

from albummaker.cli import add_location_args
from albummaker.gpx import read_gpx
from albummaker.model import DayGroup
from albummaker.routeinfo import (climb_m, day_route_info, format_route_info, parse_route_info,
                                  sum_route_info)


class ParseTests(unittest.TestCase):
    def test_choices(self):
        self.assertEqual(parse_route_info(""), ())
        self.assertEqual(parse_route_info("none"), ())
        self.assertEqual(parse_route_info("all"), ("distance", "ascent", "descent"))
        self.assertEqual(parse_route_info("descent, distance"), ("distance", "descent"))

    def test_unknown_is_refused(self):
        with self.assertRaises(ValueError):
            parse_route_info("speed")

    def test_off_by_default_on_the_command_line(self):
        parser = argparse.ArgumentParser()
        add_location_args(parser)
        self.assertEqual(parser.parse_args([]).route_info, ())
        self.assertEqual(parser.parse_args(["--route-info", "ascent"]).route_info, ("ascent",))
        with self.assertRaises(SystemExit):
            parser.parse_args(["--route-info", "bogus"])


class ClimbTests(unittest.TestCase):
    def test_steady_climb_and_descent(self):
        up = list(range(0, 101, 5))
        ascent, descent = climb_m(up + up[::-1][1:])
        self.assertAlmostEqual(ascent, 100, delta=15)
        self.assertAlmostEqual(descent, 100, delta=15)

    def test_gps_wobble_is_not_climbing(self):
        ascent, descent = climb_m([100, 101, 100, 101, 100, 101] * 10)
        self.assertEqual((ascent, descent), (0.0, 0.0))

    def test_missing_elevations(self):
        self.assertIsNone(climb_m([None, None, None]))
        self.assertIsNone(climb_m([1.0]))


class FormatTests(unittest.TestCase):
    def day(self, km, ascent=None, descent=None):
        d = DayGroup(date_key="2026-01-01", date_obj=None, track_km=km)
        d.ascent_m, d.descent_m = ascent, descent
        return d

    def test_selection_and_format(self):
        d = self.day(12.44, 1450.2, 380.0)
        self.assertEqual(format_route_info(day_route_info(d, ("distance",))), "12.4 km")
        self.assertEqual(format_route_info(day_route_info(d, ("distance", "ascent", "descent"))),
                         "12.4 km \u00b7 1 450 m up \u00b7 380 m down")

    def test_unknown_climb_is_left_out(self):
        self.assertEqual(day_route_info(self.day(5.0), ("ascent",)), {})

    def test_sum(self):
        total = sum_route_info([{"distance": 1.5, "ascent": 10.0}, {"distance": 2.0}])
        self.assertEqual(total, {"distance": 3.5, "ascent": 10.0})

    def test_long_distance_has_no_decimals(self):
        self.assertEqual(format_route_info({"distance": 123.4}), "123 km")


class GpxElevationTests(unittest.TestCase):
    def test_read_gpx_elevations(self):
        gpx = ('<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
               '<trkpt lat="1" lon="2"><ele>10.5</ele><time>2026-01-01T10:00:00Z</time></trkpt>'
               '<trkpt lat="1.1" lon="2"><time>2026-01-01T10:01:00Z</time></trkpt>'
               '</trkseg></trk></gpx>')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.gpx"
            path.write_text(gpx, encoding="utf-8")
            plain = read_gpx(path)
            rich = read_gpx(path, elevations=True)
        self.assertEqual(len(plain[0][0]), 3)
        self.assertEqual([p[3] for p in rich[0]], [10.5, None])


class DayTrackTests(unittest.TestCase):
    def test_day_gets_its_climb_from_the_track_elevations(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from albummaker import gpx

        def ts(minute):
            return datetime(2026, 3, 29, 10, minute, tzinfo=timezone.utc).timestamp()

        # 30 points a few metres apart climbing 0 → 58 m, then 20 m down
        elevations = [2.0 * i for i in range(30)] + [58 - 2.0 * i for i in range(1, 11)]
        points = [(ts(i), i / 1000, 0.0, e) for i, e in enumerate(elevations)]
        track = gpx.Track([points])
        day = SimpleNamespace(date_key="2026-03-29", is_unknown=False)
        zones = gpx.TimeZones([], tz_offset_hours=0)
        gpx.attach_day_tracks([day], track, zones)
        self.assertGreater(day.ascent_m, 40)
        self.assertGreater(day.descent_m, 10)

    def test_without_elevations_there_is_no_climb(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from albummaker import gpx
        points = [(datetime(2026, 3, 29, 10, i, tzinfo=timezone.utc).timestamp(), i / 1000, 0.0)
                  for i in range(10)]
        day = SimpleNamespace(date_key="2026-03-29", is_unknown=False)
        gpx.attach_day_tracks([day], gpx.Track([points]), gpx.TimeZones([], tz_offset_hours=0))
        self.assertIsNone(getattr(day, "ascent_m", None))


class PrintChipTests(unittest.TestCase):
    def render(self, route_info):
        from contextlib import contextmanager
        from unittest import mock
        from PIL import Image
        from albummaker import print_album as pa
        day = DayGroup(date_key="2026-01-01", date_obj=None)
        day.route_info = route_info

        class Renderer:
            @contextmanager
            def render(self, w, h, dpi, tracks, points, style):
                yield Image.new("RGB", (w, h), "#808080")

        canvas = Image.new("RGB", (1600, 1000), "white")
        with mock.patch.object(pa, "_map_points", return_value=([], [(1.0, 2.0)])):
            pa._draw_map(canvas, (0, 0, 1600, 1000), [day], pa.STYLES["classic"], Renderer())
        return canvas

    def test_chip_only_when_there_is_route_info(self):
        plain = self.render({})
        chip = self.render({"distance": 12.4, "ascent": 450.0})
        self.assertNotEqual(plain.tobytes(), chip.tobytes())
        # the chip is in the top left corner of the map; the rest is the same
        self.assertEqual(plain.crop((0, 600, 1600, 1000)).tobytes(),
                         chip.crop((0, 600, 1600, 1000)).tobytes())


class SiteTemplateTests(unittest.TestCase):
    def test_every_design_passes_the_label_to_its_day_map(self):
        root = Path(__file__).resolve().parent.parent / "albummaker" / "templates"
        for name in ("day.html", "cinema/day.html", "journal/day.html", "scrapbook/day.html"):
            text = (root / name).read_text(encoding="utf-8")
            self.assertIn("{{ track_json }}, {{ route_info_json }}", text, name)

    def test_label_is_empty_unless_asked_for(self):
        from albummaker.render import format_route_info
        self.assertEqual(format_route_info({}), "")
        self.assertEqual(format_route_info({"distance": 3.0}), "3.0 km")


if __name__ == "__main__":
    unittest.main()
