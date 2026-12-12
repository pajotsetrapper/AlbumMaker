# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Pure photo-page layout: no images, no drawing, only aspect ratios and boxes.

A page of photos is laid out as a *slicing tree*: photos are split side by
side (equal heights) or stacked (equal widths), recursively. Because every
split shares an edge, the finished block is always a clean rectangle: no
ragged edges and no blank corners. Photos are never cropped or distorted.

Every subtree's width is an affine function of its height, ``w = a*h + b``
(a leaf photo has ``a = aspect ratio``), which makes the whole search exact
and cheap for the handful of photos on one page.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Optional, Sequence

Box = tuple[int, int, int, int]

MAX_PHOTOS_PER_PAGE = 6
_PERMUTE_UP_TO = 4  # try every photo order for small pages
_INVERSION_PENALTY = 0.012

# Planner tuning. Coverage is the share of the photo area the pictures fill.
PAGE_COST = 0.85
SINGLE_FILL_TARGET = 0.72
SINGLE_RUN_PENALTY = 0.10
SINGLE_BASE_PENALTY = 0.07   # a single big photo is an accent, not the default
DENSE_REPEAT_PENALTY = 0.06  # two crowded (4+) pages in a row
PANORAMA_RATIO = 2.0         # only photos at least this wide may cross the fold
SPREAD_BONUS = 0.03          # tie-break in favour of a real double-page photo
SPREAD_REPEAT_PENALTY = 0.08 # two panorama spreads in a row
FILLER_PENALTY = 0.15        # on top of a page's cost: a blank page so a requested spread starts left
END_LEFT_BONUS = 0.08        # a story page likes to start on a left page
DENSITY_PENALTY = {1: 0.0, 2: 0.0, 3: 0.02, 4: 0.10, 5: 0.22, 6: 0.35}


@dataclass(frozen=True)
class Layout:
    boxes: tuple[Box, ...]      # in the order of the ratios that were passed in
    coverage: float             # photo area / rectangle area
    min_area: int               # smallest photo area in pixels
    score: float                # coverage plus small tie-break terms
    crossing: tuple[int, ...] = ()   # photos (input index) that straddle the fold


@dataclass(frozen=True)
class Fold:
    """A binding fold inside the layout rectangle.

    Photos must keep ``clear`` pixels away from ``x``, except photos marked
    crossable, which may straddle it (at least a quarter of their width on
    each side, so the fold never clips an edge).
    """

    x: int
    clear: int
    crossable: tuple[bool, ...]


def _trees(count: int, gap: float):
    """All slicing trees over ``count`` leaves in order, as (a, b, tree)."""
    return _trees_cached(count, round(gap, 3))


@lru_cache(maxsize=None)
def _trees_cached(count: int, gap: float):
    return _build_trees(0, count, gap)


def _build_trees(start: int, end: int, gap: float):
    # Leaves are filled in later (they only need the ratio), so the shapes
    # are generated once per (count, gap) and re-used for every ratio set.
    memo: dict[tuple[int, int], list] = {}

    def build(i: int, j: int) -> list:
        key = (i, j)
        if key in memo:
            return memo[key]
        if j - i == 1:
            memo[key] = [("leaf", i)]
            return memo[key]
        shapes = []
        for k in range(i + 1, j):
            for left in build(i, k):
                for right in build(k, j):
                    shapes.append(("H", left, right))
                    shapes.append(("V", left, right))
        memo[key] = shapes
        return shapes

    return tuple(build(start, end))


def _measure(shape, leaves: Sequence[tuple[float, float]], gap: float):
    """Return (a, b) with width = a * height + b for the shape.

    A leaf is a photo with an optional caption strip of ``c`` pixels under it:
    its cell is ``h = w / ratio + c`` high, so ``w = ratio * h - ratio * c``.
    """
    kind = shape[0]
    if kind == "leaf":
        return leaves[shape[1]]
    a1, b1 = _measure(shape[1], leaves, gap)
    a2, b2 = _measure(shape[2], leaves, gap)
    if kind == "H":
        return a1 + a2, b1 + b2 + gap
    # V: same width, heights add up. h(w) = w*(1/a1 + 1/a2) - (b1/a1 + b2/a2) + gap
    slope = 1 / a1 + 1 / a2
    offset = gap - b1 / a1 - b2 / a2
    return 1 / slope, -offset / slope


def _place(shape, leaves, gap, x, y, w, h, out):
    kind = shape[0]
    if kind == "leaf":
        out[shape[1]] = (x, y, x + w, y + h)
        return
    a1, b1 = _measure(shape[1], leaves, gap)
    a2, b2 = _measure(shape[2], leaves, gap)
    if kind == "H":
        w1 = a1 * h + b1
        w2 = a2 * h + b2
        _place(shape[1], leaves, gap, x, y, w1, h, out)
        _place(shape[2], leaves, gap, x + w1 + gap, y, w2, h, out)
    else:
        h1 = (w - b1) / a1
        h2 = (w - b2) / a2
        _place(shape[1], leaves, gap, x, y, w, h1, out)
        _place(shape[2], leaves, gap, x, y + h1 + gap, w, h2, out)


def _inversions(order: Sequence[int]) -> int:
    return sum(1 for i in range(len(order)) for j in range(i + 1, len(order))
               if order[i] > order[j])


def layout_photos(
    ratios: Sequence[float],
    width: int,
    height: int,
    gap: int,
    min_area: float = 0,
    allow_reorder: bool = True,
    fold: Optional[Fold] = None,
    strips: Optional[Sequence[int]] = None,
) -> Optional[Layout]:
    """Best justified layout of the photos in a width x height rectangle.

    Returns None when no arrangement keeps every photo at least ``min_area``
    pixels. Boxes are returned in the order of ``ratios``.

    ``strips`` reserves that many pixels under each photo (for its caption):
    the returned box is the whole cell, photo on top, strip below. Coverage and
    ``min_area`` count only the photo.
    """
    count = len(ratios)
    if count == 0 or width <= 0 or height <= 0:
        return None
    strip_key = tuple(int(v) for v in strips) if strips is not None else (0,) * count
    return _layout_cached(
        tuple(round(ratio, 3) for ratio in ratios), int(width), int(height),
        int(gap), round(float(min_area)), bool(allow_reorder), fold, strip_key,
    )


@lru_cache(maxsize=8192)
def _layout_cached(ratios, width, height, gap, min_area, allow_reorder, fold, strips):
    count = len(ratios)
    if count > 1 and allow_reorder and count <= _PERMUTE_UP_TO:
        orders = list(itertools.permutations(range(count)))
    else:
        orders = [tuple(range(count))]
    shapes = _trees(count, gap)
    rect_area = width * height
    best: Optional[Layout] = None
    for order in orders:
        leaves = [(ratios[i], -ratios[i] * strips[i]) for i in order]
        penalty = _INVERSION_PENALTY * _inversions(order)
        for shape in shapes:
            a, b = _measure(shape, leaves, gap)
            if a <= 0:
                continue
            block_h = min(height, (width - b) / a)
            if block_h <= 0:
                continue
            block_w = a * block_h + b
            if block_w > width + 0.5:
                continue
            boxes: list = [None] * count
            offset_x = (width - block_w) / 2
            offset_y = (height - block_h) / 2
            _place(shape, leaves, gap, offset_x, offset_y, block_w, block_h, boxes)
            crossing: list[int] = []
            if fold is not None:
                valid = True
                for position, (x1, _y1, x2, _y2) in enumerate(boxes):
                    if x2 <= fold.x - fold.clear or x1 >= fold.x + fold.clear:
                        continue
                    original = order[position]
                    span = x2 - x1
                    if (fold.crossable[original] and fold.x - x1 >= span * 0.25
                            and x2 - fold.x >= span * 0.25):
                        crossing.append(original)
                    else:
                        valid = False
                        break
                if not valid:
                    continue
            areas = [(bx[2] - bx[0]) * (bx[3] - bx[1] - strips[order[pos]])
                     for pos, bx in enumerate(boxes)]
            if min(areas) < max(min_area, 1):
                continue
            coverage = sum(areas) / rect_area
            balance = min(areas) / (sum(areas) / count)
            score = coverage + 0.05 * balance - penalty - 0.004 * _depth(shape)
            if best is None or score > best.score:
                in_order = [None] * count
                for position, original in enumerate(order):
                    x1, y1, x2, y2 = boxes[position]
                    in_order[original] = (
                        round(x1), round(y1), round(x2), round(y2),
                    )
                best = Layout(tuple(in_order), coverage, round(min(areas)), score,
                              tuple(sorted(crossing)))
    return best


def _depth(shape) -> int:
    if shape[0] == "leaf":
        return 0
    return 1 + max(_depth(shape[1]), _depth(shape[2]))


def grid_layout(count: int, width: int, height: int) -> tuple[Box, ...]:
    """Plain grid used only when a caller insists on exactly ``count`` photos."""
    columns = max(1, round((width / height) ** 0.5 * count ** 0.5))
    rows = (count + columns - 1) // columns
    boxes = []
    for index in range(count):
        row, column = divmod(index, columns)
        boxes.append((
            column * width // columns, row * height // rows,
            (column + 1) * width // columns, (row + 1) * height // rows,
        ))
    return tuple(boxes)


def best_prefix_layout(
    ratios: Sequence[float], width: int, height: int, gap: int,
    max_photos: int, min_area: float, min_single_area: Optional[float] = None,
    min_coverage: float = 0.0, strips: Optional[Sequence[int]] = None,
) -> tuple[int, Optional[Layout]]:
    """Choose how many leading photos to place in a rectangle (e.g. beside text).

    Every count is tried; the fullest arrangement wins, with a small bonus for
    showing more photos. A lone lead photo is always placed unless the caller
    sets ``min_single_area``.
    """
    limit = min(len(ratios), max_photos)
    best_value, best_count, best_found = float("-inf"), 0, None
    for count in range(1, limit + 1):
        if count == 1:
            floor = 0 if min_single_area is None else max(min_area, min_single_area)
        else:
            floor = min_area
        found = layout_photos(ratios[:count], width, height, gap, floor,
                              strips=strips[:count] if strips is not None else None)
        if found is None or (count > 1 and found.coverage < min_coverage):
            continue
        value = found.coverage + 0.03 * (count - 1)
        if value > best_value + 1e-9:
            best_value, best_count, best_found = value, count, found
    return best_count, best_found


@dataclass(frozen=True)
class SpreadSpec:
    """Double-page photo area: ``width`` x ``height`` with the fold at ``fold_x``."""

    width: int
    height: int
    fold_x: int
    clear: int
    bias: float = SPREAD_BONUS   # added to a double page's score: higher = more spreads


# How readily panoramas get a double page: (score bias, one spread per N photos).
# The count is a hard cap for the whole album, so the control is predictable.
SPREAD_LEVELS = {
    "few": (-0.10, 30),
    "some": (0.0, 15),
    "many": (SPREAD_BONUS, 8),
}


def spread_budget(level: str, photo_count: int) -> int:
    """Most double pages an album of ``photo_count`` photos may have."""
    if level not in SPREAD_LEVELS or photo_count <= 0:
        return 0
    per = SPREAD_LEVELS[level][1]
    return max(1, round(photo_count / per))


@dataclass(frozen=True)
class Unit:
    """One planned page (``spread`` False) or double page (``spread`` True)."""

    size: int            # photos in the unit
    spread: bool = False
    filler: bool = False  # a blank page (size 0) that puts a requested spread on a left page


def plan_photo_units(
    ratios: Sequence[float],
    width: int,
    height: int,
    gap: int,
    min_area: float,
    max_photos: int = MAX_PHOTOS_PER_PAGE,
    spread: Optional[SpreadSpec] = None,
    start_left: bool = True,
    end_left_bonus: float = 0.0,
    extra_pages: Optional[Callable[[int, int, bool, "Layout"], int]] = None,
    max_spreads: Optional[int] = None,
    strips: Optional[Sequence[int]] = None,
    solo: Optional[Sequence[bool]] = None,
    span: Optional[Sequence[bool]] = None,
) -> list[Unit]:
    """Split consecutive photos over pages and double pages.

    The score of a page is how much of it the photos fill, minus a cost for
    using a page, a penalty for crowded pages, and a growing penalty for runs
    of one-photo pages so single big photos stay a deliberate accent.

    With ``spread`` set, a panorama may cross the fold of a double page that
    starts on a left page. ``start_left`` says whether the first photo lands on
    a left page; ``end_left_bonus`` rewards ending so the next page is a left
    page (where a story page likes to start). ``extra_pages(pos, size, spread,
    layout)`` returns notes pages that follow a unit and so shift page parity.
    ``max_spreads`` caps the double pages in this run (None = no cap).

    ``solo[i]`` True means photo ``i`` was asked for a page of its own (a "full
    page" hint): it is always planned as a one-photo page, never shares a page
    or a double page, and is exempt from the penalties that keep single-photo
    pages occasional. Without ``solo`` the plan is exactly what it was before.

    ``span[i]`` True means photo ``i`` was asked for a double page of its own
    (a "spread" hint; needs ``spread``). It may be any shape: it is laid out
    across the fold, uncropped, alone. Such a double page does not use up the
    ``max_spreads`` budget, which is for panoramas the planner picks itself.
    It still has to start on a left page: when it would not, one blank page
    (a ``filler`` unit of size 0, costly enough to be a last resort) goes before it.
    """
    total = len(ratios)
    if total == 0:
        return []
    if span is not None and not any(span):
        span = None
    if span is not None and spread is None:
        raise ValueError("Double-page hints need a double-page area (spread).")
    if solo is not None and not any(solo):
        solo = None
    pinned = None   # photos that never share a page: they asked for a page or a double page of their own
    if solo is not None or span is not None:
        pinned = [bool(solo and solo[i]) or bool(span and span[i]) for i in range(total)]
    if spread is None:
        budget = 0
    else:
        budget = total if max_spreads is None else max(0, min(max_spreads, total))
    negative = float("-inf")
    states = 6   # previous page: 0 normal, 1-3 run of singles, 4 crowded, 5 spread
    # best[pos][state][side][left]: side 0 = next page is a left page, 1 = right
    # page; left = how many more double pages this run may still use.
    best = [[[[negative] * (budget + 1) for _ in range(2)] for _ in range(states)]
            for _ in range(total + 1)]
    choice = [[[[None] * (budget + 1) for _ in range(2)] for _ in range(states)]
              for _ in range(total + 1)]
    for state in range(states):
        for left in range(budget + 1):
            best[total][state][0][left] = end_left_bonus
            best[total][state][1][left] = 0.0
    for pos in range(total - 1, -1, -1):
        options = []
        for size in range(1, min(max_photos, total - pos) + 1):
            if pinned is not None and size > 1 and any(pinned[pos:pos + size]):
                break   # a pinned photo is never part of a bigger page: no larger window works
            is_pinned = pinned is not None and pinned[pos]
            window = ratios[pos:pos + size]
            window_strips = strips[pos:pos + size] if strips is not None else None
            if span is not None and span[pos]:
                # asked for a double page: any shape may cross the fold, and nothing else
                # is offered (if the layout somehow fails, a plain page is the fallback)
                wide = layout_photos(window, spread.width, spread.height, gap, 0,
                                     fold=Fold(spread.fold_x, spread.clear, (True,)),
                                     strips=window_strips)
                if wide is not None and wide.crossing:
                    pages = 2 + (extra_pages(pos, 1, True, wide) if extra_pages else 0)
                    options.append((Unit(1, True), wide, pages))
                    break
            found = layout_photos(window, width, height, gap,
                                  0 if size == 1 else min_area, strips=window_strips)
            if found is not None:
                pages = 1 + (extra_pages(pos, size, False, found) if extra_pages else 0)
                options.append((Unit(size, False), found, pages))
            if (spread is not None and budget > 0 and not is_pinned
                    and any(r >= PANORAMA_RATIO for r in window)):
                fold = Fold(spread.fold_x, spread.clear,
                            tuple(r >= PANORAMA_RATIO for r in window))
                wide = layout_photos(window, spread.width, spread.height, gap,
                                     min_area, fold=fold, strips=window_strips)
                if wide is not None and wide.crossing:
                    pages = 2 + (extra_pages(pos, size, True, wide) if extra_pages else 0)
                    options.append((Unit(size, True), wide, pages))
        for state in range(states):
            for side in (0, 1):
                for left in range(budget + 1):
                    top, pick = negative, None
                    requested = span is not None and span[pos]
                    if requested and side == 1 and options and options[0][0].spread:
                        # a requested double page can't start on a right page: a blank page first
                        tail = best[pos][0][0][left]   # (state 0, side 0 of this position is done already)
                        if tail != negative:
                            top = tail - PAGE_COST - FILLER_PENALTY
                            pick = (Unit(0, False, True), 0, 0, left)
                    for unit, found, pages in options:
                        if unit.spread and (side != 0 or (left == 0 and not requested)):
                            continue   # starts on a left page, and needs budget (a requested one needs none)
                        if unit.spread and requested:
                            score = 2 * (found.coverage - PAGE_COST)
                            next_state, next_left = 5, left
                        elif unit.spread:
                            score = (2 * (found.coverage - PAGE_COST)
                                     - DENSITY_PENALTY.get(math.ceil(unit.size / 2), 0.4)
                                     + spread.bias)
                            if state == 5:
                                score -= SPREAD_REPEAT_PENALTY
                            next_state, next_left = 5, left - 1
                        else:
                            score = (found.coverage - PAGE_COST
                                     - DENSITY_PENALTY.get(unit.size, 0.4))
                            if unit.size == 1 and solo is not None and solo[pos]:
                                score = found.coverage - PAGE_COST   # asked for: no accent penalties
                                next_state = 0
                            elif unit.size == 1:
                                if found.coverage < SINGLE_FILL_TARGET:
                                    score -= SINGLE_FILL_TARGET - found.coverage
                                run = state if 1 <= state <= 3 else 0
                                score -= SINGLE_BASE_PENALTY + SINGLE_RUN_PENALTY * run
                                next_state = min(3, run + 1)
                            elif unit.size >= 4:
                                if state == 4:
                                    score -= DENSE_REPEAT_PENALTY
                                next_state = 4
                            else:
                                next_state = 0
                            next_left = left
                        next_side = (side + pages) % 2
                        tail = best[pos + unit.size][next_state][next_side][next_left]
                        if tail == negative:
                            continue
                        if score + tail > top + 1e-9:
                            top, pick = score + tail, (unit, next_state, next_side, next_left)
                    best[pos][state][side][left] = top
                    choice[pos][state][side][left] = pick
    units: list[Unit] = []
    pos, state, side, left = 0, 0, 0 if start_left else 1, budget
    while pos < total:
        pick = choice[pos][state][side][left]
        if pick is None:
            raise ValueError("Could not plan a print page for the remaining photos.")
        unit, state, side, left = pick
        units.append(unit)
        pos += unit.size
    return units


def plan_photo_pages(
    ratios: Sequence[float],
    width: int,
    height: int,
    gap: int,
    min_area: float,
    max_photos: int = MAX_PHOTOS_PER_PAGE,
) -> list[int]:
    """Single-page planning (no double pages): photos per page."""
    return [unit.size for unit in plan_photo_units(
        ratios, width, height, gap, min_area, max_photos)]
