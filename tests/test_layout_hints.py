"""Print-album layout hints ("full" page / "spread"): content layer and page planner.

Run from the project folder:   python -m unittest discover -s tests -t .
"""
import random
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from albummaker.content import LAYOUTS, photo_entry, set_photo_fields
from albummaker.model import DayGroup, MediaItem
from albummaker.print_album import STYLES, _hint_notes, _page_geometry, _plan_album, _spreads_aligned
from albummaker.print_layout import SpreadSpec, plan_photo_units


# ---------------------------------------------------------------- content layer
def setUpModule():
    # the planner remembers caption layouts; tests that patch text measuring must not see old ones
    from albummaker.print_album import _CAPTION_CACHE
    _CAPTION_CACHE.clear()


class ContentLayoutTests(unittest.TestCase):
    def favorite(self, content, rel="a.jpg", **kw):
        return set_photo_fields(content, rel, favorite=True, **kw)

    def test_layout_values(self):
        self.assertEqual(LAYOUTS, ("full", "spread", "plain"))

    def test_hint_needs_a_favorite(self):
        c = {}
        set_photo_fields(c, "a.jpg", layout="full")
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "")          # stored, not in effect
        self.assertEqual(c["photos"]["a.jpg"]["layout"], "full")
        set_photo_fields(c, "a.jpg", favorite=True)
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "full")      # in effect once favorited

    def test_unfavorite_keeps_the_hint_for_later(self):
        c = {}
        self.favorite(c, layout="spread")
        set_photo_fields(c, "a.jpg", favorite=False)
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "")
        set_photo_fields(c, "a.jpg", favorite=True)
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "spread")

    def test_one_value_only(self):
        c = {}
        self.favorite(c, layout="full")
        self.assertEqual(set_photo_fields(c, "a.jpg", layout="spread")["layout"], "spread")
        self.assertEqual(c["photos"]["a.jpg"]["layout"], "spread")       # replaced, not added
        self.assertEqual(set_photo_fields(c, "a.jpg", layout="")["layout"], "")
        self.assertNotIn("layout", c["photos"]["a.jpg"])                 # only non-defaults are stored

    def test_plain_is_a_third_value_that_replaces_the_others(self):
        c = {}
        self.favorite(c, layout="spread")
        self.assertEqual(set_photo_fields(c, "a.jpg", layout="plain")["layout"], "plain")
        self.assertEqual(c["photos"]["a.jpg"]["layout"], "plain")
        c = {"photos": {"b.jpg": {"favorite": True, "layout": "plain"}}}
        self.assertEqual(photo_entry(c, "b.jpg")["layout"], "plain")
        set_photo_fields(c, "b.jpg", hidden=True)
        self.assertEqual(photo_entry(c, "b.jpg")["layout"], "")          # only for visible favourites

    def test_unknown_value_is_refused_and_ignored_when_hand_edited(self):
        with self.assertRaises(ValueError):
            set_photo_fields({}, "a.jpg", layout="both")
        c = {"photos": {"a.jpg": {"favorite": True, "layout": "both"}}}
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "")
        c = {"photos": {"a.jpg": {"favorite": True, "layout": True}}}
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "")

    def test_hidden_photo_has_no_hint_in_effect(self):
        c = {}
        self.favorite(c, layout="full")
        set_photo_fields(c, "a.jpg", hidden=True)
        self.assertEqual(photo_entry(c, "a.jpg")["layout"], "")

    def test_other_fields_untouched(self):
        c = {}
        set_photo_fields(c, "a.jpg", caption="Hello", favorite=True)
        set_photo_fields(c, "a.jpg", layout="full")
        e = photo_entry(c, "a.jpg")
        self.assertEqual((e["caption"], e["favorite"], e["layout"]), ("Hello", True, "full"))

    def test_duplicates_never_disagree(self):
        c = {"photos": {"copy.jpg": {"favorite": True, "layout": "spread"}}}
        # only the duplicate carries a hint: it applies to the photo (as its favorite flag does)
        self.assertEqual(photo_entry(c, "a.jpg", ("copy.jpg",))["layout"], "spread")
        c["photos"]["a.jpg"] = {"favorite": True}
        self.assertEqual(photo_entry(c, "a.jpg", ("copy.jpg",))["layout"], "spread")
        # setting a hint on the photo removes the duplicate's, so the photo's own wins for good
        set_photo_fields(c, "a.jpg", layout="full", aliases=("copy.jpg",))
        self.assertNotIn("layout", c["photos"]["copy.jpg"])
        self.assertEqual(photo_entry(c, "a.jpg", ("copy.jpg",))["layout"], "full")
        # clearing it clears it everywhere
        c["photos"]["copy.jpg"]["layout"] = "spread"
        set_photo_fields(c, "a.jpg", layout="", aliases=("copy.jpg",))
        self.assertEqual(photo_entry(c, "a.jpg", ("copy.jpg",))["layout"], "")


# ---------------------------------------------------------------- pure planner
TRIM_W, TRIM_H, MARGIN, GUTTER = 3509, 2481, 83, 59
SPREAD_SPEC = SpreadSpec(TRIM_W * 2 - MARGIN * 2, TRIM_H - MARGIN * 2, TRIM_W - MARGIN, GUTTER)
W, H = TRIM_W - MARGIN * 2 - GUTTER, TRIM_H - MARGIN * 2
GAP = 41
MIN_AREA = W * H * 0.08


def units(ratios, solo=None, spread=None, span=None, **kw):
    return plan_photo_units(ratios, W, H, GAP, MIN_AREA, spread=spread, solo=solo, span=span, **kw)


def unit_of(units_, index):
    start = 0
    for u in units_:
        if start <= index < start + u.size:
            return u
        start += u.size
    raise AssertionError("photo not in any unit")


class PlannerSoloTests(unittest.TestCase):
    SPREAD = SPREAD_SPEC

    def random_ratios(self, rng, n):
        return [rng.choice([0.667, 0.75, 1.0, 1.333, 1.5, 1.778, 2.5, 3.0]) for _ in range(n)]

    def test_no_solo_means_the_old_plan(self):
        rng = random.Random(7)
        for _ in range(25):
            ratios = self.random_ratios(rng, rng.randint(1, 14))
            for spread in (None, self.SPREAD):
                self.assertEqual(units(ratios, spread=spread),
                                 units(ratios, solo=[False] * len(ratios), spread=spread))

    def test_solo_photo_gets_a_page_of_its_own(self):
        rng = random.Random(11)
        for _ in range(25):
            n = rng.randint(2, 14)
            ratios = self.random_ratios(rng, n)
            flagged = rng.sample(range(n), rng.randint(1, min(3, n)))
            solo = [i in flagged for i in range(n)]
            planned = units(ratios, solo=solo, spread=self.SPREAD)
            self.assertEqual(sum(u.size for u in planned), n)
            for i in flagged:
                u = unit_of(planned, i)
                self.assertEqual((u.size, u.spread), (1, False), (ratios, flagged, planned))

    def test_a_flagged_panorama_is_not_spread_across_the_fold(self):
        ratios = [2.3, 1.5, 1.5]
        auto = units(ratios, spread=self.SPREAD, start_left=True)
        self.assertEqual([(u.size, u.spread) for u in auto], [(3, True)])   # without the hint
        planned = units(ratios, solo=[True, False, False], spread=self.SPREAD, start_left=True)
        self.assertFalse(any(u.spread for u in planned))
        self.assertEqual((unit_of(planned, 0).size, unit_of(planned, 0).spread), (1, False))

    def test_everything_flagged_is_one_photo_per_page(self):
        ratios = [0.75, 1.5, 1.0, 1.5, 0.667, 1.333, 1.5]
        planned = units(ratios, solo=[True] * len(ratios), spread=self.SPREAD)
        self.assertEqual([(u.size, u.spread) for u in planned], [(1, False)] * len(ratios))

    def test_flagged_photos_do_not_make_neighbours_stricter(self):
        # an unflagged photo next to a flagged one is still planned normally (it may share a page
        # with its other neighbour), and the plan covers every photo exactly once
        ratios = [1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5]
        planned = units(ratios, solo=[False, False, False, True, False, False, False, False])
        self.assertEqual(sum(u.size for u in planned), len(ratios))
        self.assertEqual(unit_of(planned, 3).size, 1)


class PlannerSpanTests(unittest.TestCase):
    """A photo asked for a double page of its own ("spread" hint)."""
    SPREAD = SPREAD_SPEC

    def walk(self, planned, start_left):
        """Page parity after each unit; every double page must start on a left page."""
        side = 0 if start_left else 1
        for u in planned:
            if u.spread:
                self.assertEqual(side, 0, f"a double page starts on a right page: {planned}")
            side = (side + (2 if u.spread else 1)) % 2

    def test_any_shape_gets_its_double_page_alone(self):
        for ratio in (0.667, 0.75, 1.0, 1.5, 2.5):
            planned = units([1.5, ratio, 1.5, 1.5], span=[False, True, False, False],
                            spread=self.SPREAD, start_left=False)
            u = unit_of(planned, 1)
            self.assertEqual((u.size, u.spread), (1, True), (ratio, planned))

    def test_double_pages_always_start_on_a_left_page(self):
        rng = random.Random(3)
        for _ in range(60):
            n = rng.randint(1, 12)
            ratios = [rng.choice([0.667, 0.75, 1.0, 1.333, 1.5, 1.778, 2.5, 3.0]) for _ in range(n)]
            span = [rng.random() < 0.25 for _ in range(n)]
            solo = [(not s) and rng.random() < 0.2 for s in span]
            start_left = rng.random() < 0.5
            planned = units(ratios, solo=solo, span=span, spread=self.SPREAD, start_left=start_left)
            self.walk(planned, start_left)
            self.assertEqual(sum(u.size for u in planned), n)
            for i in range(n):
                u = unit_of(planned, i)
                if span[i]:
                    self.assertEqual((u.size, u.spread), (1, True))
                if solo[i]:
                    self.assertEqual((u.size, u.spread), (1, False))

    def test_a_blank_page_only_when_the_parity_needs_it(self):
        ratios = [1.5, 0.75, 1.5, 1.5, 1.5]
        span = [False, True, False, False, False]
        # the photo before it fills a left page, so the double page would start on a right page
        planned = units(ratios, span=span, spread=self.SPREAD, start_left=True)
        self.assertEqual([(u.size, u.spread, u.filler) for u in planned][:3],
                         [(1, False, False), (0, False, True), (1, True, False)])
        # one page earlier it fits: no blank page
        planned = units(ratios, span=span, spread=self.SPREAD, start_left=False)
        self.assertFalse(any(u.filler for u in planned))

    def test_reordering_swaps_photos_instead_of_adding_a_blank_page(self):
        for span, left in (([False, True, False, False, False], True),
                           ([True, False, False, False, False], False)):
            planned = units([1.5] * 5, span=span, spread=self.SPREAD, start_left=left, reorder=True)
            self.assertFalse(any(u.filler for u in planned))
            shown = [i for u in planned for i in range(u.start, u.start + u.size)]
            self.assertEqual(sorted(shown), list(range(5)))
            self.assertNotEqual(shown, list(range(5)))

    def test_reordering_stays_within_a_day_and_leaves_good_plans_alone(self):
        span = [True, False, False, False, False]
        planned = units([1.5] * 5, span=span, spread=self.SPREAD, start_left=False, reorder=True,
                        days=["a", "b", "b", "b", "b"])
        self.assertTrue(planned[0].filler)
        self.assertEqual(units([1.5] * 5, span=span, spread=self.SPREAD, start_left=True, reorder=True),
                         units([1.5] * 5, span=span, spread=self.SPREAD, start_left=True))

    def test_a_requested_double_page_does_not_use_the_panorama_budget(self):
        planned = units([0.75, 1.5, 1.5], span=[True, False, False], spread=self.SPREAD,
                        start_left=True, max_spreads=0)
        self.assertEqual((planned[0].size, planned[0].spread), (1, True))
        # nothing else is made a double page when the budget is empty
        planned = units([0.75, 2.5, 1.5, 1.5], span=[True, False, False, False],
                        spread=self.SPREAD, start_left=True, max_spreads=0)
        self.assertEqual(sum(1 for u in planned if u.spread), 1)

    def test_a_requested_double_page_may_follow_a_panorama_one(self):
        planned = units([2.5, 1.5, 0.75], span=[False, False, True], spread=self.SPREAD, start_left=True)
        self.walk(planned, True)
        self.assertTrue(unit_of(planned, 2).spread)

    def test_without_a_double_page_area_it_is_an_error(self):
        with self.assertRaises(ValueError):
            units([1.5, 1.5], span=[True, False], spread=None)

    def test_no_hint_flags_means_the_old_plan(self):
        rng = random.Random(5)
        for _ in range(20):
            n = rng.randint(1, 12)
            ratios = [rng.choice([0.75, 1.0, 1.5, 2.5, 3.0]) for _ in range(n)]
            self.assertEqual(units(ratios, spread=self.SPREAD),
                             units(ratios, span=[False] * n, solo=[False] * n, spread=self.SPREAD))


# ---------------------------------------------------------------- whole album plan
def make_day(count, ratios=None, date="2026-07-01", gps=True):
    """A day of photos. With GPS (the default) the album has its map page, which is the
    first page of the plan; without, the album starts at the first day."""
    items = []
    for i in range(count):
        ratio = (ratios or {}).get(i, 1.5)
        height = 2000
        items.append(MediaItem(path=Path(f"/photos/{date}_{i:02d}.jpg"), media_type="image",
                               dt=datetime(2026, 7, 1, 8, i), dt_is_fallback=False,
                               lat=50.85 if gps else None, lon=4.35 if gps else None,
                               width=round(height * ratio), height=height, rel=f"{date}_{i:02d}.jpg"))
    return DayGroup(date_key=date, date_obj=datetime.strptime(date, "%Y-%m-%d"), items=items)


class AlbumPlanTests(unittest.TestCase):
    profile = SimpleNamespace(min_pages=2, page_increment=2, max_pages=None)
    geometry = _page_geometry((3508, 2480), 300, 0, 120)   # A4 landscape at 300 dpi
    style = STYLES["classic"]

    def plan(self, day, content, hints=None, spreads="some"):
        favourites = {it.rel: it for it in day.items}
        return _plan_album(self.geometry, self.profile, [day], favourites, content, self.style,
                           "classic", spreads, hints)

    def story_content(self):
        return {"days": {"2026-07-01": {"title": "Day one", "description": "Some words about the day. " * 8}}}

    def signature(self, pages):
        return [(p.kind, [(it.rel, box) for it, _c, box in (p.photos or (p.story.photos if p.story else []))])
                for p in pages]

    def solo_pages(self, pages):
        return {p.photos[0][0].rel for p in pages if p.kind == "photos" and len(p.photos) == 1}

    def test_the_trip_map_page_is_only_made_when_there_is_gps_data(self):
        with_gps, without = make_day(4), make_day(4, gps=False)
        self.assertEqual(self.plan(with_gps, {})[0].kind, "title")
        pages = self.plan(without, {})
        self.assertNotIn("title", [page.kind for page in pages])
        self.assertEqual(pages[0].kind, "photos")          # the first day starts the album

    def test_a_day_with_text_but_no_gps_data_starts_the_album_without_a_map_page(self):
        pages = self.plan(make_day(3, gps=False), self.story_content())
        self.assertEqual(pages[0].kind, "story")
        self.assertEqual([page.kind for page in pages].count("title"), 0)

    def test_photos_without_a_usable_time_do_not_count_as_gps_data(self):
        day = make_day(1)
        # a single located photo is still a point on the map
        self.assertEqual(self.plan(day, {})[0].kind, "title")
        day.items[0].lat = day.items[0].lon = None
        self.assertNotEqual(self.plan(day, {})[0].kind, "title")

    def test_hints_none_and_empty_give_the_same_plan(self):
        day = make_day(12, {4: 3.0})
        base = self.signature(self.plan(day, {}))
        self.assertEqual(base, self.signature(self.plan(day, {}, hints={})))

    def test_full_page_hints_are_honoured_without_a_story_page(self):
        day = make_day(12)
        flagged = {day.items[0].rel, day.items[5].rel, day.items[11].rel}
        pages = self.plan(day, {}, hints={rel: "full" for rel in flagged})
        self.assertTrue(flagged <= self.solo_pages(pages))
        placed = [it.rel for p in pages if p.kind == "photos" for it, _c, _b in p.photos]
        self.assertEqual(sorted(placed), sorted(it.rel for it in day.items))   # every photo exactly once

    def test_story_page_does_not_swallow_a_flagged_photo(self):
        day = make_day(10)
        first = day.items[0].rel
        pages = self.plan(day, self.story_content(), hints={first: "full"})
        story = next(p for p in pages if p.kind == "story")
        self.assertEqual(story.story.photos, [])                  # flagged first photo: text-only story page
        self.assertIn(first, self.solo_pages(pages))
        # a photo that comes later in the day than the flagged one never sits on the story page either
        later = day.items[4].rel
        pages = self.plan(day, self.story_content(), hints={later: "full"})
        story = next(p for p in pages if p.kind == "story")
        self.assertNotIn(later, [it.rel for it, _c, _b in story.story.photos])
        self.assertIn(later, self.solo_pages(pages))
        shown = [it.rel for p in pages for it, _c, _b in
                 (p.photos if p.kind == "photos" else p.story.photos if p.kind == "story" else [])]
        self.assertEqual(sorted(shown), sorted(it.rel for it in day.items))

    def test_a_flagged_panorama_is_not_made_a_double_page(self):
        day = make_day(6, {0: 2.5})          # page 2 is a left page: the panorama may take a double page
        auto = self.plan(day, {}, spreads="many")
        self.assertTrue(any(p.kind == "spread" for p in auto))
        pages = self.plan(day, {}, hints={day.items[0].rel: "full"}, spreads="many")
        self.assertFalse(any(p.kind == "spread" for p in pages))
        self.assertIn(day.items[0].rel, self.solo_pages(pages))

    # ---- spread hints
    def spread_pages(self, pages):
        return [p for p in pages if p.kind == "spread" and p.half == 0]

    def test_a_spread_hint_gives_that_photo_a_double_page(self):
        day = make_day(9)
        rel = day.items[4].rel
        pages = self.plan(day, {}, hints={rel: "spread"}, spreads="some")
        doubles = self.spread_pages(pages)
        self.assertEqual([[it.rel for it, _c, _b in p.spread.photos] for p in doubles], [[rel]])
        self.assertTrue(_spreads_aligned(pages))
        (_item, _caption, box), = doubles[0].spread.photos
        self.assertLess(box[0], self.geometry.spread_fold_x)       # it crosses the fold
        self.assertGreater(box[2], self.geometry.spread_fold_x)

    def test_a_portrait_photo_may_be_spread_too(self):
        day = make_day(6)
        day.items[2] = MediaItem(**{**day.items[2].__dict__, "width": 1500, "height": 2000})
        rel = day.items[2].rel
        pages = self.plan(day, {}, hints={rel: "spread"})
        self.assertEqual([[it.rel for it, _c, _b in p.spread.photos] for p in self.spread_pages(pages)], [[rel]])
        self.assertTrue(_spreads_aligned(pages))

    def test_a_spread_hint_works_when_panoramas_never_get_double_pages(self):
        day = make_day(8, {5: 2.6})
        rel = day.items[2].rel
        pages = self.plan(day, {}, hints={rel: "spread"}, spreads="off")
        self.assertEqual([[it.rel for it, _c, _b in p.spread.photos] for p in self.spread_pages(pages)], [[rel]])

    def test_a_requested_double_page_leaves_the_panorama_budget_alone(self):
        day = make_day(10, {0: 2.5})
        auto = self.spread_pages(self.plan(day, {}, spreads="few"))
        self.assertEqual(len(auto), 1)
        both = self.spread_pages(self.plan(day, {}, hints={day.items[6].rel: "spread"}, spreads="few"))
        self.assertEqual(len(both), 2)             # the panorama's one, and the requested one
        alone = [[it.rel for it, _c, _b in p.spread.photos] for p in both if len(p.spread.photos) == 1]
        self.assertEqual(alone, [[day.items[6].rel]])

    def test_no_double_page_ever_starts_on_a_right_page(self):
        rng = random.Random(21)
        for _ in range(12):
            day = make_day(rng.randint(3, 14), {i: rng.choice([0.75, 1.0, 1.5, 2.6]) for i in range(14)})
            hints = {it.rel: rng.choice(["full", "spread"]) for it in day.items if rng.random() < 0.3}
            story = self.story_content() if rng.random() < 0.5 else {}
            pages = self.plan(day, story, hints=hints, spreads=rng.choice(["off", "some", "many"]))
            self.assertTrue(_spreads_aligned(pages), [p.kind for p in pages])
            shown = [it.rel for p in pages for it, _c, _b in
                     (p.photos if p.kind == "photos" else p.spread.photos if p.kind == "spread" and p.half == 0
                      else p.story.photos if p.kind == "story" else [])]
            self.assertEqual(sorted(shown), sorted(it.rel for it in day.items))
            for rel, layout in hints.items():
                if layout == "spread":
                    self.assertIn(rel, [it.rel for p in self.spread_pages(pages) for it, _c, _b in p.spread.photos])

    def test_a_blank_lined_page_goes_before_a_double_page_after_a_story_page(self):
        day = make_day(6)
        rel = day.items[0].rel
        pages = self.plan(day, self.story_content(), hints={rel: "spread"}, spreads="off")
        kinds = [p.kind for p in pages]
        self.assertEqual(kinds[:3], ["title", "story", "lined"])      # story is page 2, so page 3 is blank
        self.assertTrue(pages[2].filler)
        self.assertEqual(kinds[3], "spread")                          # page 4 is a left page
        self.assertTrue(_spreads_aligned(pages))

    def test_the_story_page_does_not_take_a_photo_that_wants_a_double_page(self):
        day = make_day(8)
        rel = day.items[1].rel
        pages = self.plan(day, self.story_content(), hints={rel: "spread"})
        story = next(p for p in pages if p.kind == "story")
        self.assertNotIn(rel, [it.rel for it, _c, _b in story.story.photos])

    def test_the_report_says_what_became_of_the_hints(self):
        day = make_day(7)
        day.items[3] = MediaItem(**{**day.items[3].__dict__, "width": 1000, "height": 2000})   # a tall one
        hints = {day.items[3].rel: "spread", day.items[5].rel: "full"}
        pages = self.plan(day, {}, hints=hints)
        notes = _hint_notes(hints, pages, self.geometry)
        text = "\n".join(notes)
        self.assertIn("Full-page hints: 1 of 1", text)
        self.assertIn("Two-page-spread hints: 1 of 1", text)
        self.assertIn("fill under 50%", text)                   # a tall photo across two wide pages
        self.assertIn(day.items[3].rel, text)

    def test_all_favourites_flagged(self):
        day = make_day(6)
        pages = self.plan(day, {}, hints={it.rel: "full" for it in day.items})
        self.assertEqual(self.solo_pages(pages), {it.rel for it in day.items})


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- a real export
class ExportHintsTests(unittest.TestCase):
    """Real photo files through export_album: the pages are drawn the way the plan says."""

    def test_spread_and_full_page_hints_in_a_real_export(self):
        import tempfile
        from unittest.mock import patch
        from PIL import Image
        from albummaker.print_album import build_parser, export_album
        from tests.helpers import make_jpeg, write_json

        RED, GREEN = (210, 30, 30), (30, 190, 60)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "trip"
            content_photos = {}
            for i in range(9):
                spread, full = i == 3, i == 6
                size = (240, 320) if (spread or full) else (320, 240)
                color = RED if spread else GREEN if full else (90, 120, 200)
                make_jpeg(photos / f"p{i}.jpg", f"2024:05:01 09:{i:02d}:00", size=size, color=color)
                content_photos[f"p{i}.jpg"] = {"favorite": True}
            content_photos["p3.jpg"]["layout"] = "spread"
            content_photos["p6.jpg"]["layout"] = "full"
            write_json(photos / "trip_content.json", {"photos": content_photos})
            output = root / "print"
            args = build_parser().parse_args([
                "-i", str(photos), "-o", str(output), "--no-date-check", "--no-gpx", "--no-places",
                "--dpi", "100", "--spreads", "off"])      # "off": only the hint makes a double page
            with patch("albummaker.print_album.VersaTilesRenderer"):
                favourites, page_count = export_album(args)
            self.assertEqual(favourites, 9)
            self.assertEqual(page_count % 2, 0)

            info = (output / "EXPORT-INFO.html").read_text(encoding="utf-8")
            self.assertIn("Full-page hints: 1 of 1", info)
            self.assertIn("Two-page-spread hints: 1 of 1", info)

            def coverage(path, color, x_from, x_to):
                with Image.open(path) as page:
                    page = page.convert("RGB")
                    hits = 0
                    for x in range(x_from, x_to, 4):
                        for y in range(0, page.height, 4):
                            if all(abs(a - b) < 40 for a, b in zip(page.getpixel((x, y)), color)):
                                hits += 1
                    return hits

            files = sorted((output / "pages").glob("page-*.jpg"))
            self.assertEqual(len(files), page_count)
            with Image.open(files[0]) as first:
                width = first.width
            near = width // 4
            # the red photo is drawn on two facing pages (an even page and the one after it),
            # and reaches both sides of the fold
            crossing = [n for n in range(1, len(files) - 1, 2)            # files[n] is an even-numbered page
                        if coverage(files[n], RED, width - near, width) > 20
                        and coverage(files[n + 1], RED, 0, near) > 20]
            self.assertEqual(len(crossing), 1, "the red photo should cross exactly one fold")
            # the green photo is alone on one page, and on no other
            green_pages = [n for n, f in enumerate(files) if coverage(f, GREEN, 0, width) > 20]
            self.assertEqual(len(green_pages), 1)
