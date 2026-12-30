# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Export a curated trip as print-oriented page images and PDFs."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import io
import math
import multiprocessing
import os
import re
import shutil
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass, field, replace
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from contextlib import ExitStack
from functools import lru_cache
from types import SimpleNamespace
from pathlib import Path
from typing import Optional

import segno
from PIL import Image, ImageCms, ImageColor, ImageDraw, ImageFont

from . import __version__
from .cli import add_content_arg, add_date_check_args, add_location_args, add_timezone_arg, resolve_date_range, tz_offset_hours
from .content import ContentFileError, default_content, day_text, parse_content_file, photo_entry, print_choices
from .content import resolve_content_path, trip_subtitle, trip_title
from .export_report import write_report
from .imaging import LANCZOS, open_upright
from .corrections import apply_corrections, apply_day_orders, report_corrections
from .locations import describe_days, localize_items, locate_items
from .model import DayGroup, MediaItem
from .print_layout import (
    END_LEFT_BONUS, HERO_DOMINANCE, HERO_KEEP_PAGE, HERO_KEEP_SPREAD, PANORAMA_RATIO,
    SPREAD_LEVELS, Fold, SpreadSpec, best_prefix_layout, crossable_flags, grid_layout,
    layout_photos, layout_with_highlight, plan_photo_units, spread_budget,
)
from .print_formats import (
    AlbumFormat,
    DEFAULT_FORMATS,
    PROVIDERS,
    SPREAD_CHOICES,
    album_format,
    BOOK_LINE,
    CHECK_LINE,
    MORE_LINE,
    PAGE_LINE,
    PHASE_LINE,
    SEARCH_LINE,
    COVER_LABELS,
    formats_for_provider,
    cewe_spine_width_mm,
    fotofabriek_profile_spine_width_mm,
)
from .render import trip_cover_item
from .routeinfo import format_route_info, sum_route_info
from .scan import apply_date_check, group_by_day
from .metadata import MetadataCache
from .places import PlaceCache
from .server import build_index
from .site_templates import template_arg, template_names
from .util import setup_console_output
from .versatiles import VersaTilesRenderer, map_aspect

DPI = 300
PAGE_IMAGE_INCHES = (10, 8)
ALBUMMAKER_URL = "https://pajotsetrapper.github.io/AlbumMaker/"
MAP_CREDIT = ("Map data © OpenStreetMap contributors · land cover ESA WorldCover 2021 "
              "(CC BY 4.0) · VersaTiles")
SPINE_TEXT_MIN_MM = 4.0    # narrower spines get no text: it would be too small to read
BACK_VEIL_EDGE = 165       # back cover: paper-coloured veil strength (0-255) at top/bottom ...
BACK_VEIL_MIDDLE = 75      # ... and in the middle, where the photo and the map show through
_MAX_PHOTOS_PER_PAGE = 6
_MIN_PHOTO_AREA_FRACTION = 0.08          # smallest photo on a photo page, of the page
_MIN_STORY_PHOTO_AREA_FRACTION = 0.045   # ... beside story text (relative to the page)
_MIN_STORY_SINGLE_AREA_FRACTION = 0.06
_MIN_STORY_PHOTO_COVERAGE = 0.45         # photos must fill this much of the space left
PHOTO_MARGIN_MM = 7        # paper around photos, beyond the bleed
PHOTO_GAP_MM = 3.5         # paper between photos
GUTTER_MM = 5              # extra paper on the binding side of photo pages
TEXT_SAFE_MM = 20          # print services' safe zone for text, beyond the bleed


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
            try:     # a scalable default font (Pillow 10.1+), so .size and the size asked for hold
                _FONT_CACHE[key] = ImageFont.load_default(size)
            except TypeError:
                _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


class _ScaledFont:
    """A colour-bitmap font (Apple Color Emoji, Noto Color Emoji) that only loads at a
    few fixed pixel sizes, used at another size: measured, and drawn, scaled."""

    def __init__(self, font, size: int):
        self.font = font
        self.scale = size / font.size
        self.size = size

    def getmetrics(self):
        ascent, descent = self.font.getmetrics()
        return round(ascent * self.scale), round(descent * self.scale)


# the pixel sizes the colour-bitmap emoji fonts have (Apple Color Emoji; Noto Color Emoji: 109)
_BITMAP_EMOJI_SIZES = (20, 32, 40, 48, 64, 96, 109, 160)


def _emoji_font(size: int):
    if size not in _EMOJI_FONT_CACHE:
        found = None
        if size > 0:
            names = []
            if os.name == "nt":
                names.append(r"C:\Windows\Fonts\seguiemj.ttf")
            elif sys.platform == "darwin":
                names.append("/System/Library/Fonts/Apple Color Emoji.ttc")
            names.extend([
                "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
                "/usr/share/fonts/truetype/noto/NotoEmoji-Regular.ttf",
            ])
            # a scalable font loads at any size; a bitmap one only at its own sizes: the
            # nearest one at least as big (scaled down when drawn), else the biggest
            bitmap_sizes = sorted(_BITMAP_EMOJI_SIZES, key=lambda s: (s < size, abs(s - size)))
            for name in names:
                for load_size in (size, *bitmap_sizes):
                    try:
                        font = ImageFont.truetype(name, load_size)
                    except OSError:
                        continue
                    found = font if load_size == size else _ScaledFont(font, size)
                    break
                if found is not None:
                    break
        _EMOJI_FONT_CACHE[size] = found
    return _EMOJI_FONT_CACHE[size]


# Fonts for scripts the Latin fonts above don't have (Chinese, Japanese, Korean, Thai,
# Indic, ...): a character the page's font has no glyph for is drawn in the first of
# these that has one. Missing files are skipped.
if os.name == "nt":
    _FALLBACK_FONT_FILES = ["C:\\Windows\\Fonts\\" + name for name in (
        "msyh.ttc", "YuGothM.ttc", "msgothic.ttc", "malgun.ttf", "LeelawUI.ttf",
        "Nirmala.ttc", "Nirmala.ttf", "seguisym.ttf", "arialuni.ttf")]
elif sys.platform == "darwin":
    _FALLBACK_FONT_FILES = [
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        "/System/Library/Fonts/ThonburiUI.ttc",
        "/System/Library/Fonts/Kohinoor.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Tamil Sangam MN.ttc",
    ]
else:
    _FALLBACK_FONT_FILES = []
_FALLBACK_FONT_FILES += [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
_GLYPH_CACHE: dict = {}         # (font file, character) -> whether the font has a glyph for it
_FALLBACK_CACHE: dict = {}      # (character, size) -> the fallback font that has it, or None
_FALLBACK_SIZE_CACHE: dict = {}  # (font file, size) -> that font, or None when it can't be loaded
# characters no font on this computer could draw (shown as boxes): for the export notes
MISSING_GLYPHS: set = set()
_NO_GLYPH = "\U0010fffd"      # a private-use character no font maps: shows the font's "missing" glyph


def _has_glyph(font, character: str) -> bool:
    path = getattr(font, "path", None)
    if path is None or character.isspace() or unicodedata.category(character)[0] in "CM":
        return True
    key = (path, getattr(font, "index", 0), character)
    known = _GLYPH_CACHE.get(key)
    if known is None:
        def shape(text):
            mask = font.getmask(text)
            return mask.size, bytes(mask)
        known = _GLYPH_CACHE[key] = shape(character) != shape(_NO_GLYPH)
    return known


def _fallback_font(character: str, size: int):
    key = (character, size)
    if key not in _FALLBACK_CACHE:
        found = None
        for name in _FALLBACK_FONT_FILES:
            font_key = (name, size)
            if font_key not in _FALLBACK_SIZE_CACHE:
                try:
                    _FALLBACK_SIZE_CACHE[font_key] = ImageFont.truetype(name, size)
                except OSError:
                    _FALLBACK_SIZE_CACHE[font_key] = None
            font = _FALLBACK_SIZE_CACHE[font_key]
            if font is not None and _has_glyph(font, character):
                found = font
                break
        _FALLBACK_CACHE[key] = found
    return _FALLBACK_CACHE[key]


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


# every character that can make _is_emoji_cluster true; text without one needs no splitting
_MAY_HOLD_EMOJI = re.compile("[" + "".join(
    [f"{chr(start)}-{chr(end)}" for start, end in _EMOJI_CODEPOINT_RANGES]
    + [chr(codepoint) for codepoint in sorted(_EMOJI_CODEPOINTS)]) + "\ufe0f\u20e3]")


def _cluster_font(cluster: str, font):
    """(font, is_emoji) to draw one character cluster with: the page's font, the
    emoji font, or a font for a script the page's font doesn't have."""
    if _is_emoji_cluster(cluster):
        emoji_font = _emoji_font(getattr(font, "size", 0))
        if emoji_font is not None:
            return emoji_font, True
    base = cluster[0]
    if base.isascii() or _has_glyph(font, base):
        return font, False
    fallback = _fallback_font(base, getattr(font, "size", 0)) if getattr(font, "size", 0) else None
    if fallback is None:
        MISSING_GLYPHS.add(base)
        return font, False
    return fallback, False


def _text_runs(text: str, font: ImageFont.ImageFont):
    if not _MAY_HOLD_EMOJI.search(text) and (
            text.isascii() or all(c.isascii() or _has_glyph(font, c) for c in text)):
        return [(text, font, False)] if text else []
    runs = []
    for cluster in _grapheme_clusters(text):
        run_font, is_emoji = _cluster_font(cluster, font)
        if runs and runs[-1][1] is run_font:
            runs[-1] = (runs[-1][0] + cluster, run_font, is_emoji)
        else:
            runs.append((cluster, run_font, is_emoji))
    return runs


def _run_length(draw: ImageDraw.ImageDraw, run: str, run_font) -> float:
    if isinstance(run_font, _ScaledFont):
        return draw.textlength(run, font=run_font.font) * run_font.scale
    return draw.textlength(run, font=run_font)


def _measure(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    return int(sum(_run_length(draw, run, run_font)
                   for run, run_font, _ in _text_runs(text, font)))


def _draw_scaled(draw: ImageDraw.ImageDraw, xy: tuple, run: str, run_font: _ScaledFont) -> None:
    """Colour emoji from a bitmap-only font: drawn at the font's own size, then scaled."""
    native = run_font.font
    ascent, descent = native.getmetrics()
    width = max(1, int(draw.textlength(run, font=native)) + 1)
    layer = Image.new("RGBA", (width, ascent + descent), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((0, 0), run, font=native, embedded_color=True)
    size = (max(1, round(layer.width * run_font.scale)), max(1, round(layer.height * run_font.scale)))
    scaled = layer.resize(size, LANCZOS)
    target = getattr(draw, "_image", None)
    if target is not None:
        target.paste(scaled, (round(xy[0]), round(xy[1])), scaled)
    layer.close()
    scaled.close()


def _draw_text(draw: ImageDraw.ImageDraw, xy: tuple, text: str,
               font: ImageFont.ImageFont, **kwargs) -> None:
    x, y = xy
    base_ascent = font.getmetrics()[0]
    for run, run_font, is_emoji in _text_runs(text, font):
        # another font (emoji, another script) sits on the same baseline
        y_offset = base_ascent - run_font.getmetrics()[0] if run_font is not font else 0
        if isinstance(run_font, _ScaledFont):
            _draw_scaled(draw, (x, y + y_offset), run, run_font)
        else:
            run_kwargs = dict(kwargs)
            if is_emoji:
                run_kwargs["embedded_color"] = True
            draw.text((x, y + y_offset), run, font=run_font, **run_kwargs)
        x += _run_length(draw, run, run_font)


def _split_long_word(draw: ImageDraw.ImageDraw, word: str, font: ImageFont.ImageFont,
                     width: int) -> list:
    """Break a word that is wider than the cell (a URL, say) into pieces that fit.
    Emoji and accented letters are never cut in half."""
    pieces, piece = [], ""
    for cluster in _grapheme_clusters(word):
        if piece and _measure(draw, piece + cluster, font) > width:
            pieces.append(piece)
            piece = cluster
        else:
            piece += cluster
    if piece:
        pieces.append(piece)
    return pieces


_WRAP_CACHE: dict = {}


def _wrap_marked(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont,
                 width: int) -> list:
    """Wrapped lines as (line, ends_paragraph) pairs."""
    # planning wraps the same story many times (one try per page arrangement)
    key = (text, font, width, draw.fontmode)
    cached = _WRAP_CACHE.get(key)
    if cached is not None:
        return list(cached)
    lines = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph.strip():
            lines.append(("", True))
            continue
        paragraph_lines = []
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if line and _measure(draw, candidate, font) > width:
                paragraph_lines.append(line)
                line = word
            else:
                line = candidate
            while _measure(draw, line, font) > width:
                pieces = _split_long_word(draw, line, font, width)
                if len(pieces) < 2:
                    break
                paragraph_lines.extend(pieces[:-1])
                line = pieces[-1]
        if line:
            paragraph_lines.append(line)
        lines.extend((text_line, False) for text_line in paragraph_lines)
        lines[-1] = (lines[-1][0], True)
    _WRAP_CACHE[key] = tuple(lines)
    return lines


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list:
    return [line for line, _end in _wrap_marked(draw, text, font, width)]


def _clip_lines(draw: ImageDraw.ImageDraw, lines: list, font, width: int, max_lines: int) -> list:
    """At most `max_lines` lines; when text had to be left out, the last line ends in "…"
    (shortened until it fits `width`), so a cut-off title never looks complete."""
    max_lines = max(0, max_lines)
    if len(lines) <= max_lines:
        return list(lines)
    if max_lines == 0:
        return []
    kept = list(lines[:max_lines])
    last = kept[-1].rstrip() + "…"
    while len(last) > 1 and _measure(draw, last, font) > width:
        last = last[:-2].rstrip() + "…"
    kept[-1] = last
    return kept


def _fit_contain(source: Image.Image, size: tuple[int, int], background: str) -> Image.Image:
    # an extreme panorama or tall strip can get a cell that rounds down to nothing: keep one pixel
    size = (max(1, size[0]), max(1, size[1]))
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


_ICC_TRANSFORMS: dict = {}      # (profile bytes, mode) -> transform to sRGB, or None if unusable
_ICC_LOCK = threading.Lock()
# photos whose colour profile could not be used (printed as if sRGB): for the export notes
BAD_COLOUR_PROFILES: set = set()


def _srgb_transform(profile: bytes, mode: str):
    """The transform from a photo's colour profile to sRGB, made once per profile: every
    photo from one camera or phone carries the same one. None when it can't be used."""
    key = (profile, mode)
    with _ICC_LOCK:
        if key in _ICC_TRANSFORMS:
            return _ICC_TRANSFORMS[key]
    try:
        transform = ImageCms.buildTransform(
            ImageCms.ImageCmsProfile(io.BytesIO(profile)), ImageCms.createProfile("sRGB"),
            mode, "RGB")
    except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
        transform = None
    with _ICC_LOCK:
        _ICC_TRANSFORMS[key] = transform
    return transform


def _photo_image(item: MediaItem, size: tuple[int, int], background: str) -> Image.Image:
    img, _ = open_upright(item.path, draft_to=max(size))
    try:
        profile = img.info.get("icc_profile")
        if isinstance(profile, bytes) and profile:
            transform = _srgb_transform(profile, img.mode)
            converted = None
            if transform is not None:
                try:
                    converted = ImageCms.applyTransform(img, transform)
                except (ImageCms.PyCMSError, OSError, ValueError) as exc:
                    transform = None
                    print(f"  ! {item.path.name}: {exc}", file=sys.stderr)
            if converted is None:
                # a damaged or unusual profile: print the photo as if it were sRGB rather
                # than stopping the whole export (the export notes say which photo)
                if item.path not in BAD_COLOUR_PROFILES:
                    BAD_COLOUR_PROFILES.add(item.path)
                    print(f"  ! The colour profile in {item.path.name} could not be used; "
                          f"its colours are printed as if it were sRGB.", file=sys.stderr)
            else:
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
        route = [(float(item.lat), float(item.lon)) for item in day.by_time
                 if item.has_gps and not item.dt_is_fallback]
        if len(route) >= 2 and not any(len(stretch) >= 2 for stretch in day.track):
            # Photo positions only stand in for a route when there is no GPS track.
            tracks.append(route)
        photos.extend((float(item.lat), float(item.lon)) for item in day.items if item.has_gps)
    return tracks, photos


def _draw_map(canvas: Image.Image, box: tuple, days: list[DayGroup], style: PrintStyle,
              renderer: Optional[VersaTilesRenderer] = None, dpi: int = DPI) -> None:
    draw = ImageDraw.Draw(canvas)
    left, top, right, bottom = box
    if right - left < 80 or bottom - top < 80:
        # a very long title pushed the map's box (nearly) off the page: leave the map out
        # rather than stopping the export
        return
    draw.rounded_rectangle(box, radius=max(8, (right - left) // 35), fill=style.panel)
    tracks, photo_points = _map_points(days)
    all_points = photo_points + [point for track in tracks for point in track]
    if not all_points:
        draw.text((left + 24, (top + bottom) // 2), "No location data for this map",
                  font=_font(max(18, (right - left) // 35, _min_text_px(8))), fill=style.muted)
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
    credit = MAP_CREDIT
    credit_font = _font(max(15, canvas.width // 150, _min_text_px(5.5)))
    pad = max(7, canvas.width // 300)
    credit_lines = _wrap(draw, credit, credit_font, max(40, inner_w - pad * 6))
    line_h = max(credit_font.size if hasattr(credit_font, "size") else 15, 15) + 3
    credit_w = max(_measure(draw, line, credit_font) for line in credit_lines)
    credit_h = line_h * len(credit_lines) - 3
    credit_box = (inner[0] + pad, inner[3] - credit_h - pad * 3,
                  inner[0] + credit_w + pad * 3, inner[3] - pad)
    draw.rounded_rectangle(credit_box, radius=max(4, pad), fill=style.panel)
    for index, line in enumerate(credit_lines):
        draw.text((credit_box[0] + pad, credit_box[1] + pad + index * line_h), line,
                  font=credit_font, fill=style.ink)

    info = format_route_info(sum_route_info(d.route_info for d in days))
    if info:        # --route-info: distance and climbing, top left (the credit is bottom left)
        info_font = _font(max(18, canvas.width // 110, _min_text_px(7)))
        text_w = _measure(draw, info, info_font)
        text_h = info_font.size if hasattr(info_font, "size") else 18
        info_box = (inner[0] + pad, inner[1] + pad,
                    inner[0] + text_w + pad * 4, inner[1] + text_h + pad * 3)
        draw.rounded_rectangle(info_box, radius=max(4, pad), fill=style.panel)
        draw.text((info_box[0] + pad * 1.5, info_box[1] + pad), info, font=info_font,
                  fill=style.ink)


@lru_cache(maxsize=None)
def _measured_aspect_ratio(path: str, size: int, mtime_ns: int) -> float:
    """Open a photo to measure it, once per file version (size and time are in the key,
    so a long-running process notices an edited file)."""
    image, _ = open_upright(Path(path), draft_to=1)
    try:
        return image.width / image.height
    finally:
        image.close()


def _photo_aspect_ratio(item: MediaItem) -> float:
    if item.width and item.height:
        return item.width / item.height
    stat = item.path.stat()     # the planner asks many times: open the photo only once
    return _measured_aspect_ratio(str(item.path), stat.st_size, stat.st_mtime_ns)


def _page_margin(width: int) -> int:
    return max(24, width // 40)


# The export's resolution. Text is sized as a share of the page width, which on a small
# book would be too small to read, so every kind of text also has a minimum in points;
# that needs the resolution the pages are drawn at. Set by export_album (and in each
# book-search worker process).
_TEXT_DPI = DPI


def _set_text_dpi(dpi: int) -> None:
    global _TEXT_DPI
    _TEXT_DPI = int(dpi)


def _min_text_px(points: float) -> int:
    return max(1, round(points * _TEXT_DPI / 72))


def _photo_page_area(width: int, height: int) -> int:
    return width * height


def _default_gap(width: int) -> int:
    return max(3, width // 250)


@dataclass(frozen=True)
class PageGeometry:
    """Where things may go on one printed page, in pixels.

    ``size`` is the whole page including bleed. Text stays ``text_inset``
    pixels from the page edge (the print service's safe zone); photos may use
    the larger area inside ``photo_inset`` because losing a few millimetres of
    a picture border to trimming is harmless. Photo pages also keep ``gutter``
    extra pixels clear on the binding side, and double pages are laid out on
    the two trimmed pages joined together.
    """

    size: tuple[int, int]
    text_inset: int = 0
    photo_inset: int = 0
    gap: int = 3
    bleed: int = 0
    gutter: int = 0

    @property
    def content_size(self) -> tuple[int, int]:
        return (self.size[0] - self.text_inset * 2, self.size[1] - self.text_inset * 2)

    @property
    def photo_margin(self) -> int:
        """Paper between the trim edge and the photos."""
        return self.photo_inset - self.bleed

    @property
    def photo_area_size(self) -> tuple[int, int]:
        """Photo area of a single page (excluding the binding-side extra)."""
        return (self.size[0] - self.photo_inset * 2 - self.gutter,
                self.size[1] - self.photo_inset * 2)

    def photo_origin(self, right_page: bool) -> tuple[int, int]:
        """Top-left of the photo area on a left or right page."""
        return (self.photo_inset + (self.gutter if right_page else 0), self.photo_inset)

    @property
    def trim_size(self) -> tuple[int, int]:
        return (self.size[0] - self.bleed * 2, self.size[1] - self.bleed * 2)

    @property
    def spread_area_size(self) -> tuple[int, int]:
        """Photo area of a double page: both trimmed pages joined."""
        trim_w, trim_h = self.trim_size
        return (trim_w * 2 - self.photo_margin * 2, trim_h - self.photo_margin * 2)

    @property
    def spread_fold_x(self) -> int:
        """The fold, in spread-area coordinates."""
        return self.trim_size[0] - self.photo_margin


def _mm_to_px(mm: float, dpi: int) -> int:
    return round(mm / 25.4 * dpi)


def _page_geometry(size: tuple[int, int], dpi: int, bleed_px: int,
                   text_inset_px: int) -> PageGeometry:
    return PageGeometry(
        size=size, text_inset=text_inset_px,
        photo_inset=bleed_px + _mm_to_px(PHOTO_MARGIN_MM, dpi),
        gap=max(3, _mm_to_px(PHOTO_GAP_MM, dpi)),
        bleed=bleed_px, gutter=_mm_to_px(GUTTER_MM, dpi),
    )


def _photo_collage_layout(
    entries: list[tuple[MediaItem, str]],
    width: int,
    height: int,
    exact_count: Optional[int] = None,
    max_photos: int = _MAX_PHOTOS_PER_PAGE,
    minimum_photo_area: Optional[float] = None,
    allow_fallback: bool = True,
    minimum_single_photo_area: Optional[float] = None,
    gap: Optional[int] = None,
    minimum_coverage: float = 0.0,
    strips: Optional[list[int]] = None,
) -> tuple[int, list[tuple[int, int, int, int]]]:
    """Choose aspect-preserving boxes that fill a width x height rectangle.

    ``strips`` reserves room under each photo for its caption; the returned
    boxes are whole cells (photo on top, caption strip below).
    """
    limit = min(len(entries), exact_count if exact_count is not None else max_photos)
    if limit <= 0:
        return 0, []
    gap = _default_gap(width) if gap is None else gap
    ratios = [_photo_aspect_ratio(item) for item, _ in entries[:limit]]
    min_area = (
        minimum_photo_area if minimum_photo_area is not None
        else 0 if exact_count is not None
        else width * height * _MIN_PHOTO_AREA_FRACTION
    )
    strips = list(strips[:limit]) if strips is not None else None
    if exact_count is not None:
        found = layout_photos(ratios, width, height, gap, min_area, strips=strips)
        if found is not None:
            return limit, list(found.boxes)
        if not allow_fallback:
            return 0, []
        return limit, list(grid_layout(limit, width, height))
    count, found = best_prefix_layout(
        ratios, width, height, gap, limit, min_area, minimum_single_photo_area,
        minimum_coverage, strips,
    )
    return (count, list(found.boxes)) if found is not None else (0, [])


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
    gap: Optional[int] = None,
    strips: Optional[list[int]] = None,
) -> list[int]:
    """Choose consecutive photo batches: full, varied pages with few singles."""
    if not entries:
        return []
    ratios = [_photo_aspect_ratio(item) for item, _ in entries]
    units = plan_photo_units(
        ratios, width, height, _default_gap(width) if gap is None else gap,
        width * height * _MIN_PHOTO_AREA_FRACTION, max_photos, strips=strips,
    )
    return [unit.size for unit in units]


_CAPTION_MAX_LINES = 5


def _caption_format(canvas_width: int, theme: str):
    """Font, line height and padding of photo captions (at least 7 pt in print)."""
    size = max(14, canvas_width // 100, _min_text_px(7))
    return (_font(size, serif=theme in ("classic", "journal")),
            size + max(4, size // 4), max(4, size // 4))


def _caption_strip(caption: str, canvas_width: int, theme: str) -> int:
    """Pixels reserved under a photo for its caption (0 without a caption).

    Room for up to five lines, sized for a typical photo on the page; text
    that still does not fit moves to a notes page.
    """
    return _caption_strip_at(caption, canvas_width, theme, _TEXT_DPI)


@lru_cache(maxsize=4096)
def _caption_strip_at(caption: str, canvas_width: int, theme: str, _dpi: int) -> int:
    if not caption:
        return 0
    font, line_height, padding = _caption_format(canvas_width, theme)
    lines = _wrap(_scratch_draw(4), caption, font, max(50, round(canvas_width * 0.22)))
    return padding + max(1, min(_CAPTION_MAX_LINES, len(lines))) * line_height


def _caption_strips(entries: list, canvas_width: int, theme: str) -> list[int]:
    return [_caption_strip(caption, canvas_width, theme) for _item, caption in entries]


def _split_cell(box: tuple[int, int, int, int], ratio: float):
    """Split a photo cell into the photo (top) and its caption strip (below)."""
    image_height = min(box[3] - box[1], max(1, round((box[2] - box[0]) / ratio)))
    return ((box[0], box[1], box[2], box[1] + image_height),
            (box[0], box[1] + image_height, box[2], box[3]))


_CAPTION_CACHE: dict = {}
_CAPTION_CACHE_LIMIT = 20000


def _caption_text(draw: ImageDraw.ImageDraw, caption: str, width: int, strip_height: int,
                  canvas_width: int, theme: str):
    """Caption lines that fit the strip, and the text that does not. The planner asks about
    the same caption at the same size many times, so the answer is remembered."""
    key = (caption, width, strip_height, canvas_width, theme, _TEXT_DPI)
    found = _CAPTION_CACHE.get(key)
    if found is None:
        if len(_CAPTION_CACHE) >= _CAPTION_CACHE_LIMIT:
            _CAPTION_CACHE.clear()
        found = _CAPTION_CACHE[key] = _caption_text_uncached(
            draw, caption, width, strip_height, canvas_width, theme)
    font, line_height, padding, visible, remainder = found
    return font, line_height, padding, list(visible), remainder


def _caption_text_uncached(draw: ImageDraw.ImageDraw, caption: str, width: int, strip_height: int,
                           canvas_width: int, theme: str):
    font, line_height, padding = _caption_format(canvas_width, theme)
    # A few pixels of tolerance: cell boxes are rounded to whole pixels.
    max_lines = max(0, (strip_height - padding + 3) // line_height)
    if max_lines == 0:
        return font, line_height, padding, [], caption
    marked = _wrap_marked(draw, caption, font, max(1, width))
    visible = [line for line, _end in marked[:max_lines]]
    # the rest keeps its own paragraphs; lines that were only wrapped are joined again
    remainder = ""
    for line, ends_paragraph in marked[max_lines:]:
        remainder += line + ("\n" if ends_paragraph else " ")
    remainder = remainder.strip()
    if remainder and visible:
        visible[-1] = visible[-1].rstrip() + " …"
    return font, line_height, padding, visible, remainder


def _caption_width(box: tuple[int, int, int, int],
                   fold: Optional[tuple[int, int]]) -> int:
    """Width for a caption: a photo that crosses the fold keeps its left part."""
    if fold is not None and box[0] < fold[0] < box[2]:
        return max(1, fold[0] - fold[1] - box[0])
    return box[2] - box[0]


def _caption_overflows(placements: list, canvas_width: int, theme: str,
                       fold: Optional[tuple[int, int]] = None) -> list[str]:
    """Caption text that does not fit under its photo (goes to a notes page)."""
    scratch = _scratch_draw(4)
    overflows = []
    for item, caption, box in placements:
        if not caption:
            continue
        _image, strip = _split_cell(box, _photo_aspect_ratio(item))
        remainder = _caption_text(scratch, caption, _caption_width(box, fold),
                                  strip[3] - strip[1], canvas_width, theme)[4]
        if remainder:
            overflows.append(remainder)
    return overflows


def _draw_photo_boxes(canvas: Image.Image, placements: list, style: PrintStyle,
                      theme: str, fold: Optional[tuple[int, int]] = None,
                      scale_width: Optional[int] = None) -> list[str]:
    """Draw photos with their captions under them; return text that did not fit.

    ``fold`` = (x, clear) keeps captions of fold-crossing photos left of the fold.
    """
    draw = ImageDraw.Draw(canvas)
    remainders = []
    for item, caption, box in placements:
        image_box, strip = _split_cell(box, _photo_aspect_ratio(item))
        image_size = (max(1, image_box[2] - image_box[0]), max(1, image_box[3] - image_box[1]))
        with _photo_image(item, image_size, style.paper) as photo:
            canvas.paste(photo, (image_box[0] + (image_size[0] - photo.width) // 2,
                                 image_box[1] + (image_size[1] - photo.height) // 2))
        if not caption:
            continue
        font, line_height, padding, lines, remainder = _caption_text(
            draw, caption, _caption_width(box, fold), strip[3] - strip[1],
            scale_width or canvas.width, theme)
        y = strip[1] + padding
        for line in lines:
            _draw_text(draw, (strip[0], y), line, font=font, fill=style.ink)
            y += line_height
        if remainder:
            remainders.append(remainder)
    return remainders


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
    gap: Optional[int] = None,
    minimum_coverage: float = 0.0,
) -> tuple[int, list[str]]:
    bounds = bounds or (0, 0, canvas.width, canvas.height)
    left, top, right, bottom = bounds
    count, boxes = _photo_collage_layout(
        entries, right - left, bottom - top, exact_count, max_photos,
        minimum_photo_area, allow_fallback, minimum_single_photo_area, gap,
        minimum_coverage, _caption_strips(entries, canvas.width, theme),
    )
    placements = [
        (item, caption, (box[0] + left, box[1] + top, box[2] + left, box[3] + top))
        for (item, caption), box in zip(entries[:count], boxes)
    ]
    return count, _draw_photo_boxes(canvas, placements, style, theme)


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
        sub_size = max(18, canvas.width // 85, _min_text_px(8))
        sub_font = _font(sub_size)
        for line in _wrap(draw, subtext, sub_font, canvas.width - margin * 2):
            _draw_text(draw, (margin, y), line, font=sub_font, fill=style.muted)
            y += max(28, canvas.width // 55, round(sub_size * 1.3))
    draw.line((margin, y + 18, canvas.width - margin, y + 18),
              fill=style.accent, width=max(3, canvas.width // 500))
    return y + 48


@dataclass
class StoryPlan:
    """Everything needed to draw one story page; produced without drawing."""

    size: tuple[int, int]
    day: DayGroup
    title: str
    date: str
    show_map: bool
    map_box: Optional[tuple[int, int, int, int]]   # None: no map on this page
    font_size: int
    line_height: int
    text_top: int
    lines: list[str]
    remaining: list[str]
    photos: list = field(default_factory=list)       # (item, caption, box)
    overflows: list = field(default_factory=list)    # caption text for notes pages
    layout: str = "side"                             # side | band | none
    score: float = 0.0
    alternatives: tuple = ()                         # (layout, score, lines, photos) per option
    remaining_text: str = ""                         # `remaining` as text, to wrap again at another width


def _scratch_draw(width: int) -> ImageDraw.ImageDraw:
    return ImageDraw.Draw(Image.new("RGB", (max(1, width), 4)))


def _fit_story_text(draw, description: str, size: tuple[int, int], text_w: int,
                    text_top: int, text_bottom: int):
    """Wrap the story and decide how much of it fits above ``text_bottom``."""
    width = size[0]
    font_size = max(23, width // 68, _min_text_px(9))
    marked = _wrap_marked(draw, description, _font(font_size), text_w)
    paragraphs = [line for line, _end in marked]
    line_height = max(38, width // 48, round(font_size * 1.35))
    text_height = max(1, text_bottom - text_top)
    if paragraphs:
        compact_line_height = text_height // len(paragraphs)
        minimum_line_height = max(29, font_size + 6)
        if minimum_line_height <= compact_line_height < line_height:
            line_height = compact_line_height
    max_lines = max(1, text_height // line_height)
    return font_size, line_height, paragraphs[:max_lines], paragraphs[max_lines:], len(paragraphs), \
        _unwrapped(marked[max_lines:])


def _unwrapped(marked: list) -> str:
    """Wrapped (line, ends_paragraph) pairs as text again: lines that were only wrapped are
    joined with a space, paragraphs stay paragraphs. So text that continues on another page
    is wrapped again for that page's own width, not kept at the width of this one."""
    text = ""
    for line, ends_paragraph in marked:
        text += line + ("\n" if ends_paragraph else " ")
    return text.strip()


def _plan_story_page(size: tuple[int, int], day: DayGroup, title: str, description: str,
                     style: PrintStyle,
                     favourite_items: Optional[list[tuple[MediaItem, str]]] = None,
                     theme: str = "classic",
                     exact_photo_count: Optional[int] = None,
                     show_map: bool = True,
                     gap: Optional[int] = None) -> StoryPlan:
    """Plan a story page by scoring three arrangements and keeping the best:
    the map beside the text, the map in a band at the bottom (the text then gets
    the full width), or no map. Text that is long keeps its map and still
    gets photos; a day without GPS data never gets an empty map panel."""
    width, height = size
    draw = _scratch_draw(width)
    date = "Date unknown" if day.is_unknown else day.date_obj.strftime("%A, %B %d, %Y")
    cursor_y = _draw_header(draw, SimpleNamespace(width=width), style, title, date)
    margin = _page_margin(width)
    text_top = cursor_y + 24
    bottom = height - margin
    gap_x, gap_y = max(12, width // 100), max(24, width // 60)
    page_area = width * height
    content_area = max(1, width * (height - cursor_y))
    tracks, photo_points = _map_points([day])
    aspect = map_aspect(tracks, photo_points) if show_map else None
    strips = _caption_strips(favourite_items, width, theme) if favourite_items else None

    def candidate(layout: str, map_box, text_w: int, text_bottom: int, photo_left: int,
                  photo_right: int, photo_bottom: int) -> StoryPlan:
        font_size, line_height, lines, remaining, total, remaining_text = _fit_story_text(
            draw, description, size, text_w, text_top, text_bottom)
        plan = StoryPlan(size, day, title, date, show_map, map_box, font_size,
                         line_height, text_top, lines, remaining, layout=layout,
                         remaining_text=remaining_text)
        text_end = text_top + len(lines) * line_height
        photo_top = text_end + gap_y
        covered = len(lines) * line_height * text_w
        photo_area = 0
        if favourite_items and photo_top < photo_bottom - max(24, height // 10):
            count, boxes = _photo_collage_layout(
                favourite_items, photo_right - photo_left, photo_bottom - photo_top,
                exact_photo_count, max_photos=3,
                minimum_photo_area=page_area * _MIN_STORY_PHOTO_AREA_FRACTION,
                allow_fallback=exact_photo_count is None,
                minimum_single_photo_area=page_area * _MIN_STORY_SINGLE_AREA_FRACTION,
                gap=gap, minimum_coverage=_MIN_STORY_PHOTO_COVERAGE,
                strips=strips,
            )
            plan.photos = [
                (item, caption, (box[0] + photo_left, box[1] + photo_top,
                                 box[2] + photo_left, box[3] + photo_top))
                for (item, caption), box in zip(favourite_items[:count], boxes)
            ]
            plan.overflows = _caption_overflows(plan.photos, width, theme)
            for item, _caption_text, box in plan.photos:
                photo_area += _photo_area_in_box(
                    _photo_aspect_ratio(item), _split_cell(box, _photo_aspect_ratio(item))[0])
                covered += (box[2] - box[0]) * (box[3] - box[1])
        score = (len(lines) / total if total else 1.0) - (0.5 if remaining else 0.0)
        score += 2.0 * min(photo_area / page_area, 0.30)
        if map_box is not None:
            map_w, map_h = map_box[2] - map_box[0], map_box[3] - map_box[1]
            box_aspect = map_w / max(1, map_h)
            score += 0.35 + 0.25 * min(box_aspect / aspect, aspect / box_aspect)
            covered += map_w * map_h
        score -= 0.6 * max(0.0, 1.0 - covered / content_area)
        plan.score = score
        return plan

    full_w = width - margin * 2
    candidates = [candidate("none", None, full_w, bottom, margin, width - margin, bottom)]
    if aspect is not None:
        map_w = width // 3
        side_box = (width - margin - map_w, cursor_y + 12, width - margin, bottom)
        candidates.append(candidate(
            "side", side_box, side_box[0] - margin * 2, bottom, margin,
            side_box[0] - gap_x, bottom))
        for fraction in (0.40, 0.31, 0.23):
            band_h = round(height * fraction)
            band_w = round(max(width * 0.25, min(width * 0.45, band_h * aspect)))
            band_box = (width - margin - band_w, bottom - band_h, width - margin, bottom)
            candidates.append(candidate(
                "band", band_box, full_w, band_box[1] - gap_y, margin,
                band_box[0] - gap_x, bottom))
    order = {"side": 0, "band": 1, "none": 2}   # prefer the classic look on a tie
    best = max(candidates, key=lambda plan: (round(plan.score, 6), -order[plan.layout]))
    best.alternatives = tuple((plan.layout, round(plan.score, 3), len(plan.lines), len(plan.photos))
                              for plan in candidates)
    return best


def _render_story_page(canvas: Image.Image, plan: StoryPlan, style: PrintStyle,
                       renderer: Optional[VersaTilesRenderer] = None, dpi: int = DPI,
                       theme: str = "classic") -> None:
    draw = ImageDraw.Draw(canvas)
    _draw_header(draw, canvas, style, plan.title, plan.date)
    margin = _page_margin(canvas.width)
    if plan.map_box is not None:
        _draw_map(canvas, plan.map_box, [plan.day], style, renderer, dpi)
    body_font = _font(plan.font_size)
    y = plan.text_top
    for line in plan.lines:
        if line:
            _draw_text(draw, (margin, y), line, font=body_font, fill=style.ink)
        y += plan.line_height
    _draw_photo_boxes(canvas, plan.photos, style, theme)


def _draw_story_page(canvas: Image.Image, day: DayGroup, title: str, description: str,
                     style: PrintStyle,
                     renderer: Optional[VersaTilesRenderer] = None, dpi: int = DPI,
                     favourite_items: Optional[list[tuple[MediaItem, str]]] = None,
                     theme: str = "classic",
                     exact_photo_count: Optional[int] = None,
                     show_map: bool = True) -> list[str]:
    plan = _plan_story_page(canvas.size, day, title, description, style,
                            favourite_items, theme, exact_photo_count, show_map)
    _render_story_page(canvas, plan, style, renderer, dpi, theme)
    canvas.info["photos-used"] = len(plan.photos)
    canvas.info["caption-overflows"] = plan.overflows
    return plan.remaining


def _note_layout(draw: ImageDraw.ImageDraw, size: tuple[int, int], caption: str):
    margin = _page_margin(size[0])
    font_size = max(20, size[0] // 75, _min_text_px(9))
    font = _font(font_size)
    line_height = max(32, size[0] // 48, round(font_size * 1.35))
    lines = _wrap(draw, caption, font, size[0] - margin * 2)
    max_lines = max(1, (size[1] - margin * 2) // line_height)
    return font, margin, line_height, lines[:max_lines], lines[max_lines:]


def _plan_note_pages(caption: str, size: tuple[int, int]) -> list[str]:
    """Split text that did not fit under its photo over text-only pages."""
    draw = _scratch_draw(size[0])
    pages = []
    while caption:
        pages.append(caption)
        caption = "\n".join(_note_layout(draw, size, caption)[4])
    return pages


def _draw_photo_note_page(canvas: Image.Image, caption: str, style: PrintStyle) -> list[str]:
    draw = ImageDraw.Draw(canvas)
    font, margin, line_height, visible, remaining = _note_layout(draw, canvas.size, caption)
    y = margin
    for line in visible:
        _draw_text(draw, (margin, y), line, font=font, fill=style.ink)
        y += line_height
    return remaining


def _draw_lined_page(canvas: Image.Image, style: PrintStyle) -> None:
    draw = ImageDraw.Draw(canvas)
    margin = _page_margin(canvas.width)
    line_gap = max(48, canvas.height // 18)
    for y in range(margin, canvas.height - margin, line_gap):
        draw.line((margin, y, canvas.width - margin, y), fill=style.map_land,
                  width=max(2, canvas.width // 1200))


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
        subtitle_size = max(20, canvas.width // 85, _min_text_px(9))
        subtitle_font = _font(subtitle_size)
        subtitle_line_height = max(28, canvas.width // 55, round(subtitle_size * 1.3))
        for line in _wrap(draw, subtitle, subtitle_font, canvas.width - margin * 2):
            _draw_text(draw, (margin, y + 12), line, font=subtitle_font, fill=style.muted)
            y += subtitle_line_height
    map_top = y + max(48, canvas.height // 14)
    _draw_map(canvas, (margin, map_top, canvas.width - margin, canvas.height - margin),
              days, style, renderer, dpi)


def _readable_on(background: str, style: PrintStyle) -> str:
    """Text colour that stays readable on a theme colour (light or dark)."""
    red, green, blue = ImageColor.getrgb(background)[:3]
    return "#f5f0e7" if 0.299 * red + 0.587 * green + 0.114 * blue < 128 else style.ink


def _pt_to_px(points: float, dpi: int) -> int:
    return max(1, round(points * dpi / 72))


def _trip_year(days: list[DayGroup]) -> str:
    """'2024', or '2023–2024' for a trip that spans New Year; '' without dates."""
    years = sorted({day.date_obj.year for day in days
                    if day.date_obj is not None and not day.is_unknown})
    if not years:
        return ""
    return str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"


def _qr_image(url: str, size_px: int) -> Image.Image:
    """Black-on-white QR code with its quiet zone, as sharp as the pixels allow."""
    matrix = segno.make(url, error="m", micro=False).matrix
    border = 4
    total = len(matrix) + border * 2
    modules = Image.new("L", (total, total), 255)
    modules.putdata([
        0 if border <= x < total - border and border <= y < total - border
        and matrix[y - border][x - border] else 255
        for y in range(total) for x in range(total)
    ])
    side = total * max(1, size_px // total)
    code = modules.resize((side, side), Image.NEAREST).convert("RGB")
    modules.close()
    return code


def _has_map_data(days: Optional[list[DayGroup]]) -> bool:
    if not days:
        return False
    tracks, photo_points = _map_points(days)
    return bool(tracks or photo_points)


def _draw_back_cover(canvas: Image.Image, title: str, style: PrintStyle,
                     map_days: Optional[list[DayGroup]],
                     renderer: Optional[VersaTilesRenderer], dpi: int,
                     safe_margin: int) -> None:
    width, height = canvas.size
    margin_x = max(width // 14, safe_margin)
    margin_y = max(height // 14, _mm_to_px(10, dpi))
    text_colour = _readable_on(style.paper, style)

    # A light veil in the theme's paper colour: strongest where text sits (top and
    # bottom), weakest in the middle so the photo still shows around the map.
    column = Image.new("L", (1, height))
    column.putdata([
        round(BACK_VEIL_EDGE + (BACK_VEIL_MIDDLE - BACK_VEIL_EDGE)
              * math.sin(math.pi * y / max(1, height - 1)) ** 2)
        for y in range(height)
    ])
    mask = column.resize((width, height))
    canvas.paste(Image.new("RGB", canvas.size, style.paper), (0, 0), mask)
    column.close()
    mask.close()
    draw = ImageDraw.Draw(canvas)

    title_size = _pt_to_px(22, dpi)
    while True:
        title_font = _font(title_size, True, True)
        title_lines = _wrap(draw, title, title_font, width - margin_x * 2)
        if len(title_lines) <= 2 or title_size <= _pt_to_px(14, dpi):
            break
        title_size = max(_pt_to_px(14, dpi), title_size - _pt_to_px(1, dpi))
    line_height = int(title_size * 1.2)
    title_lines = _clip_lines(draw, title_lines, title_font, width - margin_x * 2, 3)
    y = margin_y
    for line in title_lines:
        _draw_text(draw, (margin_x, y), line, font=title_font, fill=text_colour)
        y += line_height
    title_bottom = y

    # Footer card: QR code to the AlbumMaker website next to a short credit.
    qr_side = max(_mm_to_px(25, dpi), min(width // 9, _mm_to_px(34, dpi)))
    pad = max(10, qr_side // 8)
    card = (margin_x, height - margin_y - qr_side - pad * 2, width - margin_x, height - margin_y)
    draw.rounded_rectangle(card, radius=pad, fill=style.panel)
    with _qr_image(ALBUMMAKER_URL, qr_side) as code:
        canvas.paste(code, (card[0] + pad, card[1] + pad))
    card_text = _readable_on(style.panel, style)
    text_x = card[0] + pad * 2 + qr_side
    text_w = max(50, card[2] - pad - text_x)
    name_font = _font(_pt_to_px(16, dpi), True, True)
    body_font = _font(_pt_to_px(10, dpi))
    url_font = _font(_pt_to_px(10, dpi), True)
    body_lines = _wrap(draw, "Scan the code to make a photo album like this from your own trip photos.",
                       body_font, text_w)
    url_text = ALBUMMAKER_URL.removeprefix("https://").rstrip("/")
    name_h, body_h = int(name_font.size * 1.4), int(body_font.size * 1.4)
    block_h = name_h + len(body_lines) * body_h + int(url_font.size * 1.4)
    text_y = card[1] + (card[3] - card[1] - block_h) // 2
    _draw_text(draw, (text_x, text_y), "Made with AlbumMaker", font=name_font, fill=card_text)
    text_y += name_h
    for line in body_lines:
        _draw_text(draw, (text_x, text_y), line, font=body_font, fill=card_text)
        text_y += body_h
    _draw_text(draw, (text_x, text_y), url_text, font=url_font, fill=style.accent)

    # The trip map fills the space between the title and the footer card.
    gap = _mm_to_px(6, dpi)
    map_box = (margin_x, title_bottom + gap, width - margin_x, card[1] - gap)
    if (renderer is not None and _has_map_data(map_days)
            and map_box[3] - map_box[1] >= height * 0.2):
        _draw_map(canvas, map_box, map_days, style, renderer, dpi)


def _cover_canvas(size: tuple[int, int], item: Optional[MediaItem], title: str,
                  subtitle: str, style: PrintStyle, front: bool,
                  safe_margin: int = 0, *, dpi: int = DPI,
                  map_days: Optional[list[DayGroup]] = None,
                  renderer: Optional[VersaTilesRenderer] = None) -> Image.Image:
    canvas = Image.new("RGB", size, style.paper)
    if item is not None:
        with _photo_image(item, size, style.paper) as photo:
            canvas.paste(photo)
    if not front:
        _draw_back_cover(canvas, title, style, map_days, renderer, dpi, safe_margin)
        return canvas
    draw = ImageDraw.Draw(canvas, "RGBA")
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
    text_w = size[0] - front_margin * 2
    # the text stays above the bottom edge and its safe zone: what does not fit is cut, with "…"
    text_bottom = size[1] - max(safe_margin, size[1] // 20)
    title_line_h = int(title_size * 1.2)
    lines = _clip_lines(draw, _wrap(draw, title, title_font, text_w), title_font, text_w,
                        max(1, (text_bottom - y) // max(1, title_line_h)))
    for line in lines:
        _draw_text(draw, (front_margin, y), line, font=title_font,
                   fill="#ffffff")
        y += title_line_h
    if subtitle:
        subtitle_size = max(24, size[0] // 55)
        subtitle_font = _font(subtitle_size)
        subtitle_line_h = max(30, size[0] // 45)
        room = (text_bottom - y - 8 - subtitle_size) // subtitle_line_h + 1
        for line in _clip_lines(draw, _wrap(draw, subtitle, subtitle_font, text_w), subtitle_font,
                                text_w, room):
            _draw_text(draw, (front_margin, y + 8), line,
                       font=subtitle_font, fill="#f3eee6")
            y += subtitle_line_h
    return canvas


def _page_dimensions(dpi: int, points: tuple[float, float]) -> tuple[int, int]:
    return round(points[0] / 72 * dpi), round(points[1] / 72 * dpi)


def _save_jpeg(image: Image.Image, path: Path, dpi: int = DPI) -> None:
    image.save(path, "JPEG", quality=94, subsampling=0, optimize=True, dpi=(dpi, dpi),
               icc_profile=_SRGB_ICC)


def _pdf_text(value: str) -> bytes:
    """A PDF text string: plain ASCII in parentheses, otherwise UTF-16BE in hex."""
    if all(32 <= ord(character) < 127 for character in value):
        escaped = value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        return f"({escaped})".encode("ascii")
    return b"<" + b"\xfe\xff".hex().encode("ascii") + value.encode("utf-16-be").hex().encode("ascii") + b">"


def _pdf_date() -> str:
    """Creation date; honours SOURCE_DATE_EPOCH so builds can be reproducible."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH", "")
    moment = (datetime.fromtimestamp(int(epoch), timezone.utc) if epoch.isdigit()
              else datetime.now(timezone.utc))
    return moment.strftime("D:%Y%m%d%H%M%SZ")


def _write_image_pdf(path: Path, pages: list[tuple[Path, tuple[float, float]]],
                     title: str = "", bleed_pt: float = 0.0) -> None:
    """Write one image per page. ``bleed_pt`` > 0 marks the trim and bleed boxes
    (the page size includes that much bleed on every side)."""
    page_ids = [3 + i * 3 for i in range(len(pages))]
    info_id = 3 + len(pages) * 3
    object_count = info_id
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    offsets = [0] * (object_count + 1)
    temporary = path.with_name(path.name + "." + "tmp")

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
                boxes = ""
                if bleed_pt > 0 and points[0] > bleed_pt * 2 and points[1] > bleed_pt * 2:
                    boxes = (
                        f"/BleedBox [0 0 {points[0]:g} {points[1]:g}] "
                        f"/TrimBox [{bleed_pt:g} {bleed_pt:g} "
                        f"{points[0] - bleed_pt:g} {points[1] - bleed_pt:g}] "
                    )
                write_object(
                    output,
                    page_id,
                    (
                        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {points[0]:g} {points[1]:g}] "
                        f"{boxes}"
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
            info = [b"<< /Producer " + _pdf_text(f"AlbumMaker {__version__}"),
                    b" /Creator " + _pdf_text("AlbumMaker"),
                    b" /CreationDate " + _pdf_text(_pdf_date())]
            if title:
                info.append(b" /Title " + _pdf_text(title))
            write_object(output, info_id, b"".join(info) + b" >>")
            xref_offset = output.tell()
            output.write(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
            for offset in offsets[1:]:
                output.write(f"{offset:010d} 00000 n \n".encode("ascii"))
            output.write(
                f"trailer\n<< /Size {len(offsets)} /Root 1 0 R /Info {info_id} 0 R >>\n"
                f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
            )
        temporary.replace(path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _draw_spine(cover: Image.Image, x: int, y: int, spine_px: int, length_px: int,
                title: str, year: str, style: PrintStyle, dpi: int) -> str:
    """Write "year · title" down the spine (reading top to bottom, as on a book
    lying face up). Returns the text drawn (shortened if needed), or "" when the
    spine is too narrow for readable text."""
    if spine_px < _mm_to_px(SPINE_TEXT_MIN_MM, dpi):
        return ""
    layer = Image.new("RGBA", (length_px, spine_px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    available = length_px - 2 * _mm_to_px(12, dpi)    # keep clear of the head and tail
    lead = f"{year}  ·  " if year else ""
    size = max(14, round(spine_px * 0.5))
    shown = title.strip()
    while True:
        font = _font(size, True, True)
        if _measure(draw, lead + shown, font) <= available:
            break
        if size > 14:
            size -= 2
        elif len(shown) > 1:
            shown = shown[:-1].rstrip()
        else:
            break
    if shown != title.strip():
        shown = shown.rstrip() + "…"
        while len(shown) > 2 and _measure(draw, lead + shown, font) > available:
            shown = shown[:-2].rstrip() + "…"
    lead_w = _measure(draw, lead, font)
    text_x = max(0, (length_px - lead_w - _measure(draw, shown, font)) // 2)
    ascent, descent = font.getmetrics()
    text_y = max(0, (spine_px - ascent - descent) // 2)
    if lead:
        _draw_text(draw, (text_x, text_y), lead, font=font, fill=style.accent)
    _draw_text(draw, (text_x + lead_w, text_y), shown, font=font,
               fill=_readable_on(style.paper, style))
    rotated = layer.rotate(-90, expand=True)
    cover.paste(rotated, (x, y), rotated)
    layer.close()
    rotated.close()
    return (f"{year} · " if year else "") + shown


def _draw_cover_wrap(path: Path, profile: AlbumFormat, spine_mm: float,
                     front_item: Optional[MediaItem], back_item: Optional[MediaItem],
                     title: str, subtitle: str, style: PrintStyle, dpi: int,
                     year: str = "", map_days: Optional[list[DayGroup]] = None,
                     renderer: Optional[VersaTilesRenderer] = None) -> str:
    """Draw the wrap-around cover. Returns the text written on the spine ("" if none)."""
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
        panel_size, back_item, title, subtitle, style, False, safe_margin,
        dpi=dpi, map_days=map_days, renderer=renderer,
    )
    front = _cover_canvas(
        panel_size, front_item, title, subtitle, style, True, safe_margin, dpi=dpi
    )
    cover.paste(back, (bleed_px[0], bleed_px[1]))
    front_x = bleed_px[0] + panel_px_w + hinge_px * 2 + spine_px
    cover.paste(front, (front_x, bleed_px[1]))
    spine_text = _draw_spine(cover, bleed_px[0] + panel_px_w + hinge_px, bleed_px[1], spine_px,
                             panel_size[1], title, year, style, dpi)
    cover_path = path.with_suffix(".jpg")
    _save_jpeg(cover, cover_path, dpi)
    _write_image_pdf(path, [(cover_path, wrap_points)], title)
    back.close()
    front.close()
    cover.close()
    return spine_text


def _minimum_supported_page_count(profile: AlbumFormat, page_count: int) -> int:
    page_count = max(page_count, profile.min_pages)
    remainder = (page_count - profile.min_pages) % profile.page_increment
    return page_count + (profile.page_increment - remainder) % profile.page_increment


# SPREAD_CHOICES comes from print_formats


def _spread_level(value) -> str:
    """Normalise the panorama-spread setting (older callers pass True/False)."""
    if value is None or value is True:
        return "some"
    if value is False:
        return "off"
    return value if value in SPREAD_CHOICES else "some"


@dataclass
class SpreadPlan:
    """Photos laid out across both pages of a double page (spread-area pixels)."""

    photos: list = field(default_factory=list)   # (item, caption, box)


@dataclass
class PagePlan:
    """One page of the album, fully decided before anything is drawn."""

    kind: str                      # title | story | photos | spread | note | lined
    story: Optional[StoryPlan] = None
    photos: list = field(default_factory=list)   # (item, caption, box) in photo-area pixels
    note: str = ""
    spread: Optional[SpreadPlan] = None          # shared by the two pages of a spread
    half: int = 0                                # 0 = left page, 1 = right page
    filler: bool = False                         # a lined page added so a requested double page starts left
    moved: tuple = ()                            # photos that swapped places with a double page


def _plan_photo_pages(entries: list[tuple[MediaItem, str]], geometry: PageGeometry,
                      theme: str, next_page: int = 2, end_left: bool = False,
                      spreads="some", max_spreads: Optional[int] = None,
                      hints: Optional[dict] = None, shared: bool = False,
                      plain: Optional[frozenset] = None, reorder: bool = False,
                      days: Optional[dict] = None) -> list[PagePlan]:
    """Plan a run of photo pages. ``next_page`` is the number of the first page
    (page 1 is a right page, so even numbers are left pages). With ``end_left``
    the run prefers to end so the next page, a story page, is a left page.
    ``hints`` maps a photo's path to its layout hint: "full" gets a page of its own,
    "spread" a double page of its own (whatever the setting for panoramas). With
    ``shared`` such a photo may share its page with a few smaller photos when there is
    room, and stays the highlight. ``plain`` holds the photos marked "keep ordinary":
    they never get a double page of their own, and a page of their own only if nothing
    else can go with them."""
    if not entries:
        return []
    width, height = geometry.photo_area_size
    min_area = width * height * _MIN_PHOTO_AREA_FRACTION
    ratios = [_photo_aspect_ratio(item) for item, _ in entries]
    strips = _caption_strips(entries, geometry.size[0], theme)
    solo = [bool(hints) and hints.get(item.rel) == "full" for item, _ in entries]
    if not any(solo):
        solo = None   # no hints: the plan is exactly what it was before hints existed
    span = [bool(hints) and hints.get(item.rel) == "spread" for item, _ in entries]
    if not any(span):
        span = None
    plain_flags = [bool(plain) and item.rel in plain for item, _ in entries]
    if not any(plain_flags):
        plain_flags = None
    spread_area = geometry.spread_area_size
    level = _spread_level(spreads)
    # a double-page hint works even when the setting for panoramas is "never": the area is
    # needed, the planner just may not pick any double pages itself (max_spreads is 0 then)
    spec = (SpreadSpec(spread_area[0], spread_area[1], geometry.spread_fold_x,
                       geometry.gutter, SPREAD_LEVELS[level][0] if level != "off" else 0.0)
            if level != "off" or span is not None else None)
    fold_edge = (geometry.spread_fold_x, geometry.gutter)

    def placements_for(position, size, boxes):
        return [(item, caption, box)
                for (item, caption), box in zip(entries[position:position + size], boxes)]

    extra_pages_cache: dict = {}

    def extra_pages(position, size, is_spread, layout):
        if not any(caption for _item, caption in entries[position:position + size]):
            return 0
        # the planner asks about the same photos in the same boxes again and again
        key = (position, size, is_spread, tuple(tuple(box) for box in layout.boxes))
        if key not in extra_pages_cache:
            texts = _caption_overflows(
                placements_for(position, size, layout.boxes), geometry.size[0], theme,
                fold_edge if is_spread else None)
            extra_pages_cache[key] = sum(
                len(_plan_note_pages(text, geometry.content_size)) for text in texts)
        return extra_pages_cache[key]

    units = plan_photo_units(
        ratios, width, height, geometry.gap, min_area, _MAX_PHOTOS_PER_PAGE, spec,
        start_left=next_page % 2 == 0,
        end_left_bonus=END_LEFT_BONUS if end_left else 0.0,
        extra_pages=extra_pages, max_spreads=0 if level == "off" else max_spreads,
        strips=strips, solo=solo, span=span, plain=plain_flags, share=shared, reorder=reorder,
        days=[days.get(item.rel) for item, _ in entries] if days else None,
    )
    pages: list[PagePlan] = []
    for unit in units:
        size, position = unit.size, unit.start
        if unit.filler:
            pages.append(PagePlan("lined", filler=True))
            continue
        if unit.spread:
            window = ratios[position:position + size]
            window_strips = strips[position:position + size]
            if unit.requested and size > 1:      # the highlight and the photos that share its double page
                found = layout_with_highlight(
                    window, unit.hero, spec.width, spec.height, geometry.gap, min_area,
                    window_strips, (spec.fold_x, spec.clear), HERO_KEEP_SPREAD, HERO_DOMINANCE)
            else:
                fold = Fold(spec.fold_x, spec.clear, crossable_flags(
                    window, plain_flags[position:position + size] if plain_flags else None,
                    unit.hero, unit.requested))
                found = layout_photos(window, spec.width, spec.height, geometry.gap,
                                      0 if unit.requested else min_area, fold=fold,
                                      strips=window_strips)
            if found is None:
                raise ValueError("Could not lay out the planned double page.")
            placements = placements_for(position, size, found.boxes)
            double = SpreadPlan(placements)
            pages.append(PagePlan("spread", spread=double, half=0))
            pages.append(PagePlan("spread", spread=double, half=1))
            texts = _caption_overflows(placements, geometry.size[0], theme, fold_edge)
        elif unit.hero >= 0 and size > 1:        # the highlight and the photos that share its page
            found = layout_with_highlight(
                ratios[position:position + size], unit.hero, width, height, geometry.gap,
                min_area, strips[position:position + size], None, HERO_KEEP_PAGE, HERO_DOMINANCE)
            if found is None:
                raise ValueError("Could not lay out the planned photo page.")
            placements = placements_for(position, size, found.boxes)
            pages.append(PagePlan("photos", photos=placements))
            texts = _caption_overflows(placements, geometry.size[0], theme)
        else:
            placed, boxes = _photo_collage_layout(
                entries[position:position + size], width, height, exact_count=size,
                minimum_photo_area=min_area if size > 1 else 0,
                allow_fallback=False, gap=geometry.gap,
                strips=strips[position:position + size],
            )
            if placed != size:
                raise ValueError("Could not lay out the planned photo page.")
            placements = placements_for(position, size, boxes)
            pages.append(PagePlan(
                "photos", photos=placements,
                moved=tuple(item.rel for item, _c, _b in placements) if unit.moved else ()))
            texts = _caption_overflows(placements, geometry.size[0], theme)
        pages.extend(_note_pages(texts, geometry))
    return pages


def _note_pages(texts: list[str], geometry: PageGeometry) -> list[PagePlan]:
    return [PagePlan("note", note=note)
            for text in texts for note in _plan_note_pages(text, geometry.content_size)]


def _spreads_aligned(pages: list[PagePlan]) -> bool:
    """Every double page must start on a left page (even page number)."""
    return all(number % 2 == 0 for number, page in enumerate(pages, 1)
               if page.kind == "spread" and page.half == 0)


def _plan_album(geometry: PageGeometry, profile: AlbumFormat, selected_days: list[DayGroup],
                favourites: dict, content: dict, style: PrintStyle,
                theme: str, spreads="some", hints: Optional[dict] = None,
                shared: bool = False, reorder: bool = False) -> list[PagePlan]:
    """Decide every page of the album (text, photo boxes, page order) up front.
    ``hints`` maps a favourite's path to its layout hint ("full" / "spread" / "plain").
    With ``shared``, a photo flagged "full" or "spread" may share its page with a few
    smaller photos when there is room."""
    # The title page is the map of the whole trip: without any GPS data it has nothing to
    # show, so it is left out and the album starts with the first day.
    pages: list[PagePlan] = [PagePlan("title")] if _has_map_data(selected_days) else []
    # "plain" photos only keep to the ordinary layout; they ask nothing of the planner
    plain = frozenset(rel for rel, layout in (hints or {}).items() if layout == "plain")
    hints = {rel: layout for rel, layout in (hints or {}).items() if layout in ("full", "spread")}
    level = _spread_level(spreads)
    # photos with a page or double page of their own can't take part in a panorama spread, so
    # they don't count towards how many double pages the planner may pick by itself
    total_photos = sum(1 for day in selected_days for item in day.items
                       if item.rel in favourites and not hints.get(item.rel))
    budget = spread_budget(level, total_photos)
    photos_seen = spreads_used = 0

    def plan_run(entries, end_left):
        """Plan a run of photo pages. The album-wide spread budget is released
        in proportion to the photos seen, so double pages are spread out."""
        nonlocal photos_seen, spreads_used
        photos_seen += sum(1 for item, _caption_text in entries if not hints.get(item.rel))
        quota = budget if photos_seen >= total_photos else round(
            budget * photos_seen / max(1, total_photos))
        run = _plan_photo_pages(entries, geometry, theme, len(pages) + 1, end_left,
                                level, max(0, quota - spreads_used), hints, shared, plain,
                                reorder, photo_days)
        # only the double pages the planner picked itself use up the budget
        spreads_used += sum(1 for page in run if page.kind == "spread" and page.half == 0
                            and not any(hints.get(it.rel) == "spread" for it, _c, _b in page.spread.photos))
        return run

    photo_days = {item.rel: day.date_key for day in selected_days for item in day.items}
    real_days = [day for day in selected_days if not day.is_unknown]
    day_rank = {day.date_key: index for index, day in enumerate(real_days, 1)}
    pending: list[tuple[MediaItem, str]] = []
    for day in selected_days:
        day_entries = [(item, _caption(item, content))
                       for item in day.items if item.rel in favourites]
        day_title, description = day_text(content, day.date_key)
        has_day_text = bool(day_title or description)
        if not day_title:
            day_title = "Unsorted" if day.is_unknown else f"Day {day_rank[day.date_key]}"
        if not has_day_text:
            pending.extend(day_entries)
            continue
        pages.extend(plan_run(pending, True))
        pending = []
        # the story page may only take the photos that come before the first one that wants a
        # page or double page of its own: that one, and everything after it, go to the photo pages
        story_entries = day_entries
        for position, (item, _caption_text) in enumerate(day_entries):
            if hints.get(item.rel):
                story_entries = day_entries[:position]
                break
        remaining, first, used, overflows = description, True, 0, []
        while True:
            story = _plan_story_page(
                geometry.content_size, day,
                day_title if first else f"{day_title} · continued", remaining, style,
                story_entries if first else None, theme, None, first, geometry.gap,
            )
            pages.append(PagePlan("story", story=story))
            if first:
                used, overflows, first = len(story.photos), story.overflows, False
            if not story.remaining:
                break
            remaining = story.remaining_text
        pages.extend(_note_pages(overflows, geometry))
        # photos placed on the story page count towards the budget of double pages too
        photos_seen += sum(1 for item, _caption_text in day_entries[:used] if not hints.get(item.rel))
        pending.extend(day_entries[used:])
    pages.extend(plan_run(pending, False))
    if not _spreads_aligned(pages):
        # Never ship a double page split across two spreads: plan without them. The planner
        # allows for every page it adds, so this is a safety net; requested double pages are
        # the last to go (they are then planned as ordinary photos, and the export says so).
        if level != "off":
            return _plan_album(geometry, profile, selected_days, favourites, content,
                               style, theme, spreads="off",
                               hints={**hints, **{rel: "plain" for rel in plain}}, shared=shared,
                               reorder=reorder)
        if any(layout == "spread" for layout in hints.values()):
            return _plan_album(geometry, profile, selected_days, favourites, content, style, theme,
                               spreads="off",
                               hints={**{rel: layout for rel, layout in hints.items() if layout != "spread"},
                                      **{rel: "plain" for rel in plain}}, shared=shared,
                               reorder=reorder)
    while len(pages) < _minimum_supported_page_count(profile, len(pages)):
        pages.append(PagePlan("lined"))
    return pages


def _padding_note(plans: list[PagePlan], photo_count: int) -> list[str]:
    """Suggest more photos when lined pages were added to reach the book's page count."""
    padding = sum(1 for plan in plans if plan.kind == "lined" and not plan.filler)
    if not padding:
        return []
    used = sum(1 for plan in plans if plan.kind in ("photos", "spread")
               or (plan.kind == "story" and plan.story.photos))
    more = math.ceil(padding * photo_count / max(1, used))
    return [f"{padding} lined page(s) at the end make up the book's page count. "
            f"Adding about {more} more favourite photo(s) would fill them."]


FULL_PAGE_LOW_FILL = 0.5   # a full-page photo filling less of the page than this is reported
SPREAD_LOW_FILL = 0.5      # the same for a photo on a double page of its own


def _hint_notes(hints: dict, plans: list[PagePlan], geometry: PageGeometry,
                page_offset: int = 0, reorder: bool = False) -> list[str]:
    """What became of the photos' layout hints, for the console and EXPORT-INFO.html."""
    full = {rel for rel, layout in hints.items() if layout == "full"}
    spread = [rel for rel, layout in hints.items() if layout == "spread"]
    notes: list[str] = []
    if full:
        width, height = geometry.photo_area_size
        alone, together, thin = set(), set(), []
        for plan in plans:
            if plan.kind != "photos":
                continue
            for item, _caption, box in plan.photos:
                if item.rel not in full:
                    continue
                (alone if len(plan.photos) == 1 else together).add(item.rel)
                ratio = _photo_aspect_ratio(item)
                fill = _photo_area_in_box(ratio, _split_cell(box, ratio)[0]) / max(1, width * height)
                if fill < FULL_PAGE_LOW_FILL and len(plan.photos) == 1:
                    thin.append((fill, item.rel))
        notes.append(f"Full-page hints: {len(alone)} of {len(full)} photo(s) printed alone on a page"
                     + (f", {len(together)} as the highlight of a page shared with other photos."
                        if together else "."))
        if thin:
            notes.append(
                f"{len(thin)} full-page photo(s) fill under {FULL_PAGE_LOW_FILL:.0%} of the page "
                "(a portrait on a landscape page, or the reverse), so they print small with wide "
                "margins: " + ", ".join(f"{rel} ({fill:.0%})" for fill, rel in sorted(thin)[:10])
                + (" ..." if len(thin) > 10 else ""))
    if spread:
        wanted = set(spread)
        width, height = geometry.spread_area_size
        double, together, thin = set(), set(), []
        for plan in plans:
            if plan.kind == "spread" and plan.half == 0:
                for item, _caption, box in plan.spread.photos:
                    if item.rel in wanted:
                        double.add(item.rel)
                        ratio = _photo_aspect_ratio(item)
                        fill = _photo_area_in_box(ratio, _split_cell(box, ratio)[0]) / max(1, width * height)
                        if len(plan.spread.photos) > 1:
                            together.add(item.rel)
                        elif fill < SPREAD_LOW_FILL:
                            thin.append((fill, item.rel))
        notes.append(f"Two-page-spread hints: {len(double)} of {len(wanted)} photo(s) printed across a double page"
                     + (f", {len(together)} of them sharing it with other photos." if together else "."))
        missed = sorted(wanted - double)
        if missed:
            notes.append("Not applied (the double pages could not be laid out): " + ", ".join(missed[:10])
                         + (" ..." if len(missed) > 10 else ""))
        if thin:
            notes.append(
                f"{len(thin)} double-page photo(s) fill under {SPREAD_LOW_FILL:.0%} of the two pages "
                "(photos are never cropped, so a photo that is not wide leaves wide margins), and the "
                "fold runs through the middle of it: " + ", ".join(f"{rel} ({fill:.0%})" for fill, rel in sorted(thin)[:10])
                + (" ..." if len(thin) > 10 else ""))
        fillers = [number + page_offset for number, plan in enumerate(plans, 1)
                   if plan.kind == "lined" and plan.filler]
        if fillers:
            notes.append(
                f"{len(fillers)} blank lined page(s) were added so that a requested double page starts on a "
                "left page (page " + ", ".join(str(number) for number in fillers[:10])
                + (" ..." if len(fillers) > 10 else "") + "). "
                + ("Adding another favourite photo to that day may fill it." if reorder else
                   "Turning on \"Reorder photos to avoid blank pages\" may avoid this."))
        moved = [rel for plan in plans for rel in plan.moved]
        if moved:
            notes.append(f"{len(moved)} photo(s) swapped places with a double page to avoid a blank page: "
                         + ", ".join(moved[:10]) + (" ..." if len(moved) > 10 else ""))
    plain = {rel for rel, layout in hints.items() if layout == "plain"}
    if plain:
        lonely = sorted(plan.photos[0][0].rel for plan in plans
                        if plan.kind == "photos" and len(plan.photos) == 1
                        and plan.photos[0][0].rel in plain)
        if lonely:
            notes.append(f"{len(lonely)} photo(s) marked keep ordinary had to print alone on a page, "
                         "because the pages around them left no other photo to share it (for "
                         "example a double page that has to start on a left page, or a photo "
                         "between two highlights): " + ", ".join(lonely[:10])
                         + (" ..." if len(lonely) > 10 else "")
                         + ". Turning on \"Let other photos share the page of a highlighted "
                         "photo\" often avoids this.")
    return notes


def _render_page(plan: PagePlan, geometry: PageGeometry, style: PrintStyle, theme: str,
                 renderer: Optional[VersaTilesRenderer], dpi: int, title: str,
                 subtitle: str, selected_days: list[DayGroup], page_number: int = 1,
                 spread_cache: Optional[dict] = None) -> Image.Image:
    page = Image.new("RGB", geometry.size, style.paper)
    if plan.kind == "photos":
        offset_x, offset_y = geometry.photo_origin(right_page=page_number % 2 == 1)
        placements = [(item, caption, (box[0] + offset_x, box[1] + offset_y,
                                       box[2] + offset_x, box[3] + offset_y))
                      for item, caption, box in plan.photos]
        _draw_photo_boxes(page, placements, style, theme)
        return page
    if plan.kind == "spread":
        return _render_spread_page(plan, geometry, style, theme, page, spread_cache)
    content = Image.new("RGB", geometry.content_size, style.paper)
    if plan.kind == "title":
        _draw_title_page(content, title, subtitle, selected_days, style, renderer, dpi)
    elif plan.kind == "story":
        _render_story_page(content, plan.story, style, renderer, dpi, theme)
    elif plan.kind == "note":
        _draw_photo_note_page(content, plan.note, style)
    else:
        _draw_lined_page(content, style)
    page.paste(content, (geometry.text_inset, geometry.text_inset))
    content.close()
    return page


def _render_spread_page(plan: PagePlan, geometry: PageGeometry, style: PrintStyle,
                        theme: str, page: Image.Image,
                        spread_cache: Optional[dict]) -> Image.Image:
    """Draw one half of a double page. The spread is drawn once on the two
    trimmed pages joined, then cut at the fold, so photos continue seamlessly.

    The joined canvas also carries one bleed of margin on every side. Each page is cut
    from it with its bleed, so at the fold the bleed holds the other page's artwork
    (a photo that crosses the fold continues into it) and no paper-coloured strip is
    left between the two pages, wherever the print service trims or joins them."""
    cache = spread_cache if spread_cache is not None else {}
    key = id(plan.spread)
    trim_w, _trim_h = geometry.trim_size
    bleed = geometry.bleed
    joined = cache.get(key)
    if joined is None:
        # canvas coordinates are spread-trim coordinates shifted by the bleed
        offset = geometry.photo_margin + bleed
        joined = Image.new("RGB", (trim_w * 2 + bleed * 2, geometry.size[1]), style.paper)
        placements = [(item, caption, (box[0] + offset, box[1] + offset,
                                       box[2] + offset, box[3] + offset))
                      for item, caption, box in plan.spread.photos]
        _draw_photo_boxes(joined, placements, style, theme,
                          fold=(trim_w + bleed, geometry.gutter), scale_width=geometry.size[0])
        cache[key] = joined
    left = plan.half * trim_w
    with joined.crop((left, 0, left + geometry.size[0], geometry.size[1])) as half:
        page.paste(half, (0, 0))
    if plan.half == 1:
        joined.close()
        cache.pop(key, None)
    return page


def _resolution_report(plans: list[PagePlan], dpi: int) -> list[tuple[float, str, int]]:
    """Effective print resolution of every placed photo, lowest first.

    Returns (DPI, file, page number): the photo's pixels spread over the size it
    is printed at. About 300 is ideal; below roughly 200 a photo may look soft.
    """
    worst: dict[str, tuple[float, int]] = {}
    for number, plan in enumerate(plans, 1):
        if plan.kind == "photos":
            placements = plan.photos
        elif plan.kind == "spread" and plan.half == 0:
            placements = plan.spread.photos
        elif plan.kind == "story":
            placements = plan.story.photos
        else:
            continue
        for item, _caption, box in placements:
            if not item.width or not item.height:
                continue
            image_box = _split_cell(box, item.width / item.height)[0]
            printed_width = image_box[2] - image_box[0]
            if printed_width <= 0:
                continue
            effective = dpi * item.width / printed_width
            if item.rel not in worst or effective < worst[item.rel][0]:
                worst[item.rel] = (effective, number)
    return sorted((value, rel, number) for rel, (value, number) in worst.items())


def _resolution_notes(report: list[tuple[float, str, int]], minimum: int) -> list[str]:
    if not report:
        return []
    lowest = report[0]
    notes = [
        f"Photo resolution (pixels over the printed size; about 300 DPI is ideal): "
        f"lowest {lowest[0]:.0f} DPI ({lowest[1]}, page {lowest[2]}).",
    ]
    soft = [entry for entry in report if entry[0] < minimum] if minimum > 0 else []
    if soft:
        notes.append(f"{len(soft)} photo(s) print below {minimum} DPI and may look soft:")
        notes.extend(f"  {rel}: {value:.0f} DPI on page {number}"
                     for value, rel, number in soft[:15])
        if len(soft) > 15:
            notes.append(f"  ... and {len(soft) - 15} more")
    elif minimum > 0:
        notes.append(f"No photo prints below {minimum} DPI.")
    return notes


def _clear_output(output_dir: Path, remove_dir: bool, first_new_folder: Optional[Path] = None) -> None:
    """Undo a failed export. The folder was empty (or new) when it began."""
    try:
        for child in output_dir.iterdir():
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink()
        if remove_dir:
            output_dir.rmdir()
            # parent folders this export had to create go too (rmdir only removes empty ones)
            if first_new_folder is not None and first_new_folder != output_dir:
                parent = output_dir.parent
                while True:
                    parent.rmdir()
                    if parent == first_new_folder:
                        break
                    parent = parent.parent
    except OSError:
        pass


WINDOWS_MAX_WORKERS = 61   # ProcessPoolExecutor refuses more on Windows


def _machine_cores() -> int:
    """The cores this program may use."""
    return getattr(os, "process_cpu_count", os.cpu_count)() or 1


# Pages drawn at once: one per core. Each one holds full-size photos in memory.
_RENDER_WORKERS = _machine_cores()


# Memory the pages being drawn at the same time may use together. A page holds its canvas
# (3 bytes a pixel), a decoded photo and a resized copy, and the colour-converted copy: about
# four canvases' worth at its peak. At 300 DPI that allows a dozen A4 pages at once; a big
# book at 600 DPI gets two.
_RENDER_MEMORY_BUDGET = 1536 * 1024 * 1024
_MAP_WORKERS = 2      # pages that may draw a map mostly wait for the one renderer


class _PageBudget:
    """How many pages may be drawn at once, so that the canvases and decoded photos of
    every page in progress fit the memory budget, however many cores there are."""

    def __init__(self, page_size: tuple[int, int]):
        page_bytes = max(1, page_size[0] * page_size[1] * 3 * 4)
        self.slots = max(1, min(_RENDER_WORKERS, _RENDER_MEMORY_BUDGET // page_bytes))
        self._free = self.slots
        self._condition = threading.Condition()

    def acquire(self, pages: int) -> int:
        need = max(1, min(pages, self.slots))   # a double page needs two (joined canvas)
        with self._condition:
            while self._free < need:
                self._condition.wait()
            self._free -= need
        return need

    def release(self, taken: int) -> None:
        with self._condition:
            self._free += taken
            self._condition.notify_all()


class _OneMapAtATime:
    """Lets several drawing threads share the map renderer, which is one Node.js
    process that answers one request at a time."""

    def __init__(self, renderer) -> None:
        self._renderer = renderer
        self._lock = threading.Lock()

    def render(self, *args, **kwargs):
        with self._lock:
            return self._renderer.render(*args, **kwargs)


def _render_page_files(plans, geometry, style, theme, map_renderer, dpi, title, subtitle,
                       selected_days, path_for, page_seconds=None, on_page=None) -> list[Path]:
    """Draw and save every page, in parallel. The pages that may need the map renderer
    (title, story, notes) have threads of their own, so that waiting for a map never
    holds up the photo pages. Both halves of a double page are one job, so they share
    the joined picture."""
    paths = [path_for(number) for number in range(1, len(plans) + 1)]

    budget = _PageBudget(geometry.size)

    def draw(numbers, renderer=None):
        # taken before the map renderer's lock, so a page holding the lock always has its share
        taken = budget.acquire(len(numbers))
        try:
            _draw_pages(numbers, renderer)
        finally:
            budget.release(taken)

    def _draw_pages(numbers, renderer):
        spread_cache: dict = {}
        for number in numbers:
            started = time.perf_counter()
            page = _render_page(plans[number - 1], geometry, style, theme, renderer, dpi,
                                title, subtitle, selected_days, number, spread_cache)
            _save_jpeg(page, paths[number - 1], dpi)
            page.close()
            if page_seconds is not None:
                page_seconds[number] = time.perf_counter() - started
            if on_page is not None:
                on_page()

    photo_jobs, other_jobs = [], []
    spreads: dict[int, list[int]] = {}
    for number, plan in enumerate(plans, 1):
        if plan.kind == "spread":
            spreads.setdefault(id(plan.spread), []).append(number)
        elif plan.kind == "photos":
            photo_jobs.append([number])
        else:
            other_jobs.append([number])
    photo_jobs.extend(spreads.values())
    shared_renderer = None if map_renderer is None else _OneMapAtATime(map_renderer)
    photo_pool = ThreadPoolExecutor(max_workers=_RENDER_WORKERS)
    other_pool = ThreadPoolExecutor(max_workers=min(_RENDER_WORKERS, _MAP_WORKERS))
    try:
        jobs = [other_pool.submit(draw, numbers, shared_renderer) for numbers in other_jobs]
        jobs += [photo_pool.submit(draw, numbers) for numbers in photo_jobs]
        for job in as_completed(jobs):
            job.result()
    finally:
        # after an error, drop the waiting pages and let the running ones finish
        # before the caller clears the output folder
        for pool in (other_pool, photo_pool):
            pool.shutdown(wait=False, cancel_futures=True)
        for pool in (other_pool, photo_pool):
            pool.shutdown(wait=True)
    return paths


class _PageCounter:
    """Tells the desktop app how many pages are finished. Pages are drawn in parallel and
    finish in any order, so it counts them rather than naming them."""

    def __init__(self, total: int):
        self.total, self.done = total, 0
        self._lock = threading.Lock()

    def __call__(self) -> None:
        with self._lock:           # printing inside the lock keeps the numbers in order
            self.done += 1
            print(f"{PAGE_LINE}{self.done}|{self.total}", flush=True)


def _render_album_pages(image_plan, pdf_plan, image_geometry, pdf_geometry, pages_dir,
                        pdf_points, style, theme, dpi, title, subtitle, selected_days,
                        page_seconds=None, report: bool = False,
                        map_renderer: Optional[VersaTilesRenderer] = None):
    """Draw every planned page once. Returns the PDF page images and any
    temporary files to delete afterwards."""
    temporary_pdf_images: list[Path] = []
    on_page = None
    if report:    # the PDF pages are drawn again when they differ from the image pages
        total = len(image_plan) + (0 if pdf_plan is image_plan else len(pdf_plan))
        print(f"{PHASE_LINE}drawing|{total}", flush=True)
        on_page = _PageCounter(total)
    with ExitStack() as renderers:
        if map_renderer is None:
            map_renderer = renderers.enter_context(VersaTilesRenderer())
        image_pages = _render_page_files(
            image_plan, image_geometry, style, theme, map_renderer, dpi, title, subtitle,
            selected_days, lambda number: pages_dir / f"page-{number:03d}.jpg", page_seconds,
            on_page)
        if pdf_plan is image_plan:
            pdf_pages = [(path, pdf_points) for path in image_pages]
        else:
            temporary_pdf_images = _render_page_files(
                pdf_plan, pdf_geometry, style, theme, map_renderer, dpi, title, subtitle,
                selected_days, lambda number: pages_dir / f".pdf-page-{number:03d}.jpg",
                on_page=on_page)
            pdf_pages = [(path, pdf_points) for path in temporary_pdf_images]
    return pdf_pages, temporary_pdf_images


def _album_cache_file(args, input_dir: Path) -> Optional[Path]:
    """The trip's metadata cache file inside the --index-cache folder, or None. It is named
    like the live server's file for the trip, so the two share it when the names match.
    Trouble with the folder never stops an export: it just runs without the cache."""
    folder = getattr(args, "index_cache", None)
    if not folder:
        return None
    from .library import slugify
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"! can't use --index-cache {folder}: {exc}", file=sys.stderr)
        return None
    if not folder.is_dir():
        print(f"! can't use --index-cache {folder}: it is not a folder", file=sys.stderr)
        return None
    return folder / f"{slugify(input_dir.name)}.json"


def _use_saved_print_choices(args, content: dict) -> None:
    """Fill in what the command line left open from the choices saved with the trip (the
    editor's "Print album" panel), then from the defaults. What was typed always wins."""
    saved = print_choices(content)
    if getattr(args, "provider", None) is None:
        args.provider = saved.get("provider", "fotofabriek")
    if not getattr(args, "album_format", None):
        args.album_format = saved["format"] if saved.get("provider") == args.provider and "format" in saved \
            else DEFAULT_FORMATS[args.provider]
    if getattr(args, "spreads", None) is None:
        args.spreads = saved.get("spreads", "some")
    if getattr(args, "shared_highlights", None) is None:
        args.shared_highlights = saved.get("shared", True)
    if getattr(args, "reorder_for_spreads", None) is None:
        args.reorder_for_spreads = saved.get("reorder", True)


def _format_geometry(profile: AlbumFormat, dpi: int):
    """(page size in PDF points, page size in pixels, geometry) of a format's pages."""
    if profile.page_mm is None:
        raise ValueError(f"{profile.label} has no interior page dimensions.")
    points = tuple(value * 72 / 25.4 for value in profile.page_mm)
    size = _page_dimensions(dpi, points)
    bleed_mm = max(profile.interior_bleed_mm)
    safe_mm = TEXT_SAFE_MM
    if not profile.pdf_output:
        safe_mm = min(safe_mm, min(profile.page_mm) * 0.08)
    geometry = _page_geometry(size, dpi, _mm_to_px(bleed_mm, dpi),
                              _mm_to_px(safe_mm + bleed_mm, dpi))
    return points, size, geometry


@dataclass
class BookSuggestion:
    provider: str
    profile: AlbumFormat
    pages: int            # book pages, blank layflat end pages included
    spreads: str          # the panorama level it was planned with


def _book_candidates(profile: AlbumFormat, designed_pages: int) -> list:
    """(provider, book) pairs that might hold the album, likeliest first: the same
    service, the same cover, a page size close to the current one."""
    def area(p: AlbumFormat) -> float:
        return p.page_mm[0] * p.page_mm[1]

    current_provider = next((key for key, _label in PROVIDERS
                             if profile in formats_for_provider(key)), None)
    pool = []
    for key, _label in PROVIDERS:
        for option in formats_for_provider(key):
            if option == profile or option.page_mm is None or option.max_pages is None:
                continue
            room = option.max_pages - (2 if option.first_page_left else 0)
            # holds as many pages as the album has, or has bigger pages (so needs fewer) and
            # holds most of them
            if room >= designed_pages or (area(option) >= 0.9 * area(profile)
                                          and room >= 0.5 * designed_pages):
                pool.append((key, option))
    pool.sort(key=lambda pair: (pair[0] != current_provider,
                                pair[1].cover_type != profile.cover_type,
                                abs(math.log(area(pair[1]) / area(profile)))))
    return pool


def _book_page_count(option: AlbumFormat, unpadded: int) -> int:
    """Pages between the covers of ``option`` for a plan of ``unpadded`` pages."""
    extra = 2 if option.first_page_left else 0
    padded = replace(option, min_pages=option.min_pages - extra) if extra else option
    return _minimum_supported_page_count(padded, unpadded)


def _book_holds(option: AlbumFormat, unpadded: int) -> bool:
    extra = 2 if option.first_page_left else 0
    return _book_page_count(option, unpadded) + extra <= option.max_pages


# what every layout of one search shares; each worker process is given it once
_SEARCH_JOB: dict = {}


def _start_search_worker(job: dict) -> None:
    parent = multiprocessing.parent_process()
    if parent is not None:     # never outlive an export that was stopped or killed
        threading.Thread(target=lambda: (parent.join(), os._exit(1)), daemon=True).start()
    _SEARCH_JOB.update(job)
    _set_text_dpi(job.get("dpi", DPI))


def _count_pages(geometry: PageGeometry, option: AlbumFormat, level: str, job: dict) -> int:
    """Pages of the album on this page layout, before any book's padding."""
    return len(_plan_album(
        geometry, replace(option, min_pages=0, page_increment=1), job["selected_days"],
        job["favourites"], job["content"], job["style"], job["theme"], level,
        job["hints"], job["shared"], job["reorder"]))


def _count_layout(geometry: PageGeometry, books: list, level: str, auto_fit: bool) -> dict:
    """{panorama level: pages} for one page layout, in a worker process. "off" is only
    planned when a book with this layout needs it."""
    counts = {level: _count_pages(geometry, books[0], level, _SEARCH_JOB)}
    if auto_fit and level != "off" and not all(_book_holds(book, counts[level]) for book in books):
        counts["off"] = _count_pages(geometry, books[0], "off", _SEARCH_JOB)
    return counts


class _LayoutCounts:
    """Page counts for the format search. Books that share a page layout are planned
    once; on a machine with several cores the layouts are planned side by side,
    likeliest first, while the books are still checked one by one in order."""

    def __init__(self, candidates: list, job: dict, level: str, auto_fit: bool, dpi: int) -> None:
        self._job = job
        self._counts: dict = {}
        self._futures: dict = {}
        self._executor: Optional[ProcessPoolExecutor] = None
        layouts: dict = {}
        for _key, option in candidates:
            layouts.setdefault(_format_geometry(option, dpi)[2], []).append(option)
        self.workers = max(1, min(_machine_cores(), len(layouts), WINDOWS_MAX_WORKERS))
        if self.workers > 1:
            self._executor = ProcessPoolExecutor(
                max_workers=self.workers, initializer=_start_search_worker, initargs=(job,))
            self._futures = {geometry: self._executor.submit(
                _count_layout, geometry, books, level, auto_fit)
                for geometry, books in layouts.items()}

    def pages(self, geometry: PageGeometry, option: AlbumFormat, level: str) -> int:
        future = self._futures.pop(geometry, None)
        if future is not None:
            try:
                for planned, count in future.result().items():
                    self._counts[geometry, planned] = count
            except BrokenProcessPool:     # a worker died (out of memory?): go on alone
                print("A worker process stopped; checking the remaining books one at a time.")
                self._futures.clear()
        if (geometry, level) not in self._counts:
            self._counts[geometry, level] = _count_pages(geometry, option, level, self._job)
        return self._counts[geometry, level]

    def __enter__(self) -> "_LayoutCounts":
        return self

    def __exit__(self, *_error) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=True, cancel_futures=True)


def _suggest_books(profile: AlbumFormat, designed_pages: int, plan_for, level: str,
                   auto_fit: bool, dpi: int, seconds: float = 180.0,
                   wanted: int = 5, progress=None, more=None) -> tuple[list[BookSuggestion], int, bool]:
    """Find books this album really fits: plan the album for the likeliest other formats and
    keep those whose limit holds. Returns (suggestions, books checked, ran out of time).
    ``plan_for(profile, geometry, level)`` gives the page plan of the album for a format.
    ``progress(number, total, book)`` is called before each book is planned. When the time is
    up and books are left, ``more(checked, total, found)`` says whether to search another round."""
    pool = _book_candidates(profile, designed_pages)
    found: list[BookSuggestion] = []
    checked = 0
    deadline = time.monotonic() + seconds
    for key, option in pool:
        if len(found) >= wanted:
            break
        if time.monotonic() > deadline:
            if more is not None and more(checked, len(pool), len(found)):
                deadline = time.monotonic() + seconds
            else:
                return found, checked, True
        checked += 1
        if progress is not None:
            progress(checked, len(pool), option.label)
        extra = 2 if option.first_page_left else 0
        _points, _size, geometry = _format_geometry(option, dpi)
        for tried in ([level] + (["off"] if auto_fit and level != "off" else [])):
            pages = len(plan_for(option, geometry, tried)) + extra
            if pages <= option.max_pages:
                found.append(BookSuggestion(key, option, pages, tried))
                break
    return found, checked, False


def _too_many_pages_message(profile: AlbumFormat, designed_pages: int, extra_pages: int,
                            photos: int, reduced_spreads: bool = False,
                            suggestions: Optional[list] = None, checked: int = 0,
                            timed_out: bool = False, search_offered: bool = False) -> str:
    """Why the album does not fit the chosen book, and what to do about it."""
    needed = designed_pages + extra_pages
    excess = needed - profile.max_pages
    per_page = photos / max(1, designed_pages)
    fewer = max(1, math.ceil(excess * per_page))
    labels = dict(PROVIDERS)
    lines = [f"{profile.label} takes at most {profile.max_pages} pages; this album needs "
             f"{needed} ({excess} too many)"
             + (", even with panorama double pages turned off." if reduced_spreads else "."),
             "To make it fit, do one of these:"]
    if suggestions:
        lines.append("  - Choose another book. These were checked with your photos and fit:")
        for item in suggestions:
            option = item.profile
            service = labels.get(item.provider, item.provider)
            name = option.label.removeprefix(service).strip()
            cover = ("" if any(word in name.lower() for word in
                               ("hardcover", "softcover", "platliggend", "spiraal", "kaft"))
                     else f", {COVER_LABELS.get(option.cover_type, option.cover_type).lower()}")
            lines.append(
                f"      {service}: {name}{cover}, {item.pages} of {option.max_pages} pages"
                + ("" if item.spreads == "some" else f", panorama double pages '{item.spreads}'"))
    elif checked:
        lines.append(f"  - No other book fits all {photos} photos ({checked} checked"
                     + (", the search was stopped before the rest" if timed_out else "")
                     + "), so some photos have to go.")
    elif search_offered:
        lines.append("  - Search the other books for one your album fits in (this takes a few "
                     "minutes; the desktop app asks and shows which book it is checking).")
    lines.append(f"  - Choose fewer favourites: about {fewer} fewer of the {photos} should do "
                 "(fewer photos marked Full page or Spread help most).")
    lines.append("In the editor's Print album panel the page counter shows the book you need "
                 "while you choose photos.")
    return "\n".join(lines)


def export_album(args) -> tuple[int, int]:
    started = lap_started = time.perf_counter()
    timings: list[tuple[str, float]] = []
    page_seconds: dict[int, float] = {}

    def phase(name: str) -> None:
        """Tell the desktop app which part of the export starts now (it shows the progress)."""
        if getattr(args, "suggest_lines", False):
            print(f"{PHASE_LINE}{name}", flush=True)

    def lap(name: str) -> None:
        nonlocal lap_started
        now = time.perf_counter()
        timings.append((name, now - lap_started))
        lap_started = now

    phase("reading")
    input_dir = args.input.resolve()
    output_dir = args.output.resolve()
    cover_only = bool(getattr(args, "cover_only", False))
    if not input_dir.is_dir():
        raise ValueError(f"Input folder not found: {input_dir}")
    content_path = resolve_content_path(args.content, input_dir)
    content = parse_content_file(content_path) if content_path.exists() else default_content()
    _use_saved_print_choices(args, content)
    format_key = args.album_format
    profile = album_format(args.provider, format_key)
    if output_dir == input_dir or input_dir in output_dir.parents:
        raise ValueError("The output folder cannot be inside the photos folder.")
    if output_dir.exists() and not output_dir.is_dir():
        raise ValueError(f"Output path exists and is not a folder: {output_dir}")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Output folder is not empty: {output_dir}")
    created_output = not output_dir.exists()
    first_new_folder = output_dir
    while not first_new_folder.parent.exists():
        first_new_folder = first_new_folder.parent
    output_dir.mkdir(parents=True, exist_ok=True)
    MISSING_GLYPHS.clear()
    BAD_COLOUR_PROFILES.clear()
    # one map renderer for the whole export (pages, covers, wrap): Node.js starts at most
    # once, and the map tiles it has fetched are reused. It starts with the first map.
    renderers = ExitStack()
    map_renderer = renderers.enter_context(VersaTilesRenderer())
    try:
        cache_file = _album_cache_file(args, input_dir)
        items = build_index(input_dir, args.tz_offset, dedupe=not args.no_dedupe,
                            live_photos=not args.no_live_photos, timezone_name=args.timezone,
                            cache=MetadataCache(cache_file, args.tz_offset, args.timezone)
                            if cache_file else None)
        if not items:
            raise ValueError("No supported photos or videos found.")
        localize_items(items, args)
        report_corrections(apply_corrections(items, content))
        date_range = resolve_date_range(args, _ParserProxy())
        if not args.no_date_check:
            apply_date_check(items, date_range)
        located = locate_items(items, args)
        days = group_by_day(items)
        apply_day_orders(days, content)
        place_cache = (PlaceCache(cache_file.with_name(f"{cache_file.stem}.places.json"))
                       if cache_file and not args.no_places else None)
        describe_days(days, items, located, args, place_cache=place_cache)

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

        if _has_map_data(selected_days):
            VersaTilesRenderer.preflight()   # before any slow work: no Node.js or no internet
        lap("Reading photos and locations")
        phase("planning")
        style = STYLES[args.template]
        pages_dir = output_dir / "pages"
        covers_dir = output_dir / "covers"
        if not cover_only:
            pages_dir.mkdir()
        covers_dir.mkdir()
        title, subtitle = trip_title(content), trip_subtitle(content)
        _set_text_dpi(args.dpi)
        pdf_points, pdf_size, image_geometry = _format_geometry(profile, args.dpi)
        pdf_geometry = image_geometry

        # Decide every page first (cheap, no drawing), so limits are checked before
        # any slow work and each page is drawn exactly once.
        spreads = spreads_requested = _spread_level(getattr(args, "spreads", "some"))
        # layout hints (photo -> "full" / "spread"); photo_entry only reports one for a
        # visible favourite, and `favourites` holds nothing else
        shared = bool(getattr(args, "shared_highlights", True))
        reorder = bool(getattr(args, "reorder_for_spreads", True))
        hints = {rel: layout for rel, item in favourites.items()
                 if (layout := photo_entry(content, item)["layout"])}
        # A layflat book starts on a left page. The album is laid out for a right-hand
        # first page (like a hardcover), so one blank page goes in front of it and one
        # at the end to keep the page count even; both count towards the book.
        extra_pages = 2 if profile.first_page_left else 0
        plan_profile = (replace(profile, min_pages=profile.min_pages - extra_pages)
                        if extra_pages else profile)
        def plan_with(level):
            first = _plan_album(image_geometry, plan_profile, selected_days, favourites,
                                content, style, args.template, level, hints, shared, reorder)
            second = (first if pdf_geometry == image_geometry
                      else _plan_album(pdf_geometry, plan_profile, selected_days, favourites,
                                       content, style, args.template, level, hints, shared, reorder))
            return first, second

        def too_long(plan) -> bool:
            return profile.max_pages is not None and len(plan) + extra_pages > profile.max_pages

        image_plan, pdf_plan = plan_with(spreads)
        if too_long(pdf_plan) and getattr(args, "auto_fit", True) and spreads != "off":
            # Double pages cost pages: plan again with fewer of them, as few fewer as will do.
            # Whether any level fits is decided by the strictest ("off") first.
            levels = SPREAD_CHOICES[:SPREAD_CHOICES.index(spreads)]
            fitted = {"off": plan_with("off")}
            if not too_long(fitted["off"][1]):
                chosen = "off"
                for level in reversed(levels[1:]):
                    fitted[level] = plan_with(level)
                    if not too_long(fitted[level][1]):
                        chosen = level
                        break
                print(f"The album was {len(pdf_plan) + extra_pages} pages, more than "
                      f"{profile.label} takes ({profile.max_pages}). Panorama double pages were "
                      f"reduced from '{spreads}' to '{chosen}' to make it fit "
                      f"({len(fitted[chosen][1]) + extra_pages} pages).")
                spreads = chosen
                image_plan, pdf_plan = fitted[chosen]
        hint_notes = _hint_notes(hints, pdf_plan, pdf_geometry, 1 if extra_pages else 0, reorder)
        hint_notes += _padding_note(pdf_plan, len(favourites))
        for line in hint_notes:
            print(line)
        book_pages = len(pdf_plan) + extra_pages
        if too_long(pdf_plan):
            gui_mode = getattr(args, "suggest_lines", False)
            search = getattr(args, "find_books", False) or not gui_mode
            if not search:
                # the desktop app asks the user before this long search
                print(SEARCH_LINE)
                raise ValueError(_too_many_pages_message(
                    profile, len(pdf_plan), extra_pages, len(favourites),
                    reduced_spreads=getattr(args, "auto_fit", True) and spreads_requested != "off",
                    search_offered=True))
            print("The album does not fit this book. Checking other books to find one that does; "
                  "this can take a few minutes\u2026")

            def report(number, total, book):
                if gui_mode:
                    print(f"{CHECK_LINE}{number}|{total}|{book}")
                print(f"Checking {book} ({number} of {total})\u2026")

            def more(checked, total, found):
                """The time is up: ask whether to search another round (the app asks the user)."""
                if gui_mode:
                    print(f"{MORE_LINE}{checked}|{total}|{found}", flush=True)
                    return sys.stdin.readline().strip().lower() == "y"
                if not sys.stdin.isatty():
                    return False
                answer = input(f"Checked {checked} of {total} books and found {found} that fit. "
                               "Keep searching for another 3 minutes? [y/N] ")
                return answer.strip().lower().startswith("y")

            auto_fit = getattr(args, "auto_fit", True)
            job = {"selected_days": selected_days, "favourites": favourites, "content": content,
                   "style": style, "theme": args.template, "hints": hints, "shared": shared,
                   "reorder": reorder, "dpi": args.dpi}
            with _LayoutCounts(_book_candidates(profile, len(pdf_plan)), job, spreads_requested,
                               auto_fit, args.dpi) as counts:
                if counts.workers > 1:
                    print(f"Using {counts.workers} processor cores.")

                def plan_for(option, geometry, level):
                    pages = counts.pages(geometry, option, level)
                    return [PagePlan("lined")] * _book_page_count(option, pages)

                suggestions, checked, timed_out = _suggest_books(
                    profile, len(pdf_plan), plan_for, spreads_requested,
                    auto_fit, args.dpi, progress=report, more=more)
            if gui_mode:
                for item in suggestions:       # for the desktop app's "Use this book" buttons
                    print(f"{BOOK_LINE}{item.provider}|{item.profile.key}|{item.pages}|{item.spreads}")
            raise ValueError(_too_many_pages_message(
                profile, len(pdf_plan), extra_pages, len(favourites),
                reduced_spreads=getattr(args, "auto_fit", True) and spreads_requested != "off",
                suggestions=suggestions, checked=checked, timed_out=timed_out))

        lap("Planning the pages")
        if cover_only:
            pdf_pages, temporary_pdf_images = [], []
        else:
            pdf_pages, temporary_pdf_images = _render_album_pages(
                image_plan, pdf_plan, image_geometry, pdf_geometry, pages_dir, pdf_points,
                style, args.template, args.dpi, title, subtitle, selected_days, page_seconds,
                report=bool(getattr(args, "suggest_lines", False)), map_renderer=map_renderer)
            lap("Drawing the pages")
        phase("covers")
        if extra_pages and not cover_only:
            blank_path = pages_dir / ".pdf-blank.jpg"
            blank = Image.new("RGB", pdf_size, style.paper)
            _save_jpeg(blank, blank_path, args.dpi)
            blank.close()
            temporary_pdf_images.append(blank_path)
            pdf_pages = [(blank_path, pdf_points), *pdf_pages, (blank_path, pdf_points)]
        # page numbers in the report are book pages, so they count a leading blank page
        resolution = [(dpi_value, name, number + (1 if extra_pages else 0))
                      for dpi_value, name, number in _resolution_report(pdf_plan, args.dpi)]
        min_dpi = getattr(args, "min_dpi", 200)
        soft_photos = [entry for entry in resolution if entry[0] < min_dpi] if min_dpi > 0 else []
        if soft_photos:
            print(f"Warning: {len(soft_photos)} photo(s) print below {min_dpi} DPI and may look "
                  f"soft; the lowest is {soft_photos[0][1]} at {soft_photos[0][0]:.0f} DPI "
                  f"(page {soft_photos[0][2]}). See EXPORT-INFO.html.")

        designed_page_count = sum(1 for plan in pdf_plan if plan.kind != "lined" or plan.filler)

        trip_cover = trip_cover_item(days, content)
        if trip_cover is None or photo_entry(content, trip_cover)["hidden"]:
            trip_cover = ordered_favourites[0]
        back_cover = ordered_favourites[-1]
        cover_size = (
            pdf_size if not profile.pdf_output else
            _page_dimensions(args.dpi, (PAGE_IMAGE_INCHES[0] * 72, PAGE_IMAGE_INCHES[1] * 72))
        )
        front_path, back_path = covers_dir / "front.jpg", covers_dir / "back.jpg"
        year = _trip_year(days)
        front = _cover_canvas(cover_size, trip_cover, title, subtitle, style, True,
                              dpi=args.dpi)
        back = _cover_canvas(cover_size, back_cover, title, subtitle, style, False,
                             dpi=args.dpi, map_days=selected_days, renderer=map_renderer)
        _save_jpeg(front, front_path, args.dpi)
        _save_jpeg(back, back_path, args.dpi)
        front.close()
        back.close()
        lap("Front and back covers")

        interior_pdf_pages = pdf_pages
        service_prefix = args.provider
        provider_label = dict(PROVIDERS)[args.provider]
        interior_pdf = output_dir / f"{service_prefix}-interior.pdf"
        bleed_pt = max(profile.interior_bleed_mm) * 72 / 25.4
        if not cover_only and profile.pdf_output:
            phase("pdf")
            _write_image_pdf(interior_pdf, interior_pdf_pages, title, bleed_pt)
            lap("Interior PDF")
        spine_text_mm = None
        spine_text = ""
        if args.provider in ("fotofabriek", "cewe"):
            spine_mm = (
                fotofabriek_profile_spine_width_mm(profile, book_pages)
                if args.provider == "fotofabriek"
                else cewe_spine_width_mm(profile, len(pdf_plan))
            )
            spine_text_mm = spine_mm
            phase("wrap")
            spine_text = _draw_cover_wrap(
                output_dir / f"{args.provider}-cover.pdf", profile, spine_mm,
                trip_cover, back_cover, title, subtitle, style, args.dpi, year,
                selected_days, map_renderer,
            )
            lap("Wrap-around cover")

        for path in temporary_pdf_images:
            path.unlink()
        page_count = book_pages
        order: list[str] = []
        checks = list(hint_notes)
        if MISSING_GLYPHS:
            shown = " ".join(sorted(MISSING_GLYPHS)[:20])
            checks.append(f"Some characters could not be printed (no font on this computer has them; "
                          f"they show as boxes): {shown}. Install a font for that script, then export again.")
        if BAD_COLOUR_PROFILES:
            names = sorted(path.name for path in BAD_COLOUR_PROFILES)
            checks.append(f"{len(names)} photo(s) have a colour profile that could not be used, so their "
                          f"colours are printed as if they were sRGB: " + ", ".join(names[:10])
                          + (", ..." if len(names) > 10 else ""))
        if cover_only:
            notes = [
                "AlbumMaker print album export (covers only)",
                f"Trip: {title}",
                f"Theme: {args.template}",
                *([f"The cover is sized for {page_count} interior pages. Generate it from the same "
                   "photos, content file and settings as the full export so the page count matches."]
                  if args.provider in ("fotofabriek", "cewe") else
                  [f"{provider_label} has no wrap-around cover file: only the standalone front and "
                   "back artwork is made. Choose the cover and binding in the provider's editor."]),
                "covers/front.jpg and covers/back.jpg: standalone cover artwork.",
            ]
        else:
            notes = [
                "AlbumMaker print album export",
                f"Trip: {title}",
                f"Theme: {args.template}",
                f"Visible favourite photos: {len(favourites)}",
                f"Pages: {page_count}",
                f"Lined notes pages added to meet {provider_label}'s page-count rules: "
                f"{page_count - designed_page_count - extra_pages}",
                f"Page image resolution: {args.dpi} DPI.",
                f"Map tiles: VersaTiles colorful vector style. {MAP_CREDIT}.",
                "Map tile rendering requires internet access; the rendered maps are included in these print pages.",
                "VersaTiles terms: https://versatiles.org/terms/ (public service; no uptime guarantee).",
                "pages/: high-resolution JPG interior pages.",
                "covers/front.jpg and covers/back.jpg: standalone cover artwork.",
            ]
            if profile.pdf_output:
                notes.append(
                    f"{service_prefix}-interior.pdf: single-page PDF interior; "
                    f"{pdf_points[0]:g} x {pdf_points[1]:g} pt per page"
                    + (f", with trim and bleed boxes ({bleed_pt:.1f} pt bleed)." if bleed_pt > 0 else ".")
                )
            elif args.provider in ("albelli", "smartphoto"):
                notes.append(
                    f"Page JPGs are sized for {profile.label}; the selected page size is "
                    f"{profile.page_mm[0]:g} × {profile.page_mm[1]:g} mm."
                )
                format_instruction = (
                    "and select the same book format and cover type there."
                    if args.provider == "smartphoto" else
                    "and select the same book size there."
                )
                order.extend([
                    f"Upload the numbered JPGs in pages/ to the {provider_label} online editor "
                    + format_instruction,
                    "Text and caption safe margins are scaled down for the smaller book sizes.",
                    *(["Ring (spiral) binding: the book has no spine, so no spine text is made. The rings "
                       "and their punched holes cover part of the bound edge of every page and of the "
                       "covers; AlbumMaker does not add extra margin for them, so check in the editor "
                       "preview that no text or important part of a photo sits close to that edge."]
                      if profile.cover_type == "spiral" else []),
                    "No provider-ready PDF or wrap-cover file is generated. Choose the cover and "
                    "binding in the provider's editor, then review its preview before ordering.",
                ])
            else:
                notes.append(
                    f"Page images match the {profile.page_mm[0]} × {profile.page_mm[1]} mm "
                    "CEWE/Fotofabriek page size."
                )
            # the soft photos get their own table; keep only the line with the lowest DPI
            checks.extend(_resolution_notes(resolution, min_dpi)[:1])
            if extra_pages:
                checks.append("Page numbers in the resolution report are book pages "
                             "(the leading blank page of a layflat book counts as page 1).")
        if args.provider == "fotofabriek":
            spine_mm = fotofabriek_profile_spine_width_mm(profile, page_count)
            order.extend([
                ("Fotofabriek PDF uploader: upload fotofabriek-cover.pdf with the interior you "
                 "already created." if cover_only else
                 "Fotofabriek PDF uploader: upload fotofabriek-interior.pdf and fotofabriek-cover.pdf."),
                f"Selected {profile.cover_type} format: {profile.label}; {page_count} pages; "
                f"{'layflat' if profile.first_page_left else 'standard'} spine width {spine_mm} mm.",
                *(["Layflat books start on a left page: the interior PDF has a blank first "
                   "page and a blank last page around the album pages, so its page count is "
                   f"{extra_pages} higher than the numbered JPGs in pages/."]
                  if extra_pages else []),
                "The PDF page sizes, bleed, and base cover dimensions match the Fotofabriek PDF uploader.",
                "Interior text is inset at least 20 mm from the trim edge; photos stay at least "
                f"{PHOTO_MARGIN_MM} mm inside it.",
                "Confirm the same product, paper type, and page count in the uploader before ordering.",
            ])
        elif args.provider == "cewe":
            spine_mm = cewe_spine_width_mm(profile, page_count)
            order.extend([
                "CEWE dimensions and spine widths come from CEWE Photobook Template Generator v0.1.24 (2020).",
                f"Selected CEWE format: {profile.label}; {page_count} pages; "
                f"template spine width {spine_mm:g} mm.",
                f"The archived CEWE template specifies page counts from {profile.min_pages} "
                f"to {profile.max_pages} in steps of {profile.page_increment}; the current CEWE catalog may differ.",
                "Paper and finish variants with different CEWE template profiles are not represented by this export.",
                "Direct PDF upload/import acceptance by CEWE has not been verified; confirm the current CEWE workflow before ordering.",
            ])
        if args.provider in ("fotofabriek", "cewe"):
            notes.append(f"{args.provider}-cover.pdf (and {args.provider}-cover.jpg): the wrap-around "
                         "cover with spine, sized for this page count.")
        notes.append(f"The back cover carries a QR code to AlbumMaker ({ALBUMMAKER_URL}).")
        if spine_text_mm is not None:
            if spine_text:
                notes.append(
                    f"The spine reads \"{spine_text}\" "
                    f"({spine_text_mm:.1f} mm wide). Spines shift by 1-2 mm when the book is "
                    "bound, so check how close the text sits to the spine edges.")
            else:
                notes.append(
                    f"The spine is only {spine_text_mm:.1f} mm wide, so it has no text "
                    f"(minimum {SPINE_TEXT_MIN_MM:g} mm). A thicker book (more pages) gets one.")
        order.extend([
            "smartphoto photobooks: https://www.smartphoto.be/nl/fotoboeken",
            "Albelli photo book sizes: https://www.albelli.nl/fotoboek-formaten",
            "Fotofabriek PDF uploader: https://www.fotofabriek.nl/faq/bestellen-via-pdf-uploader/",
            "CEWE photobook formats: https://www.cewe.be/nl/cewe-fotoboeken/",
        ])
        facts = [("Pages", str(page_count)), ("Favourite photos", str(len(favourites))),
                 ("Format", profile.label), ("Service", provider_label)]
        if spine_text_mm is not None:
            facts.append(("Spine", f"{spine_text_mm:.1f} mm"))
        write_report(output_dir, title=title, facts=facts, about=notes, checks=checks,
                     order=order, soft=soft_photos, minimum_dpi=min_dpi, timings=timings,
                     total_seconds=time.perf_counter() - started, page_seconds=page_seconds,
                     workers=_RENDER_WORKERS, page_offset=1 if extra_pages else 0)
        return len(favourites), page_count
    except BaseException:
        _clear_output(output_dir, created_output, first_new_folder)
        raise
    finally:
        renderers.close()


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
    parser.add_argument("--provider", choices=tuple(key for key, _ in PROVIDERS), default=None,
                        help="Print provider (default: the one saved for the trip in the editor, else fotofabriek).")
    parser.add_argument("--album-format", default=None,
                        help="Service-specific book size (defaults to the one saved for the trip in the editor "
                             "for that provider, else the provider's recommended format).")
    parser.add_argument("--dpi", type=int, default=DPI, help="Raster output resolution (default: 300 DPI).")
    parser.add_argument("--tz-offset", type=tz_offset_hours, default=None, help="Fixed UTC offset for video timestamps.")
    add_timezone_arg(parser)
    parser.add_argument("--no-dedupe", action="store_true", help="Keep exact duplicate files.")
    parser.add_argument("--no-live-photos", action="store_true", help="Do not pair Live Photo clips.")
    parser.add_argument("--cover-only", action="store_true",
                        help="Only create the cover files. The interior is planned (not drawn) "
                             "to learn the page count, so this is quick: use it to redo a cover "
                             "after the page count is known.")
    parser.add_argument("--min-dpi", type=int, default=200,
                        help="Warn about photos printed below this effective resolution "
                             "(default 200 DPI; 0 turns the warning off).")
    parser.add_argument("--spreads", choices=SPREAD_CHOICES, default=None,
                        help="How readily a panorama gets a double page across the fold: "
                             "off, few, some or many (default: the level saved for the trip, else some). "
                             "The level also caps the "
                             "number of such pages in the album.")
    parser.add_argument("--shared-highlights", action=argparse.BooleanOptionalAction, default=None,
                        help="Let other photos share the page of a photo marked Full page or "
                             "Spread when there is room; the marked photo stays the highlight "
                             "(default: the choice saved for the trip, else on). "
                             "--no-shared-highlights prints every such photo alone.")
    parser.add_argument("--reorder-for-spreads", action=argparse.BooleanOptionalAction, default=None,
                        help="A Spread photo must start on a left page. When that would leave a "
                             "blank lined page, let up to two other photos from the same day swap "
                             "places with it (default: the choice saved for the trip, else on). "
                             "--no-reorder-for-spreads keeps the pages in time order.")
    parser.add_argument("--index-cache", type=Path, metavar="FOLDER", default=None,
                        help="A folder where the photos' metadata and place names are remembered "
                             "between exports, so the next export does not read every photo again. "
                             "The live server uses the same folder (and the same file for a trip "
                             "with the same name). Photos that changed are read again.")
    parser.add_argument("--suggest-lines", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--find-books", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--no-auto-fit", dest="auto_fit", action="store_false",
                        help="Do not reduce panorama double pages to make the album fit the book's "
                             "page limit; fail instead.")
    parser.add_argument("--no-spreads", dest="spreads", action="store_const", const="off",
                        default=argparse.SUPPRESS, help="Same as --spreads off.")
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
