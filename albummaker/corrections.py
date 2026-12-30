# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Corrections the user makes in the editor, kept in trip_content.json and
applied the same way by the live server, generate_site and the print album:

  "cameras": { "<camera>": {"clock_offset": <seconds>} }
      The camera's clock was this many seconds behind (positive) or ahead
      (negative): added to the time of every photo it took. "<camera>" is the
      make and model as the Details panel shows it ("Sony ILCE-7M3").
  "photos":  { "<path>": {"date": "2026-05-03T14:22:00"} }
      This file was taken at this local date and time (wins over the camera's).
  "photos":  { "<path>": {"location": [lat, lon]} }
      This file was taken here (wins over its own GPS and the GPX track).
  "days":    { "<date>": {"order": ["<path>", ...]} }
      The order of the day's photos. Files not listed (added later) go in by
      their time.

The photo files themselves are never changed."""

from __future__ import annotations

import json
from bisect import bisect_right
from datetime import datetime, timedelta
from typing import Optional

from .metadata import format_gps_display, valid_gps
from .scan import format_long_date

# a clock reset to 2000 on a 2030 trip is about 30 years off; anything far beyond is a typo
MAX_CLOCK_OFFSET_S = 60 * 366 * 24 * 3600
MIN_YEAR, MAX_YEAR = 1900, 2200
ORDER_MAX = 100_000


# ---------------------------------------------------------------- reading

def _photos(content: dict) -> dict:
    photos = content.get("photos")
    return photos if isinstance(photos, dict) else {}


def parse_local_datetime(value) -> Optional[datetime]:
    """A stored or typed local date and time ("2026-05-03T14:22", seconds optional), or None
    when it isn't one. A time zone written after it is ignored: it is clock time."""
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace(" ", "T", 1))
    except ValueError:
        return None
    dt = dt.replace(tzinfo=None, microsecond=0)
    return dt if MIN_YEAR <= dt.year <= MAX_YEAR else None


def parse_location(value) -> Optional[tuple]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    lat, lon = value
    if isinstance(lat, bool) or isinstance(lon, bool) or not all(isinstance(v, (int, float)) for v in (lat, lon)):
        return None
    if not valid_gps(lat, lon):
        return None
    return round(float(lat), 6), round(float(lon), 6)


def camera_clock_offsets(content: dict) -> dict:
    """{camera: seconds} for every camera with a (valid, non-zero) clock correction."""
    cameras = content.get("cameras")
    if not isinstance(cameras, dict):
        return {}
    out = {}
    for name, entry in cameras.items():
        if not isinstance(name, str) or not isinstance(entry, dict):
            continue
        s = entry.get("clock_offset")
        if isinstance(s, (int, float)) and not isinstance(s, bool) and s and abs(s) <= MAX_CLOCK_OFFSET_S:
            out[name] = int(s)
    return out


def photo_fix(content: dict, item) -> dict:
    """{"date": datetime or None, "location": (lat, lon) or None} set by hand for this file.
    The file's own entry wins over those of its byte-identical copies."""
    photos = _photos(content)
    entries = [e for e in (photos.get(k) for k in item.content_keys) if isinstance(e, dict)]
    date = next((d for e in entries if (d := parse_local_datetime(e.get("date"))) is not None), None)
    location = next((p for e in entries if (p := parse_location(e.get("location"))) is not None), None)
    return {"date": date, "location": location}


def day_order(content: dict, date_key: str) -> list:
    days = content.get("days")
    entry = days.get(date_key) if isinstance(days, dict) else None
    order = entry.get("order") if isinstance(entry, dict) else None
    return [r for r in order if isinstance(r, str)] if isinstance(order, list) else []


def corrections_signature(content: dict) -> str:
    """Everything in `content` that changes which day a file is on, its time, place or
    order. Two contents with the same signature group the trip the same way, so the live
    server only sorts the trip again when this changes."""
    photos = {rel: [e.get("date"), e.get("location")] for rel, e in _photos(content).items()
              if isinstance(e, dict) and ("date" in e or "location" in e)}
    days = content.get("days")
    orders = {k: e.get("order") for k, e in days.items()
              if isinstance(e, dict) and "order" in e} if isinstance(days, dict) else {}
    return json.dumps([content.get("cameras"), photos, orders], sort_keys=True, default=str)


# ---------------------------------------------------------------- applying

def format_offset(seconds: int) -> str:
    """+1 h 03 min, -12 s, +2 days 1 h ..."""
    sign = "-" if seconds < 0 else "+"
    s = abs(int(seconds))
    days, s = divmod(s, 86400)
    hours, s = divmod(s, 3600)
    minutes, s = divmod(s, 60)
    parts = []
    if days:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
    if hours:
        parts.append(f"{hours} h")
    if minutes:
        parts.append(f"{minutes:02d} min" if parts else f"{minutes} min")
    if s or not parts:
        parts.append(f"{s} s")
    return sign + " ".join(parts)


def clock_text(seconds: int) -> str:
    """The clock correction as the editor shows and accepts it: "+1:03:00", "-0:00:12",
    "+3d 0:00:00" ("" for none)."""
    if not seconds:
        return ""
    sign = "-" if seconds < 0 else "+"
    s = abs(int(seconds))
    days, s = divmod(s, 86400)
    hours, s = divmod(s, 3600)
    minutes, s = divmod(s, 60)
    return f"{sign}{f'{days}d ' if days else ''}{hours}:{minutes:02d}:{s:02d}"


def camera_summary(items, content: dict) -> list:
    """The trip's cameras for the editor's Camera clocks panel, most photos first:
    [{"name", "count", "offset" (seconds), "offset_text"}]. A camera with a correction but
    no photo left is listed too, so its correction can be cleared."""
    counts = {}
    for it in items:
        name = it.detail.get("camera") if it.media_type == "image" else None
        if name:
            counts[name] = counts.get(name, 0) + 1
    clocks = camera_clock_offsets(content)
    names = sorted(set(counts) | set(clocks), key=lambda n: (-counts.get(n, 0), n.lower()))
    return [{"name": n, "count": counts.get(n, 0), "offset": clocks.get(n, 0),
             "offset_text": clock_text(clocks.get(n, 0))} for n in names]


def apply_corrections(items: list, content: dict) -> dict:
    """Apply the camera clocks and the dates and locations set by hand (see the module
    docstring) to `items`, in place. Run after the UTC videos are put in the trip's zone and
    before the date check, the GPX track and the grouping into days.

    A corrected time is clock time where the photo was taken; the UTC offset the file states
    went with the wrong time, so it is dropped and the offset is taken from the other files
    of that day, as for a file that states none. Returns how many files each kind changed."""
    clocks = camera_clock_offsets(content)
    counts = {"camera": 0, "date": 0, "location": 0}
    for it in items:
        it.dt_fix, it.location_fix = "", False
        camera = it.detail.get("camera") if it.media_type == "image" else None
        shift = clocks.get(camera) if camera else None
        if shift and not it.dt_is_fallback:
            it.dt = it.dt + timedelta(seconds=shift)
            it.dt_fix = "camera"
            it.utc_offset, it.utc_offset_src = None, ""
            it.detail["date_note"] = f"{format_long_date(it.dt)} (camera clock corrected by {format_offset(shift)})"
            counts["camera"] += 1
        fix = photo_fix(content, it)
        if fix["date"] is not None:
            it.dt = fix["date"]
            it.dt_is_fallback = False
            it.dt_rejected = ""
            it.dt_fix = "manual"
            it.utc_offset, it.utc_offset_src = None, ""
            it.detail["date_note"] = f"{format_long_date(it.dt)} (set by hand)"
            counts["date"] += 1
        if fix["location"] is not None:
            it.lat, it.lon = fix["location"]
            it.location_fix = True
            it.detail["gps_display"] = format_gps_display(it.lat, it.lon) + " (set by hand)"
            counts["location"] += 1
    return counts


def report_corrections(counts: dict) -> None:
    parts = []
    if counts.get("camera"):
        parts.append(f"{counts['camera']} by a camera clock correction")
    if counts.get("date"):
        parts.append(f"{counts['date']} by a date set by hand")
    if counts.get("location"):
        parts.append(f"{counts['location']} by a location set by hand")
    if parts:
        print("Corrections from trip_content.json: " + ", ".join(parts) + ".")


def _order_index(item, positions: dict) -> Optional[int]:
    return next((positions[k] for k in item.content_keys if k in positions), None)


def apply_day_orders(days: list, content: dict) -> None:
    """Put each day's files in the order saved for it. A file missing from the saved order
    (added later) goes right after the listed file taken last before it, or first."""
    for d in days:
        d.custom_order = False
        order = day_order(content, d.date_key)
        if not order:
            continue
        positions = {}
        for i, rel in enumerate(order):
            positions.setdefault(rel, i)
        listed, unlisted = [], []
        for it in d.items:                  # (already in time order)
            idx = _order_index(it, positions)
            if idx is None:
                unlisted.append(it)
            else:
                listed.append((idx, it))
        if not listed:
            continue
        listed = [it for _, it in sorted(listed, key=lambda pair: pair[0])]
        by_time = sorted(range(len(listed)), key=lambda k: listed[k].dt)
        times = [listed[k].dt for k in by_time]
        head, after = [], {}
        for it in unlisted:
            pos = bisect_right(times, it.dt) - 1
            if pos < 0:
                head.append(it)
            else:
                after.setdefault(by_time[pos], []).append(it)
        merged = head
        for k, it in enumerate(listed):
            merged.append(it)
            merged.extend(after.get(k, ()))
        d.items = merged
        d.custom_order = True


# ---------------------------------------------------------------- editing

def _entry(content: dict, rel: str) -> dict:
    photos = content.get("photos")
    if not isinstance(photos, dict):
        photos = content["photos"] = {}
    entry = photos.get(rel)
    return dict(entry) if isinstance(entry, dict) else {}


def _store(content: dict, rel: str, entry: dict) -> None:
    if entry:
        content["photos"][rel] = entry
    else:
        content["photos"].pop(rel, None)


def set_photo_date(content: dict, rel: str, value: Optional[datetime], aliases=()) -> None:
    """Set (or with None clear) the date and time of a file. Stored on `rel` only: it is
    removed from the byte-identical copies, so they can never disagree."""
    for key in [rel, *[a for a in aliases if a != rel]]:
        entry = _entry(content, key)
        if key == rel and value is not None:
            entry["date"] = value.replace(microsecond=0).isoformat()
        else:
            entry.pop("date", None)
        _store(content, key, entry)


def set_photo_location(content: dict, rel: str, value: Optional[tuple], aliases=()) -> None:
    for key in [rel, *[a for a in aliases if a != rel]]:
        entry = _entry(content, key)
        if key == rel and value is not None:
            entry["location"] = [round(float(value[0]), 6), round(float(value[1]), 6)]
        else:
            entry.pop("location", None)
        _store(content, key, entry)


def set_camera_clock(content: dict, camera: str, seconds: int) -> None:
    """Set the clock correction of a camera (0 clears it)."""
    cameras = content.get("cameras")
    cameras = dict(cameras) if isinstance(cameras, dict) else {}
    entry = dict(cameras.get(camera)) if isinstance(cameras.get(camera), dict) else {}
    if seconds:
        entry["clock_offset"] = int(seconds)
    else:
        entry.pop("clock_offset", None)
    if entry:
        cameras[camera] = entry
    else:
        cameras.pop(camera, None)
    if cameras:
        content["cameras"] = cameras
    else:
        content.pop("cameras", None)


def set_day_order(content: dict, date_key: str, rels: Optional[list]) -> None:
    """Save the order of a day's files (None or [] goes back to time order)."""
    days = content.get("days")
    if not isinstance(days, dict):
        days = content["days"] = {}
    entry = days.get(date_key)
    entry = dict(entry) if isinstance(entry, dict) else {}
    if rels:
        entry["order"] = list(rels)
    else:
        entry.pop("order", None)
    days[date_key] = entry
