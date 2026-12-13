"""Shared highlights and "keep ordinary" photos in the print album planner.

A photo flagged Full page or Spread may share its page with a few smaller photos when there
is room (and the option is on); it stays the highlight. A photo flagged "plain" (keep
ordinary) never gets a double page, and only a page of its own when nothing else fits.

Run from the project folder:   python -m unittest discover -s tests -t .
"""
import unittest
from types import SimpleNamespace

from albummaker.print_album import (
    STYLES, _hint_notes, _page_geometry, _plan_album, _spreads_aligned, _use_saved_print_choices,
    build_parser,
)
from albummaker.print_layout import (
    HERO_DOMINANCE, HERO_KEEP_PAGE, MAX_SHARED_PHOTOS, SpreadSpec, crossable_flags,
    layout_with_highlight, plan_photo_units,
)
from tests.test_layout_hints import make_day

W, H, GAP = 1800, 2400, 30
MIN_AREA = W * H * 0.08
SPREAD = SpreadSpec(2 * W, H, W, 40)


def units(ratios, **kw):
    return plan_photo_units(ratios, W, H, GAP, MIN_AREA, 6, kw.pop("spread", SPREAD),
                            max_spreads=kw.pop("max_spreads", 2), **kw)


def area(box, strip=0):
    return (box[2] - box[0]) * (box[3] - box[1] - strip)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class HighlightLayoutTests(unittest.TestCase):
    def check_clean(self, layout, ratios, width, height, strips=None):
        boxes = layout.boxes
        for index, box in enumerate(boxes):
            self.assertGreaterEqual(box[0], 0)
            self.assertGreaterEqual(box[1], 0)
            self.assertLessEqual(box[2], width)
            self.assertLessEqual(box[3], height)
            strip = strips[index] if strips else 0
            shape = (box[2] - box[0]) / (box[3] - box[1] - strip)
            self.assertAlmostEqual(shape, ratios[index], delta=0.03 * ratios[index])   # never distorted
            for other in boxes[index + 1:]:
                self.assertFalse(overlap(box, other))

    def test_a_landscape_highlight_on_a_portrait_page_leaves_room_for_two_more(self):
        ratios = [1.5, 1.5, 1.5]
        layout = layout_with_highlight(ratios, 0, W, H, GAP, MIN_AREA)
        self.assertIsNotNone(layout)
        self.check_clean(layout, ratios, W, H)
        hero = area(layout.boxes[0])
        self.assertGreaterEqual(hero, HERO_KEEP_PAGE * (W * (W / 1.5)))   # most of what it has alone
        for box in layout.boxes[1:]:
            self.assertGreaterEqual(hero, HERO_DOMINANCE * area(box))   # still the highlight
            self.assertGreaterEqual(area(box), MIN_AREA)                # and the others not tiny
        self.assertEqual(layout.crossing, ())

    def test_a_highlight_that_fills_its_page_has_no_room_to_share(self):
        self.assertIsNone(layout_with_highlight([0.75, 1.5], 0, W, H, GAP, MIN_AREA))

    def test_the_others_must_stay_clearly_smaller(self):
        loose = layout_with_highlight([1.5, 1.5], 0, W, H, GAP, MIN_AREA, dominance=2.0)
        self.assertIsNotNone(loose)
        self.assertIsNone(layout_with_highlight([1.5, 1.5], 0, W, H, GAP, MIN_AREA, dominance=50))

    def test_captions_keep_their_strip_under_every_photo(self):
        ratios, strips = [1.5, 1.5, 1.5], [80, 60, 60]
        layout = layout_with_highlight(ratios, 0, W, H, GAP, MIN_AREA, strips)
        self.assertIsNotNone(layout)
        self.check_clean(layout, ratios, W, H, strips)

    def test_the_group_is_not_stretched_to_fill_the_page(self):
        layout = layout_with_highlight([1.5, 1.5, 1.5], 0, W, H, GAP, MIN_AREA)
        self.assertLess(layout.coverage, 1.0)
        # the highlight keeps its own shape and is not pulled to the others' width or height
        self.assertAlmostEqual((layout.boxes[0][2] - layout.boxes[0][0]) / (layout.boxes[0][3] - layout.boxes[0][1]), 1.5, delta=0.02)

    def test_a_panorama_highlight_straddles_the_fold_and_the_others_keep_clear_of_it(self):
        ratios = [1.5, 3.0, 1.5]
        layout = layout_with_highlight(ratios, 1, 2 * W, H, GAP, MIN_AREA, None, (W, 40))
        self.assertIsNotNone(layout)
        self.check_clean(layout, ratios, 2 * W, H)
        self.assertEqual(layout.crossing, (1,))
        hero = layout.boxes[1]
        span = hero[2] - hero[0]
        self.assertGreaterEqual(W - hero[0], span * 0.25)
        self.assertGreaterEqual(hero[2] - W, span * 0.25)
        for index in (0, 2):
            box = layout.boxes[index]
            self.assertTrue(box[2] <= W - 40 + 1 or box[0] >= W + 40 - 1, "a photo touches the fold")

    def test_a_highlight_beside_the_fold_need_not_be_centred(self):
        # a tall highlight on a double page: it crosses the fold off-centre and the others sit beside it
        ratios = [0.7, 1.5, 1.5]
        layout = layout_with_highlight(ratios, 0, 2 * W, H, GAP, MIN_AREA, None, (W, 40),
                                       hero_keep=0.2)
        self.assertIsNotNone(layout)
        hero = layout.boxes[0]
        self.assertGreaterEqual(W - hero[0], (hero[2] - hero[0]) * 0.25)
        self.assertGreaterEqual(hero[2] - W, (hero[2] - hero[0]) * 0.25)

    def test_one_photo_is_not_a_group(self):
        self.assertIsNone(layout_with_highlight([1.5], 0, W, H, GAP, MIN_AREA))


class PlannerTests(unittest.TestCase):
    def flags(self, count, *positions):
        return [i in positions for i in range(count)]

    def test_without_share_a_flagged_photo_is_alone_as_before(self):
        ratios = [1.5] * 7
        alone = units(ratios, solo=self.flags(7, 3), share=False)
        self.assertTrue(any(u.size == 1 and not u.spread for u in alone))
        self.assertTrue(all(u.hero == -1 for u in alone))

    def test_a_flagged_landscape_photo_shares_a_portrait_page_when_that_saves_pages(self):
        ratios = [1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5]
        shared = units(ratios, solo=self.flags(7, 0), share=True)
        first = shared[0]
        self.assertGreaterEqual(first.hero, 0)
        self.assertGreater(first.size, 1)
        self.assertLessEqual(first.size, MAX_SHARED_PHOTOS)
        alone = units(ratios, solo=self.flags(7, 0), share=False)
        self.assertLessEqual(len(shared), len(alone))

    def test_a_flagged_photo_that_fills_the_page_stays_alone(self):
        ratios = [0.75, 1.5, 1.5, 1.5]
        first = units(ratios, solo=self.flags(4, 0), share=True)[0]
        self.assertEqual((first.size, first.hero), (1, -1))

    def test_the_highlight_shares_with_photos_before_it_too(self):
        ratios = [1.5, 1.5, 1.5, 1.5]
        found = units(ratios, solo=self.flags(4, 2), share=True)
        pos = 0
        for unit in found:
            if unit.hero >= 0:
                self.assertTrue(pos <= 2 < pos + unit.size)
                self.assertEqual(pos + unit.hero, 2)
            pos += unit.size
        self.assertEqual(pos, 4)

    def test_two_flagged_photos_never_share_a_page(self):
        ratios = [1.5] * 6
        for unit in units(ratios, solo=self.flags(6, 1, 2), share=True):
            self.assertLessEqual(unit.size if unit.hero >= 0 else 1, MAX_SHARED_PHOTOS)
        pos = 0
        for unit in units(ratios, solo=self.flags(6, 1, 2), share=True):
            self.assertFalse(pos <= 1 < pos + unit.size and pos <= 2 < pos + unit.size and unit.size > 1)
            pos += unit.size

    def test_a_spread_highlight_can_share_its_double_page_without_the_panorama_budget(self):
        ratios = [1.5, 1.5, 3.0, 1.5, 1.5, 1.5]
        found = units(ratios, span=self.flags(6, 2), share=True, max_spreads=0)
        doubles = [u for u in found if u.spread]
        self.assertEqual(len(doubles), 1)
        self.assertTrue(doubles[0].requested)
        self.assertGreater(doubles[0].size, 1)
        self.assertEqual(sum(u.size for u in found), 6)

    def test_a_spread_highlight_stays_alone_without_share(self):
        found = units([1.5, 1.5, 3.0, 1.5, 1.5, 1.5], span=self.flags(6, 2), share=False)
        doubles = [u for u in found if u.spread]
        self.assertEqual([(u.size, u.requested) for u in doubles], [(1, True)])

    def test_double_pages_still_start_on_a_left_page(self):
        ratios = [1.5, 1.5, 1.5, 3.0, 1.5, 1.5, 1.5, 1.5]
        for start_left in (True, False):
            found = units(ratios, span=self.flags(8, 3), share=True, start_left=start_left)
            page = 2 if start_left else 1        # the number of the first page
            for unit in found:
                if unit.spread:
                    self.assertEqual(page % 2, 0, "a double page starts on a right page")
                page += 2 if unit.spread else 1
            self.assertEqual(sum(u.size for u in found), 8)

    # ---- keep ordinary
    def test_a_plain_panorama_never_crosses_the_fold(self):
        ratios = [1.5, 2.8, 1.5, 1.5]
        self.assertEqual(crossable_flags(ratios, [False, True, False, False]), (False,) * 4)
        self.assertEqual(crossable_flags(ratios), (False, True, False, False))
        found = units([1.5, 2.8, 1.5, 1.5, 1.5, 2.8, 1.5], plain=self.flags(7, 1, 5),
                      max_spreads=3)
        self.assertFalse(any(u.spread for u in found))

    def test_a_plain_photo_is_kept_off_a_page_of_its_own(self):
        ratios = [1.0, 1.0, 1.0, 1.5, 1.5, 0.67, 0.67]
        base = units(ratios)
        pos, alone = 0, set()
        for unit in base:
            if unit.size == 1 and not unit.spread:
                alone.add(pos)
            pos += unit.size
        self.assertIn(5, alone)
        pos, alone = 0, set()
        for unit in units(ratios, plain=self.flags(7, 5)):
            if unit.size == 1 and not unit.spread:
                alone.add(pos)
            pos += unit.size
        self.assertNotIn(5, alone)

    def test_a_plain_photo_that_cannot_go_with_others_is_still_printed(self):
        found = units([1.5], plain=[True])
        self.assertEqual([(u.size, u.spread) for u in found], [(1, False)])

    def test_no_flags_is_the_old_plan(self):
        ratios = [1.5, 0.67, 3.0, 1.0, 1.5, 1.5, 0.75]
        self.assertEqual(units(ratios), units(ratios, plain=[False] * 7, share=True))


class AlbumPlanTests(unittest.TestCase):
    profile = SimpleNamespace(min_pages=2, page_increment=2, max_pages=None)
    geometry = _page_geometry((3508, 2480), 300, 0, 120)   # A4 landscape at 300 dpi
    style = STYLES["classic"]

    def plan(self, day, hints=None, shared=False, spreads="off"):
        favourites = {it.rel: it for it in day.items}
        return _plan_album(self.geometry, self.profile, [day], favourites, {}, self.style,
                           "classic", spreads, hints, shared)

    def shown(self, pages):
        return sorted(it.rel for p in pages for it, _c, _b in
                      (p.photos if p.kind == "photos" else p.spread.photos if p.kind == "spread" and p.half == 0 else []))

    def test_a_tall_highlight_on_a_landscape_page_shares_it(self):
        day = make_day(9, {0: 0.67})
        hero = day.items[0].rel
        alone = self.plan(day, {hero: "full"}, shared=False)
        together = self.plan(day, {hero: "full"}, shared=True)
        page = next(p for p in together if p.kind == "photos" and any(it.rel == hero for it, _c, _b in p.photos))
        self.assertGreater(len(page.photos), 1)
        boxes = {it.rel: box for it, _c, box in page.photos}
        hero_box = boxes[hero]
        for rel, box in boxes.items():
            if rel != hero:
                self.assertGreater(area(hero_box), area(box))
        alone_page = next(p for p in alone if p.kind == "photos" and any(it.rel == hero for it, _c, _b in p.photos))
        self.assertEqual(len(alone_page.photos), 1)
        self.assertEqual(self.shown(together), sorted(it.rel for it in day.items))   # every photo once

    def test_a_spread_highlight_shares_its_double_page(self):
        day = make_day(9, {4: 3.2})
        hero = day.items[4].rel
        pages = self.plan(day, {hero: "spread"}, shared=True)
        self.assertTrue(_spreads_aligned(pages))
        doubles = [p for p in pages if p.kind == "spread" and p.half == 0]
        self.assertEqual(len(doubles), 1)
        fold = self.geometry.spread_fold_x
        boxes = {it.rel: box for it, _c, box in doubles[0].spread.photos}
        self.assertLess(boxes[hero][0], fold)
        self.assertGreater(boxes[hero][2], fold)
        for rel, box in boxes.items():
            if rel != hero:
                self.assertTrue(box[2] <= fold or box[0] >= fold, "a photo of the double page touches the fold")
        self.assertEqual(self.shown(pages), sorted(it.rel for it in day.items))

    def test_the_report_says_which_highlights_share(self):
        day = make_day(9, {0: 0.67, 5: 3.2})
        hints = {day.items[0].rel: "full", day.items[5].rel: "spread"}
        pages = self.plan(day, hints, shared=True)
        text = "\n".join(_hint_notes(hints, pages, self.geometry))
        self.assertIn("Full-page hints: ", text)
        self.assertIn("Two-page-spread hints: 1 of 1", text)

    def test_the_report_lists_plain_photos_that_still_had_to_be_alone(self):
        day = make_day(1)
        hints = {day.items[0].rel: "plain"}
        pages = self.plan(day, hints, shared=True)
        text = "\n".join(_hint_notes(hints, pages, self.geometry))
        self.assertIn("keep ordinary had to print alone", text)
        self.assertIn(day.items[0].rel, text)
        day = make_day(6)
        hints = {day.items[0].rel: "plain"}
        self.assertEqual(_hint_notes(hints, self.plan(day, hints, shared=True), self.geometry), [])

    def test_plain_photos_ask_nothing_of_the_story_page(self):
        day = make_day(6)
        content = {"days": {"2026-07-01": {"title": "Day", "description": "Words. " * 8}}}
        favourites = {it.rel: it for it in day.items}
        base = _plan_album(self.geometry, self.profile, [day], favourites, content, self.style,
                           "classic", "off", {}, True)
        with_plain = _plan_album(self.geometry, self.profile, [day], favourites, content, self.style,
                                 "classic", "off", {day.items[0].rel: "plain"}, True)
        story = next(p for p in with_plain if p.kind == "story")
        self.assertEqual([it.rel for it, _c, _b in story.story.photos],
                         [it.rel for it, _c, _b in next(p for p in base if p.kind == "story").story.photos])


class SavedChoiceTests(unittest.TestCase):
    def parse(self, *argv):
        return build_parser().parse_args(["-i", "in", "-o", "out", *argv])

    def test_the_option_defaults_to_the_saved_choice_then_to_on(self):
        args = self.parse()
        self.assertIsNone(args.shared_highlights)
        _use_saved_print_choices(args, {})
        self.assertTrue(args.shared_highlights)
        args = self.parse()
        _use_saved_print_choices(args, {"print": {"shared": False}})
        self.assertFalse(args.shared_highlights)

    def test_what_is_typed_wins(self):
        args = self.parse("--shared-highlights")
        _use_saved_print_choices(args, {"print": {"shared": False}})
        self.assertTrue(args.shared_highlights)
        args = self.parse("--no-shared-highlights")
        _use_saved_print_choices(args, {"print": {"shared": True}})
        self.assertFalse(args.shared_highlights)


if __name__ == "__main__":
    unittest.main()
