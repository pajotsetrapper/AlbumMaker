from __future__ import annotations

import random
import unittest

from albummaker.print_layout import (
    Layout,
    layout_photos,
    plan_photo_pages,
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


if __name__ == "__main__":
    unittest.main()
