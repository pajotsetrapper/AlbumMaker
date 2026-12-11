from __future__ import annotations

import random
import unittest

from albummaker.print_layout import (
    Fold,
    Layout,
    SpreadSpec,
    layout_photos,
    spread_budget,
    plan_photo_pages,
    plan_photo_units,
)

W, H, GAP = 3340, 2315, 41
AREA = W * H
MIN_AREA = AREA * 0.08


def sizes(layout: Layout):
    return [(x2 - x1, y2 - y1) for x1, y1, x2, y2 in layout.boxes]


class LayoutEngineTests(unittest.TestCase):
    def test_photos_are_never_cropped_or_stretched(self):
        rng = random.Random(7)
        for _ in range(60):
            ratios = [rng.choice([0.67, 0.75, 1.0, 1.33, 1.5, 1.78, 2.2])
                      for _ in range(rng.randint(1, 5))]
            layout = layout_photos(ratios, W, H, GAP)
            self.assertIsNotNone(layout)
            for ratio, (width, height) in zip(ratios, sizes(layout)):
                self.assertAlmostEqual(width / height, ratio, delta=ratio * 0.01)
            for x1, y1, x2, y2 in layout.boxes:
                self.assertGreaterEqual(x1, 0)
                self.assertGreaterEqual(y1, 0)
                self.assertLessEqual(x2, W)
                self.assertLessEqual(y2, H)

    def test_photos_never_overlap(self):
        rng = random.Random(11)
        for _ in range(40):
            ratios = [rng.choice([0.67, 1.0, 1.5, 2.2]) for _ in range(rng.randint(2, 5))]
            boxes = layout_photos(ratios, W, H, GAP).boxes
            for index, a in enumerate(boxes):
                for b in boxes[index + 1:]:
                    separate = (a[2] <= b[0] or b[2] <= a[0]
                                or a[3] <= b[1] or b[3] <= a[1])
                    self.assertTrue(separate, (a, b))

    def test_two_panoramas_stack_with_shared_edges(self):
        layout = layout_photos([2.3, 2.2], W, H, GAP, MIN_AREA)
        first, second = layout.boxes
        # No ragged side and no blank corner: equal widths, same left edge.
        self.assertEqual((first[0], first[2]), (second[0], second[2]))
        self.assertGreater(layout.coverage, 0.72)

    def test_wide_photo_over_two_landscapes_aligns_the_bottom_row_to_it(self):
        layout = layout_photos([2.4, 1.5, 1.5], W, H, GAP, MIN_AREA)
        hero, left, right = layout.boxes
        self.assertEqual(left[0], hero[0])
        self.assertAlmostEqual(right[2], hero[2], delta=2)
        self.assertGreater(layout.coverage, 0.85)

    def test_portrait_beside_two_stacked_photos_fills_the_page(self):
        layout = layout_photos([0.67, 1.78, 1.33], W, H, GAP, MIN_AREA)
        self.assertGreater(layout.coverage, 0.93)

    def test_minimum_area_rejects_layouts_with_a_tiny_photo(self):
        self.assertIsNone(layout_photos([1.5, 0.1], W, H, GAP, MIN_AREA))

    def test_result_follows_the_input_order_of_the_photos(self):
        layout = layout_photos([0.67, 2.2, 1.33], W, H, GAP, MIN_AREA)
        for ratio, (width, height) in zip([0.67, 2.2, 1.33], sizes(layout)):
            self.assertAlmostEqual(width / height, ratio, delta=ratio * 0.01)


class PagePlannerTests(unittest.TestCase):
    def plan(self, ratios):
        return plan_photo_pages(ratios, W, H, GAP, MIN_AREA)

    def test_every_photo_is_placed_exactly_once_in_order(self):
        rng = random.Random(3)
        for count in (1, 2, 7, 19, 40):
            ratios = [rng.choice([0.75, 1.33, 1.5, 1.78, 2.2]) for _ in range(count)]
            pages = self.plan(ratios)
            self.assertEqual(sum(pages), count)
            self.assertTrue(all(1 <= size <= 6 for size in pages))

    def test_a_run_of_similar_landscapes_is_not_one_photo_per_page(self):
        pages = self.plan([1.33] * 8)
        self.assertLess(len(pages), 8)
        self.assertLessEqual(pages.count(1), 2)

    def test_single_photo_pages_stay_an_accent(self):
        rng = random.Random(5)
        ratios = [rng.choice([0.75, 1.33, 1.5, 1.5, 1.78]) for _ in range(60)]
        pages = self.plan(ratios)
        self.assertLessEqual(pages.count(1), len(pages) * 0.4)
        longest = run = 0
        for size in pages:
            run = run + 1 if size == 1 else 0
            longest = max(longest, run)
        self.assertLessEqual(longest, 2)

    def test_planning_is_deterministic(self):
        ratios = [1.5, 0.75, 1.33, 2.2, 1.0, 1.78, 1.33] * 3
        self.assertEqual(self.plan(ratios), self.plan(ratios))


TRIM_W, TRIM_H, MARGIN, GUTTER = 3509, 2481, 83, 59
SPREAD = SpreadSpec(TRIM_W * 2 - MARGIN * 2, TRIM_H - MARGIN * 2, TRIM_W - MARGIN, GUTTER)
PAGE_W, PAGE_H = TRIM_W - MARGIN * 2 - GUTTER, TRIM_H - MARGIN * 2
PAGE_MIN = PAGE_W * PAGE_H * 0.08


def fold_for(ratios):
    return Fold(SPREAD.fold_x, SPREAD.clear, tuple(r >= 2.0 for r in ratios))


class FoldTests(unittest.TestCase):
    def test_only_a_panorama_may_cross_the_fold(self):
        layout = layout_photos([2.3, 1.5, 1.5], SPREAD.width, SPREAD.height, 41,
                               PAGE_MIN, fold=fold_for([2.3, 1.5, 1.5]))
        self.assertEqual(layout.crossing, (0,))
        for index, (x1, _y1, x2, _y2) in enumerate(layout.boxes):
            if index != 0:
                self.assertTrue(x2 <= SPREAD.fold_x - GUTTER or x1 >= SPREAD.fold_x + GUTTER)

    def test_a_crossing_panorama_is_never_clipped_at_an_edge_of_the_fold(self):
        layout = layout_photos([2.3, 0.75], SPREAD.width, SPREAD.height, 41, PAGE_MIN,
                               fold=fold_for([2.3, 0.75]))
        x1, _y1, x2, _y2 = layout.boxes[0]
        self.assertGreaterEqual(SPREAD.fold_x - x1, (x2 - x1) * 0.25)
        self.assertGreaterEqual(x2 - SPREAD.fold_x, (x2 - x1) * 0.25)

    def test_ordinary_photos_cannot_be_laid_out_across_a_fold(self):
        self.assertIsNone(layout_photos([1.5, 1.5], SPREAD.width, SPREAD.height, 41,
                                        PAGE_MIN, fold=fold_for([1.5, 1.5])))


class SpreadPlannerTests(unittest.TestCase):
    def units(self, ratios, **kwargs):
        return plan_photo_units(ratios, PAGE_W, PAGE_H, 41, PAGE_MIN, spread=SPREAD, **kwargs)

    def pages_used(self, units):
        return sum(2 if unit.spread else 1 for unit in units)

    def test_no_double_pages_without_a_panorama(self):
        units = self.units([1.5, 1.33, 0.75, 1.5, 1.33, 1.78] * 3)
        self.assertFalse(any(unit.spread for unit in units))

    def test_a_panorama_gets_a_double_page_when_it_starts_on_a_left_page(self):
        units = self.units([2.3, 1.5, 1.5], start_left=True)
        self.assertEqual([(u.size, u.spread) for u in units], [(3, True)])

    def test_double_pages_always_start_on_a_left_page(self):
        import random
        rng = random.Random(9)
        for _ in range(25):
            ratios = [rng.choice([1.33, 1.5, 0.75, 1.78, 2.3, 2.6]) for _ in range(14)]
            for start_left in (True, False):
                page = 2 if start_left else 3
                for unit in self.units(ratios, start_left=start_left):
                    if unit.spread:
                        self.assertEqual(page % 2, 0)
                    page += 2 if unit.spread else 1

    def test_a_run_ends_so_the_next_story_page_is_a_left_page(self):
        ratios = [1.33] * 5
        for start_left in (True, False):
            units = self.units(ratios, start_left=start_left, end_left_bonus=1.0)
            first = 2 if start_left else 3
            self.assertEqual((first + self.pages_used(units)) % 2, 0)

    def test_the_budget_caps_how_many_double_pages_a_run_gets(self):
        ratios = [2.3, 1.5, 1.5] * 6
        counts = {}
        for cap in (0, 1, 2, None):
            units = self.units(ratios, max_spreads=cap)
            counts[cap] = sum(1 for unit in units if unit.spread)
        self.assertEqual(counts[0], 0)
        self.assertEqual(counts[1], 1)
        self.assertLessEqual(counts[2], 2)
        self.assertGreater(counts[None], counts[2])

    def test_a_lower_bias_asks_more_of_a_double_page(self):
        ratios = [2.3, 1.5, 1.5] * 4

        def spreads(bias):
            spec = SpreadSpec(SPREAD.width, SPREAD.height, SPREAD.fold_x, SPREAD.clear, bias)
            units = plan_photo_units(ratios, PAGE_W, PAGE_H, 41, PAGE_MIN, spread=spec)
            return sum(1 for unit in units if unit.spread)

        self.assertLessEqual(spreads(-0.6), spreads(0.0))
        self.assertEqual(spreads(-3.0), 0)

    def test_budget_grows_with_the_level_and_the_size_of_the_album(self):
        self.assertEqual(spread_budget("off", 100), 0)
        few, some, many = (spread_budget(level, 100) for level in ("few", "some", "many"))
        self.assertTrue(0 < few < some < many)
        self.assertGreaterEqual(spread_budget("few", 5), 1)
        self.assertEqual(spread_budget("some", 0), 0)

    def test_single_page_planning_ignores_double_pages(self):
        pages = plan_photo_pages([2.3, 1.5, 1.5], PAGE_W, PAGE_H, 41, PAGE_MIN)
        self.assertEqual(sum(pages), 3)


if __name__ == "__main__":
    unittest.main()
