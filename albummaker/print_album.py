# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Export a curated trip as print-oriented page images and PDFs."""

from __future__ import annotations

import argparse
import io
import math
import os
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image, ImageCms, ImageColor, ImageDraw, ImageFont

from . import __version__
from .cli import add_content_arg, add_date_check_args, add_location_args, add_timezone_arg, resolve_date_range
from .content import ContentFileError, default_content, day_text, parse_content_file, photo_entry
from .content import resolve_content_path, trip_subtitle, trip_title
from .imaging import LANCZOS, open_upright
from .locations import describe_days, localize_items, locate_items
from .model import DayGroup, MediaItem
from .print_formats import (
    AlbumFormat,
    PROVIDERS,
    album_format,
    cewe_spine_width_mm,
    fotofabriek_spine_width_mm,
)
from .render import trip_cover_item
from .scan import apply_date_check, group_by_day
from .server import build_index
from .site_templates import template_arg, template_names
from .util import setup_console_output
from .versatiles import VersaTilesRenderer

DPI = 300
BLURB_PAGE_POINTS = (693, 594)
BLURB_TRIM_POINTS = (684, 576)
BLURB_BLEED_POINTS = 9
PAGE_IMAGE_INCHES = (10, 8)
_MAX_PHOTOS_PER_PAGE = 6
_MIN_PHOTO_AREA_FRACTION = 0.10
_SINGLE_PHOTO_FILL_TARGET = 0.78
_PHOTO_PAGE_COST = 0.9


@dataclass(frozen=True)
class PrintStyle:
    paper: str
    ink: str
    muted: str
    accent: str
    panel: str
    map_land: str
    route: str


STYLES = {
    "classic": PrintStyle("#12202d", "#263342", "#78818a", "#c89b5b",
                          "#f2eadc", "#d9d2c3", "#b8664c"),
    "journal": PrintStyle("#f4f0e7", "#263e39", "#66736d", "#bf7056",
                          "#fffdf7", "#d9ded3", "#ba684e"),
    "scrapbook": PrintStyle("#e7d8bd", "#483c31", "#827361", "#b9513c",
                            "#fff8e9", "#d2c19e", "#a84839"),
    "cinema": PrintStyle("#151a1c", "#f5f0e7", "#b1b8b5", "#e0ae61",
                         "#242b2c", "#394241", "#e0ae61"),
}

_FONT_CACHE = {}
_EMOJI_FONT_CACHE = {}
_SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _font(size: int, bold: bool = False, serif: bool = False):
    key = size, bold, serif
    if key not in _FONT_CACHE:
        names = []
        if os.name == "nt":
            names.append(r"C:\Windows\Fonts\georgiab.ttf" if serif and bold else
                         r"C:\Windows\Fonts\georgia.ttf" if serif else
                         r"C:\Windows\Fonts\arialbd.ttf" if bold else
                         r"C:\Windows\Fonts\arial.ttf")
        elif sys.platform == "darwin":
            names.append("/System/Library/Fonts/Supplemental/Georgia Bold.ttf" if serif and bold else
                         "/System/Library/Fonts/Supplemental/Georgia.ttf" if serif else
                         "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
                         "/System/Library/Fonts/Supplemental/Arial.ttf")
        names.extend([
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if serif and bold else
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf" if serif else
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "DejaVuSerif-Bold.ttf" if serif and bold else
            "DejaVuSerif.ttf" if serif else
            "DejaVuSans-Bold.ttf" if bold else
            "DejaVuSans.ttf",
        ])
        for name in names:
            try:
                _FONT_CACHE[key] = ImageFont.truetype(name, size)
                break
            except OSError:
                continue
        else:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


def _emoji_font(size: int):
    if size not in _EMOJI_FONT_CACHE:
        names = []
        if os.name == "nt":
            names.append(r"C:\Windows\Fonts\seguiemj.ttf")
        elif sys.platform == "darwin":
            names.append("/System/Library/Fonts/Apple Color Emoji.ttc")
        names.extend([
            "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
            "/usr/share/fonts/truetype/noto/NotoEmoji-Regular.ttf",
        ])
        for name in names:
            try:
                _EMOJI_FONT_CACHE[size] = ImageFont.truetype(name, size)
                break
            except OSError:
                continue
        else:
            _EMOJI_FONT_CACHE[size] = None
    return _EMOJI_FONT_CACHE[size]


_EMOJI_CODEPOINT_RANGES = (
    (0x1F000, 0x1FAFF),
    (0x2600, 0x27BF),
    (0x2300, 0x23FF),
    (0x2B00, 0x2BFF),
    (0x2194, 0x21AA),
)
_EMOJI_CODEPOINTS = {
    0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D,
    0x3297, 0x3299,
}


def _grapheme_clusters(text: str):
    index = 0
    while index < len(text):
        start = index
        first = ord(text[index])
        index += 1
        if 0x1F1E6 <= first <= 0x1F1FF and index < len(text):
            following = ord(text[index])
            if 0x1F1E6 <= following <= 0x1F1FF:
                index += 1
        while index < len(text):
            codepoint = ord(text[index])
            if codepoint == 0x200D and index + 1 < len(text):
                index += 2
            elif (unicodedata.category(text[index]).startswith("M")
                  or 0x1F3FB <= codepoint <= 0x1F3FF
                  or 0xE0020 <= codepoint <= 0xE007F):
                index += 1
            else:
                break
        yield text[start:index]


def _is_emoji_cluster(cluster: str) -> bool:
    if "\ufe0e" in cluster:
        return False
    for character in cluster:
        codepoint = ord(character)
        if (codepoint in _EMOJI_CODEPOINTS
                or any(start <= codepoint <= end for start, end in _EMOJI_CODEPOINT_RANGES)):
            return True
    return "\ufe0f" in cluster or "\u20e3" in cluster


def _text_runs(text: str, font: ImageFont.ImageFont):
    clusters = list(_grapheme_clusters(text))
    if not any(_is_emoji_cluster(cluster) for cluster in clusters):
        return [(text, font, False)] if text else []

    emoji_font = _emoji_font(getattr(font, "size", 0))
    if emoji_font is None:
        return [(text, font, False)]

    runs = []
    for cluster in clusters:
        use_emoji_font = _is_emoji_cluster(cluster)
        run_font = emoji_font if use_emoji_font else font
        if runs and runs[-1][1] is run_font:
            runs[-1] = (runs[-1][0] + cluster, run_font, use_emoji_font)
        else:
            runs.append((cluster, run_font, use_emoji_font))
    return runs


def _measure(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    return int(sum(draw.textlength(run, font=run_font)
                   for run, run_font, _ in _text_runs(text, font)))


def _draw_text(draw: ImageDraw.ImageDraw, xy: tuple, text: str,
               font: ImageFont.ImageFont, **kwargs) -> None:
    x, y = xy
    base_ascent = font.getmetrics()[0]
    for run, run_font, is_emoji in _text_runs(text, font):
        run_kwargs = dict(kwargs)
        if is_emoji:
            run_kwargs["embedded_color"] = True
            y_offset = base_ascent - run_font.getmetrics()[0]
        else:
            y_offset = 0
        draw.text((x, y + y_offset), run, font=run_font, **run_kwargs)
        x += draw.textlength(run, font=run_font)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list:
    lines = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph.strip():
            lines.append("")
            continue
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if line and _measure(draw, candidate, font) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return lines


def _fit_contain(source: Image.Image, size: tuple[int, int], background: str) -> Image.Image:
    width, height = size
    ratio = min(width / source.width, height / source.height)
    scaled = source.resize((max(1, round(source.width * ratio)),
                            max(1, round(source.height * ratio))), LANCZOS)
    fitted = Image.new("RGB", size, background)
    left = (width - scaled.width) // 2
    top = (height - scaled.height) // 2
    fitted.paste(scaled, (left, top))
    scaled.close()
    return fitted


def _photo_image(item: MediaItem, size: tuple[int, int], background: str) -> Image.Image:
    img, _ = open_upright(item.path, draft_to=max(size))
    try:
        profile = img.info.get("icc_profile")
        if isinstance(profile, bytes):
            try:
                converted = ImageCms.profileToProfile(
                    img, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                    ImageCms.createProfile("sRGB"), outputMode="RGB"
                )
            except ImageCms.PyCMSError as exc:
                raise ValueError(f"Could not convert the colour profile in {item.path}: {exc}") from exc
            img.close()
            img = converted
        return _fit_contain(img, size, background)
    finally:
        img.close()


def _map_points(days: list[DayGroup]) -> tuple[list, list]:
    tracks, photos = [], []
    for day in days:
        for stretch in day.track:
            if len(stretch) >= 2:
                tracks.append([(float(lat), float(lon)) for lat, lon in stretch])
        route = [(float(item.lat), float(item.lon)) for item in day.items
                 if item.has_gps and not item.dt_is_fallback]
        if len(route) >= 2:
            tracks.append(route)
        photos.extend((float(item.lat), float(item.lon)) for item in day.items if item.has_gps)
    return tracks, photos


def _draw_map(canvas: Image.Image, box: tuple, days: list[DayGroup], style: PrintStyle,
              renderer: Optional[VersaTilesRenderer] = None, dpi: int = DPI) -> None:
    draw = ImageDraw.Draw(canvas)
    left, top, right, bottom = box
    draw.rounded_rectangle(box, radius=max(8, (right - left) // 35), fill=style.panel)
    tracks, photo_points = _map_points(days)
    all_points = photo_points + [point for track in tracks for point in track]
    if not all_points:
        draw.text((left + 24, (top + bottom) // 2), "No location data for this map",
                  font=_font(max(18, (right - left) // 35)), fill=style.muted)
        return
    if renderer is None:
        raise ValueError("A VersaTiles renderer is required to draw maps with GPS data.")
    inner = (left + 18, top + 18, right - 18, bottom - 18)
    inner_w, inner_h = inner[2] - inner[0], inner[3] - inner[1]
    with renderer.render(inner_w, inner_h, dpi, tracks, photo_points, style) as map_image:
        mask = Image.new("L", map_image.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, map_image.width - 1, map_image.height - 1),
            radius=max(6, (right - left) // 40), fill=255,
        )
        canvas.paste(map_image, (inner[0], inner[1]), mask)
        mask.close()

    draw = ImageDraw.Draw(canvas, "RGBA")
    credit = "Map data © OpenStreetMap contributors · VersaTiles"
    credit_font = _font(max(15, canvas.width // 150))
    pad = max(7, canvas.width // 300)
    text_box = draw.textbbox((0, 0), credit, font=credit_font)
    credit_w, credit_h = text_box[2] - text_box[0], text_box[3] - text_box[1]
    credit_box = (inner[0] + pad, inner[3] - credit_h - pad * 3,
                  inner[0] + credit_w + pad * 3, inner[3] - pad)
    draw.rounded_rectangle(credit_box, radius=max(4, pad), fill=style.panel)
    draw.text((credit_box[0] + pad, credit_box[1] + pad), credit,
              font=credit_font, fill=style.ink)


def _photo_aspect_ratio(item: MediaItem) -> float:
    if item.width and item.height:
        return item.width / item.height
    image, _ = open_upright(item.path, draft_to=1)
    try:
        return image.width / image.height
    finally:
        image.close()


def _page_margin(width: int) -> int:
    return max(24, width // 40)


def _photo_page_area(width: int, height: int) -> int:
    edge = max(1, width // 1500)
    return (width - edge * 2) * (height - edge * 2)


def _photo_collage_layout(
    entries: list[tuple[MediaItem, str]],
    width: int,
    height: int,
    exact_count: Optional[int] = None,
    max_photos: int = _MAX_PHOTOS_PER_PAGE,
    minimum_photo_area: Optional[float] = None,
    allow_fallback: bool = True,
    minimum_single_photo_area: Optional[float] = None,
) -> tuple[int, list[tuple[int, int, int, int]]]:
    """Choose aspect-preserving boxes, trying each photo as the lead."""
    edge = max(1, width // 1500)
    gap = max(3, width // 500)
    left, top = edge, edge
    available_width, available_height = width - edge * 2, height - edge * 2
    limit = min(len(entries), exact_count if exact_count is not None else max_photos)
    if limit <= 0:
        return 0, []
    ratios = [_photo_aspect_ratio(item) for item, _ in entries[:limit]]
    page_area = available_width * available_height
    min_area = (
        minimum_photo_area if minimum_photo_area is not None
        else 0 if exact_count is not None
        else page_area * _MIN_PHOTO_AREA_FRACTION
    )

    def fit(ratio: float, rect: tuple[int, int, int, int]):
        x1, y1, x2, y2 = rect
        rect_width, rect_height = x2 - x1, y2 - y1
        rect_ratio = rect_width / rect_height
        if ratio >= rect_ratio:
            photo_width = rect_width
            photo_height = min(rect_height, round(photo_width / ratio))
        else:
            photo_height = rect_height
            photo_width = min(rect_width, round(photo_height * ratio))
        photo_width, photo_height = max(1, photo_width), max(1, photo_height)
        box = (x1, y1, x1 + photo_width, y1 + photo_height)
        remaining = None
        if photo_width < rect_width - gap:
            remaining = (x1 + photo_width + gap, y1, x2, y2)
        elif photo_height < rect_height - gap:
            remaining = (x1, y1 + photo_height + gap, x2, y2)
        return box, remaining, photo_width * photo_height

    page_box = (left, top, left + available_width, top + available_height)
    page_ratio = available_width / available_height

    def layout_batch(
        batch_size: int,
        hero_index: int,
    ) -> tuple[Optional[list[tuple[int, int, int, int]]], int]:
        hero_box, _, hero_area = fit(ratios[hero_index], page_box)
        if batch_size > 1 and hero_area < min_area:
            return None, 0
        if (batch_size == 1 and minimum_single_photo_area is not None
                and hero_area < minimum_single_photo_area):
            return None, 0
        hero_width, hero_height = hero_box[2] - hero_box[0], hero_box[3] - hero_box[1]
        centered_hero = (
            left + (available_width - hero_width) // 2,
            top + (available_height - hero_height) // 2,
            left + (available_width + hero_width) // 2,
            top + (available_height + hero_height) // 2,
        )
        if batch_size == 1:
            return [centered_hero], hero_area

        if ratios[hero_index] > page_ratio:
            anchor_rects = [
                ((left, top, left + available_width, top + hero_height),
                 [(left, top + hero_height + gap, left + available_width, top + available_height)]),
                ((left, top + available_height - hero_height,
                  left + available_width, top + available_height),
                 [(left, top, left + available_width,
                   top + available_height - hero_height - gap)]),
            ]
        elif ratios[hero_index] < page_ratio:
            anchor_rects = [
                ((left, top, left + hero_width, top + available_height),
                 [(left + hero_width + gap, top, left + available_width, top + available_height)]),
                ((left + available_width - hero_width, top,
                  left + available_width, top + available_height),
                 [(left, top, left + available_width - hero_width - gap,
                   top + available_height)]),
            ]
        else:
            anchor_rects = [(centered_hero, [])]

        best_boxes = None
        best_area = 0
        for anchor_box, free_rects in anchor_rects:
            boxes: list[Optional[tuple[int, int, int, int]]] = [None] * batch_size
            boxes[hero_index] = anchor_box
            free = [rect for rect in free_rects if rect[2] > rect[0] and rect[3] > rect[1]]
            area = hero_area
            for index in range(batch_size):
                if index == hero_index:
                    continue
                placements = []
                for rect_index, rect in enumerate(free):
                    box, remaining, photo_area = fit(ratios[index], rect)
                    if photo_area >= min_area:
                        placements.append((photo_area, rect_index, box, remaining))
                if not placements:
                    break
                photo_area, rect_index, box, remaining = max(placements, key=lambda p: p[0])
                boxes[index] = box
                area += photo_area
                free.pop(rect_index)
                if remaining and remaining[2] > remaining[0] and remaining[3] > remaining[1]:
                    free.append(remaining)
            if any(box is None for box in boxes):
                continue
            complete_boxes = []
            for box in boxes:
                if box is not None:
                    complete_boxes.append(box)
            if area > best_area:
                best_boxes, best_area = complete_boxes, area

        if batch_size == 3 and ratios[hero_index] > page_ratio:
            companion_indices = [index for index in range(batch_size) if index != hero_index]
            max_cell_width = max(1, (available_width - gap) // 2)

            def row_height(cell_width: int) -> tuple[int, int, int]:
                group_width = cell_width * 2 + gap
                hero_height = round(group_width / ratios[hero_index])
                companion_heights = [
                    max(1, round(cell_width / ratios[index]))
                    for index in companion_indices
                ]
                return (
                    hero_height + gap + max(companion_heights),
                    hero_height,
                    max(companion_heights),
                )

            low, high = 1, max_cell_width
            while low < high:
                middle = (low + high + 1) // 2
                if row_height(middle)[0] <= available_height:
                    low = middle
                else:
                    high = middle - 1

            cell_width = low
            total_height, hero_height, companions_height = row_height(cell_width)
            group_width = cell_width * 2 + gap
            if total_height <= available_height:
                row_boxes: list[Optional[tuple[int, int, int, int]]] = [None] * batch_size
                group_left = left + (available_width - group_width) // 2
                row_boxes[hero_index] = (
                    group_left, top, group_left + group_width, top + hero_height
                )
                row_top = top + hero_height + gap
                area = 0
                for position, index in enumerate(companion_indices):
                    box_height = max(1, round(cell_width / ratios[index]))
                    cell_left = group_left + position * (cell_width + gap)
                    y1 = row_top + companions_height - box_height
                    row_boxes[index] = (
                        cell_left, y1, cell_left + cell_width, y1 + box_height
                    )
                    area += cell_width * box_height
                area += group_width * hero_height
                if (area > best_area
                        and all(box is not None for box in row_boxes)
                        and all(
                            _photo_area_in_box(ratios[index], box) >= min_area
                            for index, box in enumerate(row_boxes)
                            if box is not None
                        )):
                    best_boxes = [box for box in row_boxes if box is not None]
                    best_area = area
        return best_boxes, best_area

    if exact_count is not None:
        batch_size = limit
        best_boxes = None
        best_area = 0
        for hero_index in range(batch_size):
            boxes, area = layout_batch(batch_size, hero_index)
            if boxes is not None and area > 0:
                if area > best_area:
                    best_boxes, best_area = boxes, area
        if best_boxes is not None:
            return batch_size, best_boxes
        if not allow_fallback:
            return 0, []

        columns = max(1, round(page_ratio ** 0.5 * batch_size ** 0.5))
        rows = (batch_size + columns - 1) // columns
        boxes = []
        for index in range(batch_size):
            row, column = divmod(index, columns)
            x1 = left + column * available_width // columns
            x2 = left + (column + 1) * available_width // columns
            y1 = top + row * available_height // rows
            y2 = top + (row + 1) * available_height // rows
            boxes.append((x1, y1, x2, y2))
        return batch_size, boxes

    for batch_size in range(limit, 0, -1):
        best_boxes = None
        best_area = 0
        for hero_index in range(batch_size):
            boxes, area = layout_batch(batch_size, hero_index)
            if boxes is not None and area > best_area:
                best_boxes, best_area = boxes, area
        if best_boxes is not None:
            return batch_size, best_boxes
    return 0, []


def _photo_area_in_box(ratio: float, box: tuple[int, int, int, int]) -> int:
    box_width, box_height = box[2] - box[0], box[3] - box[1]
    if box_width / box_height > ratio:
        return round(box_height * ratio) * box_height
    return box_width * round(box_width / ratio)


def _plan_photo_page_counts(
    entries: list[tuple[MediaItem, str]],
    width: int,
    height: int,
    max_photos: int = _MAX_PHOTOS_PER_PAGE,
) -> list[int]:
    """Choose consecutive photo batches that balance page fill and page count."""
    if not entries:
        return []

    page_area = _photo_page_area(width, height)
    count = len(entries)
    scores = [float("-inf")] * (count + 1)
    page_totals = [count + 1] * (count + 1)
    choices = [0] * count
    scores[count] = 0
    page_totals[count] = 0

    for start in range(count - 1, -1, -1):
        for batch_size in range(1, min(max_photos, count - start) + 1):
            batch = entries[start:start + batch_size]
            placed, boxes = _photo_collage_layout(
                batch, width, height, exact_count=batch_size, max_photos=batch_size,
                minimum_photo_area=page_area * _MIN_PHOTO_AREA_FRACTION,
                allow_fallback=False,
            )
            if placed != batch_size:
                continue
            ratios = [_photo_aspect_ratio(item) for item, _ in batch]
            photo_areas = [
                _photo_area_in_box(ratio, box) for ratio, box in zip(ratios, boxes)
            ]
            if (batch_size > 1
                    and min(photo_areas) < page_area * _MIN_PHOTO_AREA_FRACTION):
                continue

            coverage = sum(photo_areas) / page_area
            page_score = coverage - _PHOTO_PAGE_COST
            if batch_size == 1 and coverage < _SINGLE_PHOTO_FILL_TARGET:
                page_score -= _SINGLE_PHOTO_FILL_TARGET - coverage
            total_score = page_score + scores[start + batch_size]
            total_pages = 1 + page_totals[start + batch_size]
            if (total_score > scores[start] + 1e-9
                    or (abs(total_score - scores[start]) <= 1e-9
                        and total_pages < page_totals[start])):
                scores[start] = total_score
                page_totals[start] = total_pages
                choices[start] = batch_size

    page_counts = []
    position = 0
    while position < count:
        batch_size = choices[position]
        if not batch_size:
            raise ValueError("Could not plan a print page for the remaining photos.")
        page_counts.append(batch_size)
        position += batch_size
    return page_counts


def _draw_photo_collage(
    canvas: Image.Image,
    entries: list[tuple[MediaItem, str]],
    style: PrintStyle,
    theme: str,
    bounds: Optional[tuple[int, int, int, int]] = None,
    exact_count: Optional[int] = None,
    max_photos: int = _MAX_PHOTOS_PER_PAGE,
    minimum_photo_area: Optional[float] = None,
    allow_fallback: bool = True,
    minimum_single_photo_area: Optional[float] = None,
) -> tuple[int, list[str]]:
    draw = ImageDraw.Draw(canvas, "RGBA")
    bounds = bounds or (0, 0, canvas.width, canvas.height)
    left, top, right, bottom = bounds
    count, boxes = _photo_collage_layout(
        entries, right - left, bottom - top, exact_count, max_photos,
        minimum_photo_area, allow_fallback, minimum_single_photo_area,
    )
    caption_remainders = []
    for (item, caption), box in zip(entries[:count], boxes):
        box = (box[0] + left, box[1] + top, box[2] + left, box[3] + top)
        image_size = (box[2] - box[0], box[3] - box[1])
        with _photo_image(item, image_size, style.paper) as photo:
            canvas.paste(photo, (box[0] + (image_size[0] - photo.width) // 2,
                                 box[1] + (image_size[1] - photo.height) // 2))
        if not caption:
            continue
        caption_size = max(11, min(24, min(image_size[0] // 35, image_size[1] // 6)))
        caption_font = _font(caption_size,
                             serif=theme in ("classic", "journal"))
        line_height = max(16, caption_size + 4)
        padding = max(5, canvas.width // 400)
        footer_h = min(max(line_height + padding * 2, image_size[1] // 8),
                       max(1, image_size[1] // 3))
        footer = (box[0], box[3] - footer_h, box[2], box[3])
        draw.rectangle(footer, fill=(*ImageColor.getrgb(style.panel), 220))
        lines = _wrap(draw, caption, caption_font, image_size[0] - padding * 2)
        visible_lines = max(1, (footer_h - padding) // line_height)
        visible = lines[:visible_lines]
        remainder = "\n".join(lines[visible_lines:])
        if remainder:
            visible[-1] = visible[-1].rstrip() + " …"
        y = footer[1] + max(padding, (footer_h - len(visible) * line_height) // 2)
        for line in visible:
            _draw_text(draw, (footer[0] + padding, y), line,
                       font=caption_font, fill=style.ink)
            y += line_height
        if remainder:
            caption_remainders.append(remainder)
    return count, caption_remainders


def _caption(item: MediaItem, content: dict) -> str:
    entry = photo_entry(content, item)
    return entry["caption"].strip()


def _draw_header(draw, canvas, style, text: str, subtext: str = "") -> int:
    margin = _page_margin(canvas.width)
    title_size = max(34, canvas.width // 38)
    title_font = _font(title_size, bold=True, serif=True)
    title_lines = _wrap(draw, text, title_font, canvas.width - margin * 2)
    y = margin
    for line in title_lines:
        _draw_text(draw, (margin, y), line, font=title_font, fill=style.ink)
        y += title_size + max(14, title_size // 5)
    if subtext:
        sub_font = _font(max(18, canvas.width // 85))
        for line in _wrap(draw, subtext, sub_font, canvas.width - margin * 2):
            _draw_text(draw, (margin, y), line, font=sub_font, fill=style.muted)
            y += max(28, canvas.width // 55)
    draw.line((margin, y + 18, canvas.width - margin, y + 18),
              fill=style.accent, width=max(3, canvas.width // 500))
    return y + 48


def _draw_story_page(canvas: Image.Image, day: DayGroup, title: str, description: str,
                     style: PrintStyle,
                     renderer: Optional[VersaTilesRenderer] = None, dpi: int = DPI,
                     favourite_items: Optional[list[tuple[MediaItem, str]]] = None,
                     theme: str = "classic",
                     exact_photo_count: Optional[int] = None,
                     show_map: bool = True) -> list[str]:
    draw = ImageDraw.Draw(canvas)
    date = "Date unknown" if day.is_unknown else day.date_obj.strftime("%A, %B %d, %Y")
    cursor_y = _draw_header(draw, canvas, style, title, date)
    margin = _page_margin(canvas.width)
    map_w = canvas.width // 3
    map_box = (canvas.width - margin - map_w, cursor_y + 12,
               canvas.width - margin, canvas.height - margin)
    if show_map:
        _draw_map(canvas, map_box, [day], style, renderer, dpi)
        text_w = map_box[0] - margin * 2
    else:
        text_w = canvas.width - margin * 2
    font_size = max(23, canvas.width // 68)
    body_font = _font(font_size)
    paragraphs = _wrap(draw, description, body_font, text_w)
    line_height = max(38, canvas.width // 48)
    text_top = cursor_y + 24
    text_bottom = canvas.height - margin
    text_height = text_bottom - text_top
    if paragraphs:
        compact_line_height = text_height // len(paragraphs)
        minimum_line_height = max(29, font_size + 6)
        if minimum_line_height <= compact_line_height < line_height:
            line_height = compact_line_height
    max_lines = max(1, text_height // line_height)
    page_lines, remaining = paragraphs[:max_lines], paragraphs[max_lines:]
    y = text_top
    for line in page_lines:
        if line:
            _draw_text(draw, (margin, y), line, font=body_font, fill=style.ink)
        y += line_height
    photo_top = y + max(24, canvas.width // 60)
    canvas.info["photos-used"] = 0
    canvas.info["caption-overflows"] = []
    photo_right = (map_box[0] - max(12, canvas.width // 100)
                   if show_map else canvas.width - margin)
    if favourite_items and photo_top < text_bottom - max(24, canvas.height // 10):
        used, overflows = _draw_photo_collage(
            canvas, favourite_items, style, theme,
            (margin, photo_top, photo_right, text_bottom), exact_photo_count,
            max_photos=3,
            minimum_photo_area=canvas.width * canvas.height * _MIN_PHOTO_AREA_FRACTION,
            allow_fallback=exact_photo_count is None,
            minimum_single_photo_area=(
                canvas.width * canvas.height * _MIN_PHOTO_AREA_FRACTION
            ),
        )
        canvas.info["photos-used"] = used
        canvas.info["caption-overflows"] = overflows
    return remaining


def _draw_photo_note_page(canvas: Image.Image, caption: str, style: PrintStyle) -> list[str]:
    draw = ImageDraw.Draw(canvas)
    margin = _page_margin(canvas.width)
    font = _font(max(20, canvas.width // 75))
    line_height = max(32, canvas.width // 48)
    lines = _wrap(draw, caption, font, canvas.width - margin * 2)
    max_lines = max(1, (canvas.height - margin * 2) // line_height)
    visible, remaining = lines[:max_lines], lines[max_lines:]
    y = margin
    for line in visible:
        _draw_text(draw, (margin, y), line, font=font, fill=style.ink)
        y += line_height
    return remaining


def _draw_title_page(canvas: Image.Image, title: str, subtitle: str, days: list[DayGroup],
                     style: PrintStyle,
                     renderer: Optional[VersaTilesRenderer] = None, dpi: int = DPI) -> None:
    draw = ImageDraw.Draw(canvas)
    margin = _page_margin(canvas.width)
    draw.rectangle((0, 0, canvas.width, canvas.height), fill=style.paper)
    title_font = _font(max(42, canvas.width // 34), bold=True, serif=True)
    title_lines = _wrap(draw, title, title_font, canvas.width - margin * 2)
    y = margin
    for line in title_lines:
        _draw_text(draw, (margin, y), line, font=title_font, fill=style.ink)
        y += max(72, canvas.width // 20)
    if subtitle:
        subtitle_font = _font(max(20, canvas.width // 85))
        subtitle_line_height = max(28, canvas.width // 55)
        for line in _wrap(draw, subtitle, subtitle_font, canvas.width - margin * 2):
            _draw_text(draw, (margin, y + 12), line, font=subtitle_font, fill=style.muted)
            y += subtitle_line_height
    map_top = max(y + 90, canvas.height // 3)
    _draw_map(canvas, (margin, map_top, canvas.width - margin, canvas.height - margin),
              days, style, renderer, dpi)


def _cover_canvas(size: tuple[int, int], item: Optional[MediaItem], title: str,
                  subtitle: str, style: PrintStyle, front: bool, selected_count: int,
                  safe_margin: int = 0) -> Image.Image:
    canvas = Image.new("RGB", size, style.paper)
    if item is not None:
        with _photo_image(item, size, style.paper) as photo:
            canvas.paste(photo)
    draw = ImageDraw.Draw(canvas, "RGBA")
    if front:
        veil_h = size[1] // 2
        draw.rectangle((0, size[1] - veil_h, size[0], size[1]), fill=(0, 0, 0, 142))
        y = size[1] - veil_h + size[1] // 12
        front_margin = max(size[0] // 14, safe_margin)
        title_size = max(38, size[0] // 16)
        available_h = size[1] - size[1] // 2 - size[1] // 5
        while title_size > 38:
            title_font = _font(title_size, True, True)
            lines = _wrap(draw, title, title_font, size[0] - front_margin * 2)
            if len(lines) * title_size * 1.2 <= available_h:
                break
            title_size = max(38, title_size - 10)
        title_font = _font(title_size, True, True)
        lines = _wrap(draw, title, title_font, size[0] - front_margin * 2)
        for line in lines:
            _draw_text(draw, (front_margin, y), line, font=title_font,
                       fill="#ffffff")
            y += int(title_size * 1.2)
        if subtitle:
            subtitle_font = _font(max(24, size[0] // 55))
            for line in _wrap(draw, subtitle, subtitle_font, size[0] - front_margin * 2):
                _draw_text(draw, (front_margin, y + 8), line,
                           font=subtitle_font, fill="#f3eee6")
                y += max(30, size[0] // 45)
        draw.rectangle((front_margin, size[1] - size[1] // 20,
                        size[0] // 3, size[1] - size[1] // 20 + max(5, size[0] // 500)),
                       fill=style.accent)
    else:
        draw.rectangle((0, 0, size[0], size[1]), fill=(0, 0, 0, 76))
        x, y = size[0] // 12, size[1] // 8
        draw.rounded_rectangle((x, y, size[0] - x, size[1] - y),
                               radius=size[0] // 40, fill=(255, 255, 255, 222))
        title_size = max(24, size[0] // 35)
        while title_size > 24:
            title_font = _font(title_size, True, True)
            title_lines = _wrap(draw, title, title_font, size[0] - x * 4)
            if len(title_lines) <= 3:
                break
            title_size = max(24, title_size - 10)
        title_font = _font(title_size, True, True)
        title_lines = _wrap(draw, title, title_font, size[0] - x * 4)
        title_y = y * 2
        for line in title_lines:
            _draw_text(draw, (x * 2, title_y), line, font=title_font, fill=style.ink)
            title_y += max(30, title_size + title_size // 5)
        note = f"{selected_count} favourite moments"
        _draw_text(draw, (x * 2, max(title_y, y * 2 + size[1] // 12)), note,
                   font=_font(max(20, size[0] // 65)), fill=style.muted)
        _draw_text(draw, (x * 2, size[1] - y * 2), "AlbumMaker",
                   font=_font(max(18, size[0] // 90)), fill=style.muted)
    return canvas


def _page_dimensions(dpi: int, points: tuple[float, float]) -> tuple[int, int]:
    return round(points[0] / 72 * dpi), round(points[1] / 72 * dpi)


def _save_jpeg(image: Image.Image, path: Path, dpi: int = DPI) -> None:
    image.save(path, "JPEG", quality=94, subsampling=0, optimize=True, dpi=(dpi, dpi),
               icc_profile=_SRGB_ICC)


def _write_image_pdf(path: Path, pages: list[tuple[Path, tuple[float, float]]]) -> None:
    page_ids = [3 + i * 3 for i in range(len(pages))]
    object_count = 2 + len(pages) * 3
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    offsets = [0] * (object_count + 1)
    temporary = path.with_name(path.name + ".tmp")

    def write_object(file, object_id: int, payload: bytes) -> None:
        offsets[object_id] = file.tell()
        file.write(f"{object_id} 0 obj\n".encode("ascii"))
        file.write(payload)
        file.write(b"\nendobj\n")

    try:
        with temporary.open("wb") as output:
            output.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
            write_object(output, 1, b"<< /Type /Catalog /Pages 2 0 R >>")
            write_object(
                output, 2,
                f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode("ascii"),
            )
            for index, (image_path, points) in enumerate(pages):
                page_id = page_ids[index]
                image_id, stream_id = page_id + 1, page_id + 2
                with Image.open(image_path) as image:
                    width, height = image.size
                write_object(
                    output,
                    page_id,
                    (
                        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {points[0]:g} {points[1]:g}] "
                        f"/Resources << /XObject << /Im0 {image_id} 0 R >> >> "
                        f"/Contents {stream_id} 0 R >>"
                    ).encode("ascii"),
                )
                offsets[image_id] = output.tell()
                output.write(f"{image_id} 0 obj\n".encode("ascii"))
                output.write(
                    f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} "
                    f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
                    f"/Length {image_path.stat().st_size} >>\nstream\n".encode("ascii")
                )
                with image_path.open("rb") as image_file:
                    while True:
                        chunk = image_file.read(1024 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                output.write(b"\nendstream\nendobj\n")
                content = f"q {points[0]:g} 0 0 {points[1]:g} 0 0 cm /Im0 Do Q".encode("ascii")
                write_object(
                    output,
                    stream_id,
                    f"<< /Length {len(content)} >>\nstream\n".encode("ascii")
                    + content + b"\nendstream",
                )
            xref_offset = output.tell()
            output.write(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
            for offset in offsets[1:]:
                output.write(f"{offset:010d} 00000 n \n".encode("ascii"))
            output.write(
                f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
                    "ascii"
                )
            )
        temporary.replace(path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _draw_blurb_wrap(path: Path, spine_pt: float, front_item: Optional[MediaItem],
                     back_item: Optional[MediaItem], title: str,
                     subtitle: str, style: PrintStyle, dpi: int,
                     favourite_count: int) -> None:
    if not math.isfinite(spine_pt) or spine_pt <= 0:
        raise ValueError("--blurb-spine-width-pt must be a positive number.")
    trim_w, trim_h = BLURB_TRIM_POINTS
    wrap_w = trim_w * 2 + spine_pt + BLURB_BLEED_POINTS * 2
    wrap_h = trim_h + BLURB_BLEED_POINTS * 2
    size = _page_dimensions(dpi, (wrap_w, wrap_h))
    cover = Image.new("RGB", size, style.paper)
    draw = ImageDraw.Draw(cover)
    bleed = round(BLURB_BLEED_POINTS / 72 * dpi)
    trim_pixels_w = round(trim_w / 72 * dpi)
    trim_pixels_h = round(trim_h / 72 * dpi)
    spine_pixels = round(spine_pt / 72 * dpi)
    back = _cover_canvas((trim_pixels_w, trim_pixels_h), back_item, title, subtitle,
                         style, False, favourite_count)
    front = _cover_canvas((trim_pixels_w, trim_pixels_h), front_item, title, subtitle,
                          style, True, favourite_count)
    cover.paste(back, (bleed, bleed))
    front_x = bleed + trim_pixels_w + spine_pixels
    cover.paste(front, (front_x, bleed))
    draw.rectangle((bleed + trim_pixels_w, bleed, front_x, bleed + trim_pixels_h),
                   fill=style.paper)
    spine_title = title[:48]
    if spine_pixels > 36:
        spine_font = _font(max(14, min(30, spine_pixels // 3)), True, True)
        layer = Image.new("RGBA", (trim_pixels_h, spine_pixels), (0, 0, 0, 0))
        layer_draw = ImageDraw.Draw(layer)
        text_height = layer_draw.textbbox((0, 0), spine_title, font=spine_font)[3]
        _draw_text(layer_draw,
                   (max(2, (trim_pixels_h - _measure(layer_draw, spine_title, spine_font)) // 2),
                    max(1, (spine_pixels - text_height) // 2)),
                   spine_title, font=spine_font, fill=style.ink)
        layer = layer.rotate(90, expand=True)
        cover.paste(layer, (bleed + trim_pixels_w, bleed), layer)
        layer.close()
    cover_path = path.with_suffix(".jpg")
    _save_jpeg(cover, cover_path, dpi)
    _write_image_pdf(path, [(cover_path, (wrap_w, wrap_h))])
    cover_path.unlink()
    back.close()
    front.close()
    cover.close()


def _draw_cover_wrap(path: Path, profile: AlbumFormat, spine_mm: float,
                     front_item: Optional[MediaItem], back_item: Optional[MediaItem],
                     title: str, subtitle: str, style: PrintStyle, dpi: int,
                     favourite_count: int) -> None:
    if profile.cover_mm is None:
        raise ValueError(f"{profile.label} has no cover dimensions.")
    cover_width_mm = profile.cover_mm[0] + spine_mm - profile.reference_spine_mm
    cover_height_mm = profile.cover_mm[1]
    bleed_x, bleed_y = profile.cover_bleed_mm
    inner_height_mm = cover_height_mm - bleed_y * 2
    panel_width_mm = (
        cover_width_mm - bleed_x * 2 - profile.cover_hinge_mm * 2 - spine_mm
    ) / 2
    panel_size = _page_dimensions(dpi, (
        panel_width_mm * 72 / 25.4, inner_height_mm * 72 / 25.4
    ))
    wrap_size_mm = (cover_width_mm, cover_height_mm)
    wrap_points = tuple(value * 72 / 25.4 for value in wrap_size_mm)
    cover = Image.new("RGB", _page_dimensions(dpi, wrap_points), style.paper)
    bleed_px = _page_dimensions(dpi, (
        bleed_x * 72 / 25.4, bleed_y * 72 / 25.4
    ))
    panel_px_w = panel_size[0]
    hinge_px = round(profile.cover_hinge_mm / 25.4 * dpi)
    spine_px = round(spine_mm / 25.4 * dpi)
    safe_margin = round(20 / 25.4 * dpi)
    back = _cover_canvas(
        panel_size, back_item, title, subtitle, style, False, favourite_count, safe_margin
    )
    front = _cover_canvas(
        panel_size, front_item, title, subtitle, style, True, favourite_count, safe_margin
    )
    cover.paste(back, (bleed_px[0], bleed_px[1]))
    front_x = bleed_px[0] + panel_px_w + hinge_px * 2 + spine_px
    cover.paste(front, (front_x, bleed_px[1]))
    if spine_mm > 12.7:
        spine_title = title[:48]
        spine_font = _font(max(14, min(30, spine_px // 3)), True, True)
        layer = Image.new("RGBA", (panel_size[1], spine_px), (0, 0, 0, 0))
        layer_draw = ImageDraw.Draw(layer)
        text_height = layer_draw.textbbox((0, 0), spine_title, font=spine_font)[3]
        _draw_text(
            layer_draw,
            (max(2, (panel_size[1] - _measure(layer_draw, spine_title, spine_font)) // 2),
             max(1, (spine_px - text_height) // 2)),
            spine_title, font=spine_font, fill=style.ink,
        )
        layer = layer.rotate(90, expand=True)
        cover.paste(layer, (bleed_px[0] + panel_px_w + hinge_px, bleed_px[1]), layer)
        layer.close()
    cover_path = path.with_suffix(".jpg")
    _save_jpeg(cover, cover_path, dpi)
    _write_image_pdf(path, [(cover_path, wrap_points)])
    back.close()
    front.close()
    cover.close()


def _minimum_supported_page_count(profile: AlbumFormat, page_count: int) -> int:
    page_count = max(page_count, profile.min_pages)
    remainder = (page_count - profile.min_pages) % profile.page_increment
    return page_count + (profile.page_increment - remainder) % profile.page_increment


def export_album(args) -> tuple[int, int]:
    input_dir = args.input.resolve()
    output_dir = args.output.resolve()
    default_formats = {
        "blurb": "10x8-landscape",
        "fotofabriek": "a4-portrait",
        "cewe": "large-portrait-hardcover",
    }
    format_key = args.album_format or default_formats[args.provider]
    profile = album_format(args.provider, format_key)
    if args.provider != "blurb" and args.blurb_spine_width_pt is not None:
        raise ValueError("--blurb-spine-width-pt can only be used with --provider blurb.")
    if args.blurb_spine_width_pt is not None and (
        not math.isfinite(args.blurb_spine_width_pt) or args.blurb_spine_width_pt <= 0
    ):
        raise ValueError("--blurb-spine-width-pt must be a positive number.")
    if not input_dir.is_dir():
        raise ValueError(f"Input folder not found: {input_dir}")
    if output_dir == input_dir or input_dir in output_dir.parents:
        raise ValueError("The output folder cannot be inside the photos folder.")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Output folder is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    content_path = resolve_content_path(args.content, input_dir)
    content = parse_content_file(content_path) if content_path.exists() else default_content()
    items = build_index(input_dir, args.tz_offset, dedupe=not args.no_dedupe,
                        live_photos=not args.no_live_photos, timezone_name=args.timezone)
    if not items:
        raise ValueError("No supported photos or videos found.")
    localize_items(items, args)
    date_range = resolve_date_range(args, _ParserProxy())
    if not args.no_date_check:
        apply_date_check(items, date_range)
    located = locate_items(items, args)
    days = group_by_day(items)
    describe_days(days, items, located, args)

    favourites = {
        item.rel: item for item in items
        if item.media_type == "image"
        and not photo_entry(content, item)["hidden"]
        and photo_entry(content, item)["favorite"]
    }
    if not favourites:
        raise ValueError("No visible favourite photos found. Mark photos as favourites, then export again.")
    ordered_favourites = [item for day in days for item in day.items if item.rel in favourites]

    selected_days = []
    for day in days:
        day_favourites = [item for item in day.items if item.rel in favourites]
        title, description = day_text(content, day.date_key)
        if day_favourites or description or title:
            selected_days.append(day)
    if not selected_days:
        raise ValueError("No days contain visible favourites or day descriptions.")

    style = STYLES[args.template]
    pages_dir = output_dir / "pages"
    covers_dir = output_dir / "covers"
    pages_dir.mkdir()
    covers_dir.mkdir()
    title, subtitle = trip_title(content), trip_subtitle(content)
    if profile.page_points is not None:
        pdf_points = profile.page_points
    elif profile.page_mm is not None:
        pdf_points = tuple(value * 72 / 25.4 for value in profile.page_mm)
    else:
        raise ValueError(f"{profile.label} has no interior page dimensions.")
    pdf_size = _page_dimensions(args.dpi, pdf_points)
    if profile.page_mm is None:
        image_size = _page_dimensions(
            args.dpi, (PAGE_IMAGE_INCHES[0] * 72, PAGE_IMAGE_INCHES[1] * 72)
        )
        layout_size = image_size
        inset = 0
    else:
        image_size = pdf_size
        safe_inset_mm = 20 + max(profile.interior_bleed_mm)
        inset = round(safe_inset_mm / 25.4 * args.dpi)
        layout_size = (pdf_size[0] - inset * 2, pdf_size[1] - inset * 2)
    image_pages: list[Path] = []
    pdf_pages: list[tuple[Path, tuple[float, float]]] = []

    def draw_page(canvas: Image.Image, drawer) -> None:
        if profile.page_mm is None:
            drawer(canvas, style)
            return
        content_image = Image.new("RGB", layout_size, style.paper)
        drawer(content_image, style)
        canvas.paste(content_image, (inset, inset))
        content_image.close()

    def save_page(drawer):
        page_number = len(image_pages) + 1
        path = pages_dir / f"page-{page_number:03d}.jpg"
        image = Image.new("RGB", image_size, style.paper)
        draw_page(image, drawer)
        _save_jpeg(image, path, args.dpi)
        image.close()
        image_pages.append(path)

        pdf_path = pages_dir / f".pdf-page-{page_number:03d}.jpg"
        pdf_image = Image.new("RGB", pdf_size, style.paper)
        draw_page(pdf_image, drawer)
        _save_jpeg(pdf_image, pdf_path, args.dpi)
        pdf_image.close()
        pdf_pages.append((pdf_path, pdf_points))

    def save_caption_notes(captions: list[str]) -> None:
        for remaining_caption in captions:
            while remaining_caption:
                carry = []
                note_captured = [False]

                def note_drawer(canvas, palette, text=remaining_caption):
                    lines = _draw_photo_note_page(canvas, text, palette)
                    if not note_captured[0]:
                        carry.extend(lines)
                        note_captured[0] = True

                save_page(note_drawer)
                if not carry:
                    break
                remaining_caption = "\n".join(carry)

    with VersaTilesRenderer() as map_renderer:
        def title_drawer(canvas, palette):
            _draw_title_page(canvas, title, subtitle, selected_days, palette,
                             map_renderer, args.dpi)

        save_page(title_drawer)

        def save_photo_pages(entries: list[tuple[MediaItem, str]]) -> None:
            position = 0
            for page_count in _plan_photo_page_counts(entries, *layout_size):
                page_entries = entries[position:position + page_count]
                caption_overflows = []
                overflow_captured = [False]
                minimum_photo_area = (
                    _photo_page_area(*layout_size) * _MIN_PHOTO_AREA_FRACTION
                )

                def collage_drawer(canvas, palette, drawing_entries=page_entries,
                                   selected_count=page_count,
                                   min_photo_area=minimum_photo_area):
                    _, overflows = _draw_photo_collage(
                        canvas, drawing_entries, palette, args.template,
                        exact_count=selected_count,
                        minimum_photo_area=min_photo_area,
                        allow_fallback=False,
                    )
                    if not overflow_captured[0]:
                        caption_overflows.extend(overflows)
                        overflow_captured[0] = True

                save_page(collage_drawer)
                save_caption_notes(caption_overflows)
                position += page_count

        real_days = [day for day in selected_days if not day.is_unknown]
        day_rank = {day.date_key: index for index, day in enumerate(real_days, 1)}
        pending_photo_entries: list[tuple[MediaItem, str]] = []
        for day in selected_days:
            day_favourites = [item for item in day.items if item.rel in favourites]
            day_entries = [(item, _caption(item, content)) for item in day_favourites]
            day_title, description = day_text(content, day.date_key)
            has_day_text = bool(day_title or description)
            if not day_title:
                day_title = "Unsorted" if day.is_unknown else f"Day {day_rank[day.date_key]}"
            story_photo_selection = [None]
            story_caption_overflows = []
            if has_day_text:
                save_photo_pages(pending_photo_entries)
                pending_photo_entries = []
                remaining = description
                section_start = len(image_pages) + 1
                while True:
                    current_page = len(image_pages) + 1

                    def story_drawer(canvas, palette, day=day, day_title=day_title,
                                     text=remaining, current_page=current_page,
                                     selection=story_photo_selection):
                        continuation_title = (
                            day_title if current_page == section_start else f"{day_title} · continued"
                        )
                        entries = day_entries if selection[0] is None else selection[0]
                        remaining_lines = _draw_story_page(
                            canvas, day, continuation_title, text, palette,
                            map_renderer, args.dpi,
                            entries if current_page == section_start else None,
                            args.template,
                            len(entries) if selection[0] is not None else None,
                            show_map=current_page == section_start,
                        )
                        canvas.info["remaining-lines"] = remaining_lines
                        if current_page == section_start:
                            if selection[0] is None:
                                used = canvas.info.get("photos-used", 0)
                                selection[0] = entries[:used]
                                story_caption_overflows.extend(
                                    canvas.info.get("caption-overflows", [])
                                )

                    temp_result = []

                    def measured_story(canvas, palette, drawer=story_drawer):
                        drawer(canvas, palette)
                        if not temp_result:
                            temp_result.extend(canvas.info.get("remaining-lines", []))

                    save_page(measured_story)
                    if not temp_result:
                        break
                    remaining = "\n".join(temp_result)

                save_caption_notes(story_caption_overflows)
                remaining_entries = day_entries[len(story_photo_selection[0] or []):]
            else:
                remaining_entries = day_entries
            pending_photo_entries.extend(remaining_entries)
        save_photo_pages(pending_photo_entries)

    designed_page_count = len(image_pages)
    required_page_count = _minimum_supported_page_count(profile, len(image_pages))
    while len(image_pages) < required_page_count:
        def notes_drawer(canvas, palette):
            draw = ImageDraw.Draw(canvas)
            margin = _page_margin(canvas.width)
            line_gap = max(48, canvas.height // 18)
            for y in range(margin, canvas.height - margin, line_gap):
                draw.line((margin, y, canvas.width - margin, y), fill=palette.map_land,
                          width=max(2, canvas.width // 1200))

        save_page(notes_drawer)

    trip_cover = trip_cover_item(days, content)
    if trip_cover is None or photo_entry(content, trip_cover)["hidden"]:
        trip_cover = ordered_favourites[0]
    back_cover = ordered_favourites[-1]
    cover_size = _page_dimensions(args.dpi, (PAGE_IMAGE_INCHES[0] * 72, PAGE_IMAGE_INCHES[1] * 72))
    front_path, back_path = covers_dir / "front.jpg", covers_dir / "back.jpg"
    front = _cover_canvas(cover_size, trip_cover, title, subtitle, style, True, len(favourites))
    back = _cover_canvas(cover_size, back_cover, title, subtitle, style, False, len(favourites))
    _save_jpeg(front, front_path, args.dpi)
    _save_jpeg(back, back_path, args.dpi)
    front.close()
    back.close()

    if profile.max_pages is not None and len(image_pages) > profile.max_pages:
        raise ValueError(
            f"{profile.label} supports at most {profile.max_pages} pages; "
            f"this album needs {len(image_pages)}."
        )
    interior_pdf_pages = pdf_pages
    service_prefix = args.provider
    provider_label = dict(PROVIDERS)[args.provider]
    interior_pdf = output_dir / f"{service_prefix}-interior.pdf"
    _write_image_pdf(interior_pdf, interior_pdf_pages)
    if args.provider == "blurb" and args.blurb_spine_width_pt is not None:
        if not math.isfinite(args.blurb_spine_width_pt) or args.blurb_spine_width_pt <= 0:
            raise ValueError("--blurb-spine-width-pt must be a positive number.")
        wrap_path = output_dir / "blurb-cover.pdf"
        _draw_blurb_wrap(wrap_path, args.blurb_spine_width_pt, trip_cover, back_cover,
                         title, subtitle, style, args.dpi, len(favourites))
    elif args.provider in ("fotofabriek", "cewe"):
        spine_mm = (
            fotofabriek_spine_width_mm(len(image_pages)) + profile.spine_adjustment_mm
            if args.provider == "fotofabriek"
            else cewe_spine_width_mm(profile, len(image_pages))
        )
        _draw_cover_wrap(
            output_dir / f"{args.provider}-cover.pdf", profile, spine_mm,
            trip_cover, back_cover, title, subtitle, style, args.dpi, len(favourites),
        )

    for path, _ in pdf_pages:
        path.unlink()
    page_count = len(image_pages)
    notes = [
        "AlbumMaker print album export",
        f"Trip: {title}",
        f"Theme: {args.template}",
        f"Visible favourite photos: {len(favourites)}",
        f"Pages: {page_count}",
        f"Lined notes pages added to meet {provider_label}'s page-count rules: "
        f"{page_count - designed_page_count}",
        f"Page image resolution: {args.dpi} DPI.",
        "Map tiles: VersaTiles colorful vector style; map data © OpenStreetMap contributors.",
        "Map tile rendering requires internet access; the rendered maps are included in these print pages.",
        "VersaTiles terms: https://versatiles.org/terms/ (public service; no uptime guarantee).",
        "pages/: high-resolution JPG interior pages.",
        f"{service_prefix}-interior.pdf: single-page PDF interior; "
        f"{pdf_points[0]:g} x {pdf_points[1]:g} pt per page.",
        "covers/front.jpg and covers/back.jpg: standalone cover artwork.",
        (f"Page images match the {profile.page_mm[0]} × {profile.page_mm[1]} mm CEWE/Fotofabriek page size."
         if profile.page_mm is not None else
         "Page images are generic 10 x 8 inch landscape pages for the vendor's editor."),
    ]
    if args.provider == "blurb" and args.blurb_spine_width_pt is None:
        notes.extend([
            "",
            "Blurb's cover spine width changes with the final page count. Get the exact spine width",
            "from Blurb's cover calculator for this page count, then rerun with",
            "  --blurb-spine-width-pt WIDTH",
            "to create blurb-cover.pdf. Do not upload a cover with a guessed spine width.",
        ])
    elif args.provider == "blurb":
        notes.extend([
            f"blurb-cover.pdf was generated using a spine width of {args.blurb_spine_width_pt:g} pt.",
            "Confirm this exact value matches the Blurb cover calculator for the page count above.",
        ])
    elif args.provider == "fotofabriek":
        spine_mm = fotofabriek_spine_width_mm(page_count) + profile.spine_adjustment_mm
        notes.extend([
            "Fotofabriek PDF uploader: upload fotofabriek-interior.pdf and fotofabriek-cover.pdf.",
            f"Selected {profile.cover_type} format: {profile.label}; {page_count} pages; "
            f"standard spine width {spine_mm} mm.",
            "The PDF page sizes, bleed, and base cover dimensions match the Fotofabriek PDF uploader.",
            "Interior text and photos are inset at least 20 mm from the trim edge.",
            "Confirm the same product, paper type, and page count in the uploader before ordering.",
        ])
    else:
        spine_mm = cewe_spine_width_mm(profile, page_count)
        notes.extend([
            "CEWE dimensions and spine widths come from CEWE Photobook Template Generator v0.1.24 (2020).",
            f"Selected CEWE format: {profile.label}; {page_count} pages; "
            f"template spine width {spine_mm:g} mm.",
            f"The archived CEWE template specifies page counts from {profile.min_pages} "
            f"to {profile.max_pages} in steps of {profile.page_increment}; the current CEWE catalog may differ.",
            "Paper and finish variants with different CEWE template profiles are not represented by this export.",
            "Direct PDF upload/import acceptance by CEWE has not been verified; confirm the current CEWE workflow before ordering.",
        ])
    notes.extend([
        "",
        "Smartphoto JPG/PNG editor guidance: https://www.smartphoto.be/en/faq",
        "Albelli photo book guidance: https://www.albelli.be/",
        "Blurb PDF guidance: https://support.blurb.com/",
        "Fotofabriek PDF uploader: https://www.fotofabriek.nl/faq/bestellen-via-pdf-uploader/",
        "CEWE photobook formats: https://www.cewe.be/nl/cewe-fotoboeken/",
    ])
    (output_dir / "EXPORT-INFO.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")
    return len(favourites), page_count


class _ParserProxy:
    def error(self, message):
        raise ValueError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Export a trip's visible favourite photos as themed print pages and vendor-specific PDFs."
    )
    parser.add_argument("--version", action="version", version=f"AlbumMaker {__version__}")
    parser.add_argument("-i", "--input", type=Path, required=True, help="Folder containing the trip's media.")
    parser.add_argument("-o", "--output", type=Path, default=Path("print-album"),
                        help="New or empty folder for the exported album (default: print-album).")
    add_content_arg(parser)
    parser.add_argument("--template", type=template_arg, default="cinema",
                        help=f"Print design theme ({', '.join(template_names())}; default: cinema).")
    parser.add_argument("--provider", choices=tuple(key for key, _ in PROVIDERS), default="blurb",
                        help="Print provider (default: blurb).")
    parser.add_argument("--album-format", default=None,
                        help="Service-specific book size (default: Blurb 10x8 landscape, Fotofabriek A4 portrait, or CEWE Large portrait hardcover).")
    parser.add_argument("--blurb-spine-width-pt", type=float, default=None,
                        help="Exact spine width from Blurb's cover calculator for this exported page count.")
    parser.add_argument("--dpi", type=int, default=DPI, help="Raster output resolution (default: 300 DPI).")
    parser.add_argument("--tz-offset", type=float, default=None, help="Fixed UTC offset for video timestamps.")
    add_timezone_arg(parser)
    parser.add_argument("--no-dedupe", action="store_true", help="Keep exact duplicate files.")
    parser.add_argument("--no-live-photos", action="store_true", help="Do not pair Live Photo clips.")
    add_date_check_args(parser)
    add_location_args(parser)
    return parser


def main(argv=None):
    setup_console_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.dpi < 150 or args.dpi > 600:
        parser.error("--dpi must be between 150 and 600.")
    if args.tz_offset is not None and args.timezone:
        parser.error("--tz-offset and --timezone cannot be used together.")
    try:
        favourites, pages = export_album(args)
    except (ContentFileError, Image.DecompressionBombError, OSError, ValueError) as exc:
        parser.exit(1, f"AlbumMaker print album: {exc}\n")
    print(f"-> exported {favourites} favourite photo(s) across {pages} pages to {args.output}")
    return 0


if __name__ == "__main__":
    main()
