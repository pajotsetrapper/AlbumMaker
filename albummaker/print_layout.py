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
from dataclasses import dataclass, replace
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
# Used only when photos may change places to avoid such a blank page.
MOVE_FILLER_PENALTY = 1.0    # the blank page becomes a true last resort
MOVE_COST = 0.1              # per photo that swaps places with the double page
MAX_MOVE = 2                 # at most this many photos swap places with it
END_LEFT_BONUS = 0.08        # a story page likes to start on a left page
DENSITY_PENALTY = {1: 0.0, 2: 0.0, 3: 0.02, 4: 0.10, 5: 0.22, 6: 0.35}

# A highlighted photo (flagged Full page or Spread) may share its page or double page with
# a few smaller photos when there is room, as long as it stays the highlight.
HERO_KEEP_PAGE = 0.65        # it keeps at least this share of the area it would have alone on its page ...
HERO_KEEP_SPREAD = 0.55      # ... or on its double page, a bit less
HERO_DOMINANCE = 2.0         # ... and is at least this many times as big as any photo it shares with
MAX_SHARED_PHOTOS = 3        # the highlight and at most two others, so nothing gets small
PLAIN_SINGLE_PENALTY = 0.5   # a "keep ordinary" photo on a page of its own: only when nothing else fits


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
    # (A beside B) beside C looks the same as A beside (B beside C), and likewise
    # for stacking: keep only the shallowest tree of each arrangement.
    def flat(t, kind):
        if t[0] == "leaf":
            return (t[1],)
        if t[0] == kind:
            return flat(t[1], kind) + flat(t[2], kind)
        return (canon(t),)

    def canon(t):
        if t[0] == "leaf":
            return t[1]
        return (t[0],) + flat(t, t[0])

    keep = {}
    for tree in _build_trees(0, count, gap):
        key = canon(tree)
        if key not in keep or _depth(tree) < _depth(keep[key]):
            keep[key] = tree
    return tuple(keep.values())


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
            depth_cost = 0.004 * _depth(shape)
            # no photo area can exceed the block, so this shape cannot beat the best one
            if best is not None and block_w * block_h / rect_area + 0.051 - penalty - depth_cost <= best.score:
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


_HERO_SIZES = tuple(1 - 0.05 * step for step in range(9))     # the highlight's size (length), 100% down to 60%
_HERO_BAND_SIZES = (1.0, 0.75, 0.55)                         # how much of the room left the others may use
_HERO_FOLD_POSITIONS = (0.5, 0.4, 0.6, 0.3, 0.7)             # where the fold crosses a highlight (share from its left)


def layout_with_highlight(
    ratios: Sequence[float],
    hero: int,
    width: int,
    height: int,
    gap: int,
    min_area: float = 0,
    strips: Optional[Sequence[int]] = None,
    fold: Optional[tuple[int, int]] = None,
    hero_keep: float = HERO_KEEP_PAGE,
    dominance: float = HERO_DOMINANCE,
) -> Optional[Layout]:
    """A page (or double page) where one photo, the highlight, stays the star and the others
    take the room it leaves, without being stretched to match it.

    The highlight keeps its shape and sits against the others: they go in a band below,
    above or beside it, and the group is centred (the highlight need not be centred on the
    page, or in the middle of a double page). It is tried at a range of sizes, down to
    ``hero_keep`` of the area it would have alone, and must stay at least ``dominance`` times as big as every
    other photo, each of which keeps at least ``min_area``. With ``fold`` (x, clear) the
    highlight has to straddle that line, at least a quarter of it on each side, and the
    others keep ``clear`` away. Returns the best arrangement, or None when no size works.
    """
    count = len(ratios)
    if count < 2 or not 0 <= hero < count or width <= 0 or height <= 0:
        return None
    strip_key = tuple(int(v) for v in strips) if strips is not None else (0,) * count
    return _highlight_cached(
        tuple(round(ratio, 3) for ratio in ratios), int(hero), int(width), int(height), int(gap),
        round(float(min_area)), strip_key, tuple(fold) if fold is not None else None,
        round(float(hero_keep), 4), round(float(dominance), 4))


def _band_boxes(ratios, strips, x, width, height, gap, min_area, fold):
    """Ways to lay the other photos out in a band at ``x``: lists of boxes (x absolute, y from
    the top of the band). Across a fold the band is split in two and the photos are shared
    out over the halves, so that none touches the fold."""
    if width < 1 or height < 1:
        return []
    if fold is None or not (x - 0.5 <= fold[0] - fold[1] and fold[0] + fold[1] <= x + width + 0.5):
        found = layout_photos(ratios, int(width), int(height), gap, min_area, strips=strips)
        if found is None:
            return []
        return [[(x + b[0], b[1], x + b[2], b[3]) for b in found.boxes]]
    fold_x, clear = fold
    halves = ((x, fold_x - clear - x), (fold_x + clear, x + width - fold_x - clear))
    count = len(ratios)
    options = []
    for mask in range(2 ** count):
        parts = [[i for i in range(count) if (mask >> i & 1) == side] for side in (0, 1)]
        boxes = [None] * count
        for indices, (left, room) in zip(parts, halves):
            if not indices:
                continue
            if room < 1:
                boxes = None
                break
            found = layout_photos(tuple(ratios[i] for i in indices), int(room), int(height), gap,
                                  min_area, strips=tuple(strips[i] for i in indices))
            if found is None:
                boxes = None
                break
            for i, b in zip(indices, found.boxes):
                boxes[i] = (left + b[0], b[1], left + b[2], b[3])
        if boxes is not None:
            options.append(boxes)
    return options


@lru_cache(maxsize=4096)
def _highlight_cached(ratios, hero, width, height, gap, min_area, strips, fold,
                      hero_keep, dominance):
    count = len(ratios)
    others = [i for i in range(count) if i != hero]
    other_ratios = tuple(ratios[i] for i in others)
    other_strips = tuple(strips[i] for i in others)
    rect_area = width * height
    ratio, strip = ratios[hero], strips[hero]
    tallest = min(height, width / ratio + strip)   # the highlight's cell: full width, or full height
    fold_x, clear = fold if fold is not None else (None, 0)
    best: Optional[Layout] = None
    for size in _HERO_SIZES:
        cell_h = tallest * size
        cell_w = (cell_h - strip) * ratio
        if cell_w <= 0 or cell_w > width + 0.5:
            continue
        if size * size < hero_keep:
            break      # smaller than that it is no longer the highlight
        for side in ("below", "above", "right", "left"):
            vertical = side in ("below", "above")
            for across in (_HERO_FOLD_POSITIONS if fold is not None and not vertical else (None,)):
                for use in _HERO_BAND_SIZES:
                    if vertical:
                        hero_x = (min(max(fold_x - cell_w / 2, 0), width - cell_w)
                                  if fold is not None else (width - cell_w) / 2)
                        band_x, band_w = 0, width
                        band_h = (height - cell_h - gap) * use
                    else:
                        hero_y = (height - cell_h) / 2
                        band_h = height
                        if fold is not None:
                            hero_x = fold_x - across * cell_w
                            if hero_x < 0 or hero_x + cell_w > width + 0.5:
                                continue
                        else:
                            hero_x = 0
                        room = ((width - (hero_x + cell_w + gap)) if side == "right"
                                else hero_x - gap) if fold is not None else width - cell_w - gap
                        band_w = room * use
                        band_x = ((hero_x + cell_w + gap) if side == "right"
                                  else hero_x - gap - band_w) if fold is not None else 0
                    for band in _band_boxes(other_ratios, other_strips, band_x, band_w, band_h,
                                            gap, min_area, fold):
                        left = min(b[0] for b in band)
                        top = min(b[1] for b in band)
                        right = max(b[2] for b in band)
                        bottom = max(b[3] for b in band)
                        other_w, other_h = right - left, bottom - top
                        shift_x = 0
                        if vertical:
                            total = cell_h + gap + other_h
                            y0 = (height - total) / 2
                            hero_y = y0 if side == "below" else y0 + other_h + gap
                            shift_y = (y0 + cell_h + gap if side == "below" else y0) - top
                        else:
                            shift_y = (height - other_h) / 2 - top
                            if fold is None:       # a page: the group is centred as a whole
                                total = cell_w + gap + other_w
                                x0 = (width - total) / 2
                                hero_x = x0 if side == "right" else x0 + other_w + gap
                                shift_x = ((x0 + cell_w + gap) if side == "right"
                                           else x0) - left
                            else:                  # the others sit against the highlight
                                shift_x = ((hero_x + cell_w + gap - left) if side == "right"
                                           else hero_x - gap - other_w - left)
                        hero_box = (hero_x, hero_y, hero_x + cell_w, hero_y + cell_h)
                        if fold is not None and not (fold_x - hero_box[0] >= cell_w * 0.25
                                                     and hero_box[2] - fold_x >= cell_w * 0.25):
                            continue
                        boxes: list = [None] * count
                        boxes[hero] = hero_box
                        for index, (x1, y1, x2, y2) in zip(others, band):
                            boxes[index] = (x1 + shift_x, y1 + shift_y, x2 + shift_x, y2 + shift_y)
                        if fold is not None and any(
                                not (box[2] <= fold_x - clear + 0.5 or box[0] >= fold_x + clear - 0.5)
                                for index, box in enumerate(boxes) if index != hero):
                            continue
                        if any(box[0] < -0.5 or box[1] < -0.5 or box[2] > width + 0.5
                               or box[3] > height + 0.5 for box in boxes):
                            continue
                        areas = [(b[2] - b[0]) * (b[3] - b[1] - strips[i])
                                 for i, b in enumerate(boxes)]
                        if any(areas[hero] < dominance * area
                               for i, area in enumerate(areas) if i != hero):
                            continue
                        score = sum(areas) / rect_area + 0.10 * areas[hero] / sum(areas)
                        if best is None or score > best.score:
                            best = Layout(
                                tuple(tuple(round(v) for v in box) for box in boxes),
                                sum(areas) / rect_area, round(min(areas)), score,
                                (hero,) if fold is not None else ())
    return best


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
    hero: int = -1       # the highlighted photo (flagged Full page or Spread) in the unit, if any
    requested: bool = False   # a double page that was asked for with a Spread flag
    start: int = -1      # index of the unit's first photo (-1 for a filler)
    moved: bool = False  # an ordinary page that swapped places with a requested double page


def crossable_flags(ratios: Sequence[float], plain: Optional[Sequence[bool]] = None,
                    hero: int = -1, requested: bool = False) -> tuple[bool, ...]:
    """Which photos of a double page may straddle the fold: the highlight of a requested
    double page (only that one), else the panoramas that are not marked "keep ordinary"."""
    if requested:
        return tuple(index == hero for index in range(len(ratios)))
    return tuple(ratio >= PANORAMA_RATIO and not (plain and plain[index])
                 for index, ratio in enumerate(ratios))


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
    plain: Optional[Sequence[bool]] = None,
    share: bool = False,
    reorder: bool = False,
    days: Optional[Sequence] = None,
    _moving: bool = False,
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

    With ``share``, a photo asked for with ``solo`` or ``span`` may share its page or double
    page with up to two other photos when there is room: it stays the highlight (see
    ``HERO_KEEP_PAGE`` and ``HERO_DOMINANCE``) and need not be centred, so the others fill
    what it leaves. The planner takes a shared page when it scores better than the highlight alone. Without
    ``share`` such a photo is always alone, as before.

    ``plain[i]`` True means photo ``i`` was marked "keep ordinary": it never crosses the
    fold of a double page the planner picks, and it only gets a page of its own when
    nothing else can go with it.

    With ``reorder``, and only when the plan in time order needs a filler, up to
    ``MAX_MOVE`` unflagged photos may swap places with the requested double page. All
    photos involved must have the same ``days`` entry (None = all one day). Units come
    back in print order; ``Unit.start`` says which photos each one holds.
    """
    total = len(ratios)
    if total == 0:
        return []
    if reorder and not _moving:
        settings = dict(
            max_photos=max_photos, spread=spread, start_left=start_left,
            end_left_bonus=end_left_bonus, extra_pages=extra_pages, max_spreads=max_spreads,
            strips=strips, solo=solo, span=span, plain=plain, share=share, days=days)
        in_order = plan_photo_units(ratios, width, height, gap, min_area, **settings)
        fillers = sum(unit.filler for unit in in_order)
        if not fillers:
            return in_order
        moved = plan_photo_units(ratios, width, height, gap, min_area, **settings,
                                 reorder=True, _moving=True)
        return moved if sum(unit.filler for unit in moved) < fillers else in_order
    filler_penalty = MOVE_FILLER_PENALTY if _moving else FILLER_PENALTY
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
    def rate(unit, found, state, left, at):
        """(score, next state, next budget) of a unit whose first photo is ``at``."""
        if unit.spread and unit.requested:
            return 2 * (found.coverage - PAGE_COST), 5, left
        if unit.spread:
            score = (2 * (found.coverage - PAGE_COST)
                     - DENSITY_PENALTY.get(math.ceil(unit.size / 2), 0.4) + spread.bias)
            if state == 5:
                score -= SPREAD_REPEAT_PENALTY
            return score, 5, left - 1
        score = found.coverage - PAGE_COST - DENSITY_PENALTY.get(unit.size, 0.4)
        next_state = 0
        if unit.size == 1 and solo is not None and solo[at]:
            score = found.coverage - PAGE_COST   # asked for: no accent penalties
        elif unit.hero >= 0:
            pass                                 # a highlight and the photos that share its page
        elif unit.size == 1:
            if plain is not None and plain[at]:
                score -= PLAIN_SINGLE_PENALTY
            if found.coverage < SINGLE_FILL_TARGET:
                score -= SINGLE_FILL_TARGET - found.coverage
            run = state if 1 <= state <= 3 else 0
            score -= SINGLE_BASE_PENALTY + SINGLE_RUN_PENALTY * run
            next_state = min(3, run + 1)
        elif unit.size >= 4:
            if state == 4:
                score -= DENSE_REPEAT_PENALTY
            next_state = 4
        return score, next_state, left

    def passed_page(at, count):
        """The ordinary page of photos that swap places with a double page, or None."""
        if at + count > total or (pinned is not None and any(pinned[at:at + count])):
            return None
        found = layout_photos(ratios[at:at + count], width, height, gap,
                              0 if count == 1 else min_area,
                              strips=strips[at:at + count] if strips is not None else None)
        if found is None:
            return None
        pages = 1 + (extra_pages(at, count, False, found) if extra_pages else 0)
        return Unit(count, False, start=at, moved=True), found, pages

    def one_day(first, end):
        return days is None or len(set(days[first:end])) == 1

    def swaps(pos, side):
        """Ways to swap a few photos with a requested double page: (units in print order, end)."""
        for count in range(1, MAX_MOVE + 1):
            if side == 1:    # the double page is next in line: let later photos go first
                for wide in options_at[pos]:
                    if not wide[0].requested:
                        continue
                    at = pos + wide[0].size
                    other = passed_page(at, count)
                    if other and (side + other[2]) % 2 == 0 and one_day(pos, at + count):
                        yield (other, wide), at + count
            else:            # earlier photos would push it to a right page: let it go first
                other = passed_page(pos, count)
                if not other or (side + other[2]) % 2 == 0 or pos + count >= total:
                    continue
                for wide in options_at[pos + count]:
                    end = pos + count + wide[0].size
                    if wide[0].requested and one_day(pos, end):
                        yield (wide, other), end

    options_at: list = [[] for _ in range(total)]
    for pos in range(total - 1, -1, -1):
        options = options_at[pos]
        for size in range(1, min(max_photos, total - pos) + 1):
            hero = -1   # the photo in this window that was asked for a page or double page
            if pinned is not None:
                inside = [i for i in range(size) if pinned[pos + i]]
                if len(inside) > 1 or (inside and size > 1 and (
                        not share or size > MAX_SHARED_PHOTOS)):
                    break   # no larger window works either
                hero = inside[0] if inside else -1
            window = ratios[pos:pos + size]
            window_strips = strips[pos:pos + size] if strips is not None else None
            if hero >= 0 and size > 1:
                # the highlight shares its page with the photos before or after it
                if span is not None and span[pos + hero]:
                    wide = layout_with_highlight(
                        window, hero, spread.width, spread.height, gap, min_area,
                        window_strips, (spread.fold_x, spread.clear),
                        HERO_KEEP_SPREAD, HERO_DOMINANCE)
                    if wide is not None and hero in wide.crossing:
                        pages = 2 + (extra_pages(pos, size, True, wide) if extra_pages else 0)
                        options.append((Unit(size, True, hero=hero, requested=True), wide, pages))
                else:
                    found = layout_with_highlight(window, hero, width, height, gap, min_area,
                                                  window_strips, None, HERO_KEEP_PAGE,
                                                  HERO_DOMINANCE)
                    if found is not None:
                        pages = 1 + (extra_pages(pos, size, False, found) if extra_pages else 0)
                        options.append((Unit(size, False, hero=hero), found, pages))
                continue
            if hero >= 0 and span is not None and span[pos]:
                # asked for a double page: any shape may cross the fold, alone. (If the layout
                # somehow fails, a plain page is the fallback.)
                wide = layout_photos(window, spread.width, spread.height, gap, 0,
                                     fold=Fold(spread.fold_x, spread.clear, (True,)),
                                     strips=window_strips)
                if wide is not None and wide.crossing:
                    pages = 2 + (extra_pages(pos, 1, True, wide) if extra_pages else 0)
                    options.append((Unit(1, True, hero=0, requested=True), wide, pages))
                    continue
            found = layout_photos(window, width, height, gap,
                                  0 if size == 1 else min_area, strips=window_strips)
            if found is not None:
                pages = 1 + (extra_pages(pos, size, False, found) if extra_pages else 0)
                options.append((Unit(size, False), found, pages))
            if spread is not None and budget > 0 and hero < 0:
                flags = crossable_flags(window, plain[pos:pos + size] if plain else None)
                if any(flags):
                    fold = Fold(spread.fold_x, spread.clear, flags)
                    wide = layout_photos(window, spread.width, spread.height, gap,
                                         min_area, fold=fold, strips=window_strips)
                    if wide is not None and wide.crossing:
                        pages = 2 + (extra_pages(pos, size, True, wide) if extra_pages else 0)
                        options.append((Unit(size, True), wide, pages))
        for state in range(states):
            for side in (0, 1):
                for left in range(budget + 1):
                    top, pick = negative, None
                    requested_here = any(unit.requested for unit, _found, _pages in options)
                    if requested_here and side == 1:
                        # a requested double page can't start on a right page: a blank page first
                        tail = best[pos][0][0][left]   # (state 0, side 0 of this position is done already)
                        if tail != negative:
                            top = tail - PAGE_COST - filler_penalty
                            pick = ((Unit(0, False, True),), pos, 0, 0, left)
                    for unit, found, pages in options:
                        if unit.spread and (side != 0 or (left == 0 and not unit.requested)):
                            continue   # starts on a left page, and needs budget (a requested one needs none)
                        score, next_state, next_left = rate(unit, found, state, left, pos)
                        next_side = (side + pages) % 2
                        tail = best[pos + unit.size][next_state][next_side][next_left]
                        if tail == negative:
                            continue
                        if score + tail > top + 1e-9:
                            top = score + tail
                            pick = ((replace(unit, start=pos),), pos + unit.size,
                                    next_state, next_side, next_left)
                    for pair, end in (swaps(pos, side) if _moving else ()):
                        score, at_state, at_side, ordered = 0.0, state, side, []
                        for unit, found, pages in pair:
                            if not unit.moved:   # the double page: after or before the others
                                other = next(u for u, _f, _p in pair if u.moved)
                                unit = replace(unit, start=pos if other.start > pos
                                               else pos + other.size)
                            value, at_state, _left = rate(unit, found, at_state, left, unit.start)
                            score += value - (MOVE_COST * unit.size if unit.moved else 0.0)
                            at_side = (at_side + pages) % 2
                            ordered.append(unit)
                        tail = best[end][at_state][at_side][left]
                        if tail != negative and score + tail > top + 1e-9:
                            top = score + tail
                            pick = (tuple(ordered), end, at_state, at_side, left)
                    best[pos][state][side][left] = top
                    choice[pos][state][side][left] = pick
    units: list[Unit] = []
    pos, state, side, left = 0, 0, 0 if start_left else 1, budget
    while pos < total:
        pick = choice[pos][state][side][left]
        if pick is None:
            raise ValueError("Could not plan a print page for the remaining photos.")
        picked, pos, state, side, left = pick
        units.extend(picked)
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
