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
from albummaker.print_album import STYLES, _page_geometry, _plan_album
from albummaker.print_layout import SpreadSpec, plan_photo_units


# ---------------------------------------------------------------- content layer
class ContentLayoutTests(unittest.TestCase):
    def favorite(self, content, rel="a.jpg", **kw):
        return set_photo_fields(content, rel, favorite=True, **kw)

    def test_layout_values(self):
        self.assertEqual(LAYOUTS, ("full", "spread"))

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


def units(ratios, solo=None, spread=None, **kw):
    return plan_photo_units(ratios, W, H, GAP, MIN_AREA, spread=spread, solo=solo, **kw)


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


# ---------------------------------------------------------------- whole album plan
def make_day(count, ratios=None, date="2026-07-01"):
    items = []
    for i in range(count):
        ratio = (ratios or {}).get(i, 1.5)
        height = 2000
        items.append(MediaItem(path=Path(f"/photos/{date}_{i:02d}.jpg"), media_type="image",
                               dt=datetime(2026, 7, 1, 8, i), dt_is_fallback=False, lat=None, lon=None,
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

    def test_hints_none_empty_and_spread_only_give_the_same_plan(self):
        day = make_day(12, {4: 3.0})
        base = self.signature(self.plan(day, {}))
        self.assertEqual(base, self.signature(self.plan(day, {}, hints={})))
        # spread hints are not applied yet: the plan is unchanged
        self.assertEqual(base, self.signature(self.plan(day, {}, hints={day.items[2].rel: "spread"})))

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

    def test_all_favourites_flagged(self):
        day = make_day(6)
        pages = self.plan(day, {}, hints={it.rel: "full" for it in day.items})
        self.assertEqual(self.solo_pages(pages), {it.rel for it in day.items})


if __name__ == "__main__":
    unittest.main()
