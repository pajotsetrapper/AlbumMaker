# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Corrections made in the editor (a camera's clock, a file's date or location,
the order of a day's photos) and reading the photos folder again without a
restart: how they are stored, how they change the trip, and the live server's
API for them."""
import json
import shutil
import unittest
from datetime import datetime
from pathlib import Path

from albummaker import corrections as cx
from albummaker.model import DayGroup, MediaItem
from albummaker.scan import find_suspicious_dates, group_by_day

from .helpers import (TempDirMixin, AlbumMaker, install_app, item_ids, make_jpeg, read_json, run_script,
                      slides_of, write_json)

SONY = ("Sony", "ILCE-7M3")
PHONE = ("Apple", "iPhone 15")


def item(rel, when, camera=None, fallback=False, offset=None, src=""):
    detail = {"filename": rel}
    if camera:
        detail["camera"] = camera
    return MediaItem(path=Path("/x") / rel, media_type="image", dt=when, dt_is_fallback=fallback,
                     lat=None, lon=None, detail=detail, rel=rel, utc_offset=offset, utc_offset_src=src)


class ApplyCorrectionsTests(unittest.TestCase):
    def test_a_camera_clock_moves_every_photo_of_that_camera_only(self):
        a = item("a.jpg", datetime(2026, 5, 1, 23, 30), "Sony ILCE-7M3", offset=60, src="exif")
        b = item("b.jpg", datetime(2026, 5, 1, 23, 30), "Apple iPhone 15", offset=60, src="exif")
        counts = cx.apply_corrections([a, b], {"cameras": {"Sony ILCE-7M3": {"clock_offset": 3600}}})
        self.assertEqual(a.dt, datetime(2026, 5, 2, 0, 30))
        self.assertEqual(a.dt_fix, "camera")
        # the offset the file states went with the wrong clock: the day's other files decide it
        self.assertIsNone(a.utc_offset)
        self.assertIn("corrected by +1 h", a.detail["date_note"])
        self.assertEqual(b.dt, datetime(2026, 5, 1, 23, 30))
        self.assertEqual(b.utc_offset, 60)
        self.assertEqual(counts["camera"], 1)

    def test_a_file_without_a_date_is_not_moved_by_its_camera(self):
        a = item("a.jpg", datetime(2026, 5, 1, 12), "Sony ILCE-7M3", fallback=True)
        cx.apply_corrections([a], {"cameras": {"Sony ILCE-7M3": {"clock_offset": 3600}}})
        self.assertEqual(a.dt, datetime(2026, 5, 1, 12))
        self.assertTrue(a.dt_is_fallback)

    def test_a_date_set_by_hand_wins_and_leaves_unsorted(self):
        a = item("a.jpg", datetime(2026, 5, 1, 12), "Sony ILCE-7M3", fallback=True)
        a.dt_rejected = "in the future"
        cx.apply_corrections([a], {"cameras": {"Sony ILCE-7M3": {"clock_offset": 3600}},
                                   "photos": {"a.jpg": {"date": "2026-05-03T08:15:00"}}})
        self.assertEqual(a.dt, datetime(2026, 5, 3, 8, 15))
        self.assertFalse(a.dt_is_fallback)
        self.assertEqual(a.dt_rejected, "")
        self.assertEqual(a.dt_fix, "manual")
        self.assertIn("set by hand", a.detail["date_note"])

    def test_a_date_on_a_duplicate_counts_for_the_file(self):
        a = item("a.jpg", datetime(2026, 5, 1, 12))
        a.aliases = ["copy/a.jpg"]
        cx.apply_corrections([a], {"photos": {"copy/a.jpg": {"date": "2026-05-04T10:00"}}})
        self.assertEqual(a.dt, datetime(2026, 5, 4, 10, 0))

    def test_a_location_set_by_hand_wins_over_the_files_own(self):
        a = item("a.jpg", datetime(2026, 5, 1, 12))
        a.lat, a.lon = 1.0, 2.0
        cx.apply_corrections([a], {"photos": {"a.jpg": {"location": [50.85, 4.35]}}})
        self.assertEqual((a.lat, a.lon), (50.85, 4.35))
        self.assertTrue(a.location_fix)
        self.assertIn("set by hand", a.detail["gps_display"])

    def test_hand_edited_nonsense_is_ignored(self):
        a = item("a.jpg", datetime(2026, 5, 1, 12), "Sony ILCE-7M3")
        content = {"cameras": {"Sony ILCE-7M3": {"clock_offset": "soon"}, "x": 3},
                   "photos": {"a.jpg": {"date": "yesterday", "location": [200, 4]}}}
        cx.apply_corrections([a], content)
        self.assertEqual(a.dt, datetime(2026, 5, 1, 12))
        self.assertIsNone(a.lat)
        self.assertEqual(a.dt_fix, "")

    def test_the_date_check_trusts_a_date_set_by_hand(self):
        items = [item(f"{i}.jpg", datetime(2026, 5, 1, 9, i)) for i in range(6)]
        odd = item("odd.jpg", datetime(2010, 1, 1))
        cx.apply_corrections([odd], {"photos": {"odd.jpg": {"date": "2010-01-01T10:00"}}})
        flagged = [it.rel for it, _ in find_suspicious_dates(items + [odd])]
        self.assertEqual(flagged, [])


class DayOrderTests(unittest.TestCase):
    def day(self, *names):
        items = [item(n, datetime(2026, 5, 1, 9, i)) for i, n in enumerate(names)]
        return group_by_day(items)

    def test_the_saved_order_is_used_and_new_files_go_in_by_time(self):
        days = self.day("a", "b", "c", "d", "e")
        cx.apply_day_orders(days, {"days": {"2026-05-01": {"order": ["d", "a", "c"]}}})
        # b (09:01) goes right after a (09:00), the listed photo taken last before it;
        # e (09:04) after d (09:03)
        self.assertEqual([it.rel for it in days[0].items], ["d", "e", "a", "b", "c"])
        self.assertTrue(days[0].custom_order)

    def test_the_route_stays_in_time_order(self):
        days = self.day("a", "b")
        for i, it in enumerate(days[0].items):
            it.lat, it.lon = float(i), 0.0
        cx.apply_day_orders(days, {"days": {"2026-05-01": {"order": ["b", "a"]}}})
        self.assertEqual([it.rel for it in days[0].items], ["b", "a"])
        self.assertEqual(days[0].route, [[0.0, 0.0], [1.0, 0.0]])

    def test_an_order_naming_no_file_of_the_day_changes_nothing(self):
        days = self.day("a", "b")
        cx.apply_day_orders(days, {"days": {"2026-05-01": {"order": ["gone"]}}})
        self.assertEqual([it.rel for it in days[0].items], ["a", "b"])
        self.assertFalse(days[0].custom_order)


class StoringTests(unittest.TestCase):
    def test_setting_and_clearing_keep_the_file_tidy(self):
        c = {"photos": {"a.jpg": {"caption": "hi"}, "dup.jpg": {"date": "2026-01-01T00:00:00"}}}
        cx.set_photo_date(c, "a.jpg", datetime(2026, 5, 3, 14, 22, 5), aliases=["dup.jpg"])
        self.assertEqual(c["photos"]["a.jpg"], {"caption": "hi", "date": "2026-05-03T14:22:05"})
        self.assertNotIn("dup.jpg", c["photos"])          # the copy can't disagree
        cx.set_photo_date(c, "a.jpg", None)
        self.assertEqual(c["photos"]["a.jpg"], {"caption": "hi"})
        cx.set_photo_location(c, "b.jpg", (50.1234567, 4.1))
        self.assertEqual(c["photos"]["b.jpg"], {"location": [50.123457, 4.1]})
        cx.set_photo_location(c, "b.jpg", None)
        self.assertNotIn("b.jpg", c["photos"])
        cx.set_camera_clock(c, "Sony ILCE-7M3", -40)
        self.assertEqual(c["cameras"], {"Sony ILCE-7M3": {"clock_offset": -40}})
        cx.set_camera_clock(c, "Sony ILCE-7M3", 0)
        self.assertNotIn("cameras", c)
        cx.set_day_order(c, "2026-05-01", ["b", "a"])
        self.assertEqual(c["days"]["2026-05-01"], {"order": ["b", "a"]})
        cx.set_day_order(c, "2026-05-01", None)
        self.assertEqual(c["days"]["2026-05-01"], {})

    def test_the_signature_only_follows_what_changes_the_sorting(self):
        base = {"title": "T", "photos": {"a.jpg": {"caption": "x"}}}
        sig = cx.corrections_signature(base)
        self.assertEqual(sig, cx.corrections_signature({**base, "title": "Other"}))
        self.assertNotEqual(sig, cx.corrections_signature({**base, "cameras": {"S": {"clock_offset": 1}}}))
        self.assertNotEqual(sig, cx.corrections_signature(
            {**base, "photos": {"a.jpg": {"caption": "x", "date": "2026-01-01T00:00"}}}))
        self.assertNotEqual(sig, cx.corrections_signature({**base, "days": {"d": {"order": ["a.jpg"]}}}))

    def test_offsets_read_well(self):
        self.assertEqual(cx.clock_text(3780), "+1:03:00")
        self.assertEqual(cx.clock_text(-40), "-0:00:40")
        self.assertEqual(cx.clock_text(2 * 86400 + 5), "+2d 0:00:05")
        self.assertEqual(cx.clock_text(0), "")
        self.assertEqual(cx.format_offset(3780), "+1 h 03 min")
        self.assertEqual(cx.format_offset(-40), "-40 s")

    def test_typed_dates(self):
        self.assertEqual(cx.parse_local_datetime("2026-05-03T14:22"), datetime(2026, 5, 3, 14, 22))
        self.assertEqual(cx.parse_local_datetime("2026-05-03 14:22:05+02:00"), datetime(2026, 5, 3, 14, 22, 5))
        for bad in ("", "tomorrow", "0001-01-01T00:00", None, 5):
            self.assertIsNone(cx.parse_local_datetime(bad), bad)


def corrections_trip(photos: Path):
    """Two days. The Sony's clock was a day behind, so its photo is filed on May 1
    instead of May 2. One file has no date at all."""
    make_jpeg(photos / "phone1.jpg", "2026:05:01 09:00:00", camera=PHONE, color=(200, 10, 10))
    make_jpeg(photos / "phone2.jpg", "2026:05:01 10:00:00", camera=PHONE, color=(10, 200, 10))
    make_jpeg(photos / "phone3.jpg", "2026:05:01 11:00:00", camera=PHONE, color=(10, 10, 200))
    make_jpeg(photos / "phone4.jpg", "2026:05:02 12:00:00", camera=PHONE, color=(200, 200, 10))
    make_jpeg(photos / "sony1.jpg", "2026:05:01 14:30:00", camera=SONY, color=(10, 200, 200))
    make_jpeg(photos / "nodate.jpg", None, color=(1, 2, 3))


class LiveCorrectionsTests(TempDirMixin, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = cls.make_tmp()
        cls.app = install_app(cls.tmp / "app")
        cls.photos = cls.tmp / "photos"
        corrections_trip(cls.photos)
        write_json(cls.tmp / "content.json", {})
        cls.server = AlbumMaker(cls.app, cls.photos, cls.tmp).start()
        cls.addClassCleanup(cls.server.stop)
        cls._resets = 0

    def setUp(self):
        type(self)._resets += 1
        write_json(self.server.content, {"_test_reset": self._resets})

    def post(self, path, body):
        return self.server.post_json(path, body)

    def day_files(self, day):
        return [s["detail"]["filename"] for s in slides_of(self.server.text(f"/day/{day}"))]

    def test_shifting_a_camera_from_one_of_its_photos(self):
        self.assertIn("sony1.jpg", self.day_files("2026-05-01"))
        status, res = self.post("/api/camera-clock", {"camera": "Sony ILCE-7M3", "rel": "sony1.jpg",
                                                      "time": "2026-05-02T14:30"})
        self.assertEqual(status, 200, res)
        self.assertEqual(res["offset"], 86400)
        self.assertEqual(res["date_key"], "2026-05-02")
        self.assertEqual(res["href"], f"/day/2026-05-02#p={res['key']}")
        self.assertEqual(read_json(self.server.content)["cameras"], {"Sony ILCE-7M3": {"clock_offset": 86400}})
        self.assertNotIn("sony1.jpg", self.day_files("2026-05-01"))
        self.assertEqual(self.day_files("2026-05-02"), ["phone4.jpg", "sony1.jpg"])
        slide = next(s for s in slides_of(self.server.text("/day/2026-05-02")) if s["detail"]["filename"] == "sony1.jpg")
        self.assertEqual(slide["dt_fix"], "camera")
        self.assertEqual(slide["camera"], "Sony ILCE-7M3")

    def test_the_camera_clocks_panel_lists_the_cameras(self):
        write_json(self.server.content, {"cameras": {"Sony ILCE-7M3": {"clock_offset": 3780}}})
        home = self.server.text("/")
        self.assertIn('data-camera="Apple iPhone 15"', home)
        self.assertIn('value="+1:03:00"', home)
        self.assertNotIn("camera-clocks", self.server.text("/?preview=1"))     # visitors never see it

    def test_setting_a_camera_clock_directly_and_clearing_it(self):
        status, res = self.post("/api/camera-clock", {"camera": "Sony ILCE-7M3", "offset": 86400})
        self.assertEqual(status, 200, res)
        self.assertIn("sony1.jpg", self.day_files("2026-05-02"))
        status, _ = self.post("/api/camera-clock", {"camera": "Sony ILCE-7M3", "offset": 0})
        self.assertEqual(status, 200)
        self.assertNotIn("cameras", read_json(self.server.content))
        self.assertIn("sony1.jpg", self.day_files("2026-05-01"))

    def test_camera_clock_requests_that_make_no_sense_are_refused(self):
        for body in ({"camera": "Nikon Z9", "offset": 60},                      # not in this trip
                     {"camera": "Sony ILCE-7M3", "offset": "an hour"},
                     {"camera": "Sony ILCE-7M3", "offset": 10 ** 12},
                     {"camera": "Sony ILCE-7M3", "rel": "phone1.jpg", "time": "2026-05-01T09:00"},
                     {"camera": "Sony ILCE-7M3", "rel": "sony1.jpg", "time": "noon"}):
            status, res = self.post("/api/camera-clock", body)
            self.assertEqual(status, 400, body)
            self.assertFalse(res["ok"])
        self.assertNotIn("cameras", read_json(self.server.content))

    def test_a_file_without_a_date_gets_one(self):
        self.assertEqual(self.day_files("unknown"), ["nodate.jpg"])
        status, res = self.post("/api/photo-date", {"rel": "nodate.jpg", "date": "2026-05-01T10:30"})
        self.assertEqual(status, 200, res)
        self.assertEqual(res["date_key"], "2026-05-01")
        self.assertEqual(read_json(self.server.content)["photos"]["nodate.jpg"], {"date": "2026-05-01T10:30:00"})
        self.assertEqual(self.day_files("2026-05-01"), ["phone1.jpg", "phone2.jpg", "nodate.jpg", "phone3.jpg",
                                                        "sony1.jpg"])
        self.assertEqual(self.server.get("/day/unknown")[0], 404)     # nothing left there
        status, res = self.post("/api/photo-date", {"rel": "nodate.jpg", "date": None})
        self.assertEqual(status, 200)
        self.assertEqual(res["date_key"], "unknown")

    def test_bad_dates_are_refused(self):
        for date in ("noon", "0001-01-01T00:00", 12):
            status, _ = self.post("/api/photo-date", {"rel": "phone1.jpg", "date": date})
            self.assertEqual(status, 400, date)
        self.assertEqual(self.post("/api/photo-date", {"rel": "nope.jpg", "date": "2026-05-01T10:00"})[0], 400)

    def test_a_location_set_by_hand(self):
        status, res = self.post("/api/location", {"rel": "phone2.jpg", "location": [50.8467, 4.3525]})
        self.assertEqual(status, 200, res)
        self.assertEqual((res["lat"], res["lon"]), (50.8467, 4.3525))
        slide = next(s for s in slides_of(self.server.text("/day/2026-05-01")) if s["detail"]["filename"] == "phone2.jpg")
        self.assertEqual((slide["lat"], slide["lon"]), (50.8467, 4.3525))
        self.assertTrue(slide["location_fix"])
        self.assertIn("set by hand", slide["detail"]["gps_display"])
        self.assertEqual(self.post("/api/location", {"rel": "phone2.jpg", "location": [95, 0]})[0], 400)
        self.post("/api/location", {"rel": "phone2.jpg", "location": None})
        self.assertEqual(read_json(self.server.content).get("photos", {}), {})

    def test_the_order_of_a_day(self):
        status, res = self.post("/api/day-order", {"date": "2026-05-01",
                                                   "order": ["sony1.jpg", "phone1.jpg", "phone3.jpg", "phone2.jpg"]})
        self.assertEqual(status, 200, res)
        self.assertEqual(self.day_files("2026-05-01"), ["sony1.jpg", "phone1.jpg", "phone3.jpg", "phone2.jpg"])
        self.assertIn("customOrder: true", self.server.text("/day/2026-05-01"))
        # the print album and the visitor's page get the same order
        self.assertEqual([s["detail"]["filename"] for s in slides_of(self.server.text("/day/2026-05-01?preview=1"))],
                         ["sony1.jpg", "phone1.jpg", "phone3.jpg", "phone2.jpg"])
        self.post("/api/day-order", {"date": "2026-05-01", "order": None})
        self.assertEqual(self.day_files("2026-05-01"), ["phone1.jpg", "phone2.jpg", "phone3.jpg", "sony1.jpg"])

    def test_an_order_with_a_photo_of_another_day_is_refused(self):
        for order in (["phone4.jpg"], ["phone1.jpg", "phone1.jpg"], "phone1.jpg"):
            status, _ = self.post("/api/day-order", {"date": "2026-05-01", "order": order})
            self.assertEqual(status, 400, order)

    def test_a_correction_typed_into_the_file_shows_without_a_restart(self):
        write_json(self.server.content, {"photos": {"phone1.jpg": {"date": "2026-05-02T08:00:00"}}})
        self.assertEqual(self.day_files("2026-05-02"), ["phone1.jpg", "phone4.jpg"])

    def test_edits_that_look_at_the_trip_while_saving_do_not_lock_up_the_server(self):
        # setting the trip cover checks the photo while trip_content.json is being saved;
        # the trip itself is read through the content file, so that must not wait on itself
        self.server.request("GET", "/", timeout=10)
        status, res = self.post("/api/trip-cover", {"rel": "phone1.jpg"})
        self.assertEqual(status, 200, res)
        self.assertEqual(self.server.request("GET", "/day/2026-05-01", timeout=10)[0], 200)

    def test_the_viewer_offers_the_correct_panel_to_editors_only(self):
        self.assertIn('id="fix-time"', self.server.text("/day/2026-05-01"))
        self.assertNotIn('id="fix-time"', self.server.text("/day/2026-05-01?preview=1"))
        slide = slides_of(self.server.text("/day/2026-05-01?preview=1"))[0]
        self.assertNotIn("edit_time", slide)
        self.assertNotIn("camera", slide)


class RescanTests(TempDirMixin, unittest.TestCase):
    def setUp(self):
        self.tmp = self.make_tmp()
        self.app = install_app(self.tmp / "app")
        self.photos = self.tmp / "photos"
        make_jpeg(self.photos / "a.jpg", "2026:05:01 09:00:00", color=(200, 10, 10))
        make_jpeg(self.photos / "b.jpg", "2026:05:01 10:00:00", color=(10, 200, 10))
        write_json(self.tmp / "content.json", {})
        self.server = AlbumMaker(self.app, self.photos, self.tmp).start()
        self.addCleanup(self.server.stop)

    def test_new_and_removed_files_show_up_without_a_restart(self):
        make_jpeg(self.photos / "c.jpg", "2026:05:03 09:00:00", color=(10, 10, 200))
        (self.photos / "b.jpg").unlink()
        status, res = self.server.post_json("/api/rescan", {})
        self.assertEqual(status, 200, res)
        self.assertEqual((res["added"], res["removed"], res["files"], res["days"]), (1, 1, 2, 2))
        self.assertEqual(len(item_ids(self.server, "2026-05-03")), 1)
        self.assertEqual(len(item_ids(self.server, "2026-05-01")), 1)
        home = self.server.text("/")
        self.assertIn("/day/2026-05-03", home)

    def test_an_empty_folder_keeps_the_trip_as_it_was(self):
        shutil.move(str(self.photos), str(self.tmp / "away"))
        self.photos.mkdir()
        status, res = self.server.post_json("/api/rescan", {})
        self.assertEqual(status, 400)
        self.assertIn("Nothing was changed", res["error"])
        self.assertEqual(len(item_ids(self.server, "2026-05-01")), 2)
        # sorting again after an edit still starts from the files found before
        status, _ = self.server.post_json("/api/day-order", {"date": "2026-05-01", "order": ["b.jpg", "a.jpg"]})
        self.assertEqual(status, 200)
        self.assertEqual(len(item_ids(self.server, "2026-05-01")), 2)

    def test_visitors_cannot_rescan(self):
        status, _ = self.server.post_json("/api/rescan", {}, {"Origin": "http://evil.example"})
        self.assertEqual(status, 403)


class StaticBuildCorrectionsTests(TempDirMixin, unittest.TestCase):
    def test_generate_site_and_the_print_pipeline_use_the_corrections(self):
        tmp = self.make_tmp()
        app = install_app(tmp / "app")
        photos = tmp / "photos"
        corrections_trip(photos)
        write_json(photos / "trip_content.json", {
            "cameras": {"Sony ILCE-7M3": {"clock_offset": 86400}},
            "photos": {"nodate.jpg": {"date": "2026-05-02T13:00:00"}},
            "days": {"2026-05-01": {"order": ["phone3.jpg", "phone1.jpg", "phone2.jpg"]}},
        })
        result = run_script(app, "generate_site.py", "-i", photos, "-o", tmp / "site")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        day1 = slides_of((tmp / "site" / "days" / "2026-05-01.html").read_text(encoding="utf-8"))
        day2 = slides_of((tmp / "site" / "days" / "2026-05-02.html").read_text(encoding="utf-8"))
        self.assertEqual([s["detail"]["filename"] for s in day1], ["phone3.jpg", "phone1.jpg", "phone2.jpg"])
        self.assertEqual([s["detail"]["filename"] for s in day2], ["phone4.jpg", "nodate.jpg", "sony1.jpg"])
        self.assertFalse((tmp / "site" / "days" / "unknown.html").exists())
        # a static site is for visitors: no editing data in it
        self.assertNotIn("edit_time", json.dumps(day1))


if __name__ == "__main__":
    unittest.main()
