# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""GPS tracks (.gpx files from a watch, phone app or GPS logger).

A track is a list of positions with their UTC time. It does two things:

  - Photos and videos without a location (most cameras; some phones' videos)
    get one: the track's position at the moment they were taken.
  - The day maps draw the way actually travelled, and a day's distance is
    measured along it instead of from photo to photo.

Matching needs each photo's moment in UTC, but cameras record local clock
time. The UTC offset comes from the file where it says (EXIF OffsetTime, a
phone's GPS time stamp, an iPhone video's local time), else from the other
files of that day, else --timezone/--tz-offset, else the rest of the trip (TimeZones).
"""

from __future__ import annotations

import json
import re
import sys
from xml.parsers import expat
from array import array
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timedelta, timezone
from math import asin, cos, nan, radians, sin, sqrt
from statistics import median
from pathlib import Path
from typing import Optional

from .metadata import format_gps_display, valid_gps
from .model import route_distance_km
from .routeinfo import climb_m
from .scan import format_long_date, list_media_files
from .timezones import get_timezone
from .util import atomic_write_bytes

MAX_GAP_S = 10 * 60       # between two track points, a photo's position is interpolated ...
EDGE_S = 2 * 60           # ... and just before/after a stretch of track, its end point is used
BREAK_S = 15 * 60         # a longer pause in the recording starts a new line on the map
# A "jump" is a hop between two consecutive points that is far longer than the track suggests it
# should be (a GPS fix that went astray, a signal lost for a while and found again far away).
# Drawn as it is, it becomes a long straight line across the map, so the recording is cut there
# and the two parts are used as separate recordings.
JUMP_MIN_M = 1500         # a shorter hop is never a jump
JUMP_FACTOR = 25          # a hop this many times longer than the hops around it is a jump ...
JUMP_CONTEXT = 5          # ... where "around it" is this many hops on each side (needs at least 4 in all)
MAX_SPEED_KMH = 1000      # a hop that would need more than this (faster than an airliner) is a jump too
MAX_GPX_BYTES = 200_000_000

_TIME_RE = re.compile(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:[.,](\d+))?"
                      r"(Z|[+-]\d\d:?\d\d)?$")


def parse_gpx_time(text: str) -> Optional[float]:
    """A GPX <time> as a UTC timestamp (seconds). GPX times are UTC; a time
    without a zone is taken as UTC too, as the format requires."""
    m = _TIME_RE.match((text or "").strip())
    if not m:
        return None
    y, mo, d, h, mi, s, frac, zone = m.groups()
    try:
        t = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s), tzinfo=timezone.utc)
    except ValueError:
        return None
    ts = t.timestamp() + (float("0." + frac) if frac else 0.0)
    if zone and zone != "Z":
        sign = -1 if zone[0] == "-" else 1
        hh, mm = int(zone[1:3]), int(zone[-2:])
        ts -= sign * (hh * 3600 + mm * 60)
    return ts


def _refuse(*_):
    # GPX never needs a DTD, and this Python's XML parser would expand
    # entities defined in one (the "billion laughs" file)
    raise ValueError("it contains a DTD, which GPX files never need")


def read_gpx(path: Path, elevations: bool = False) -> list:
    """The track segments in one GPX file: [[(utc seconds, lat, lon), ...], ...].
    Route and track points without a time are skipped (they can't be matched).
    Read as a stream (expat), so a long recording isn't held as a tree. With ``elevations``
    each point also carries its <ele> in metres (None when it has none):
    (utc seconds, lat, lon, elevation)."""
    path = Path(path)
    if path.stat().st_size > MAX_GPX_BYTES:
        raise ValueError("it is too large")
    segments, current = [], []
    state = {"point": None, "text": None}

    def local(name):
        return name.rsplit(" ", 1)[-1]          # "namespace localname" -> localname

    def start(name, attrs):
        tag = local(name)
        if tag in ("trkpt", "rtept"):
            state["point"] = {"lat": attrs.get("lat"), "lon": attrs.get("lon")}
        elif tag in ("time", "ele") and state["point"] is not None:
            state["text"] = []

    def text(data):
        if state["text"] is not None:
            state["text"].append(data)

    def end(name):
        nonlocal current
        tag, point = local(name), state["point"]
        if tag in ("time", "ele") and state["text"] is not None:
            point[tag] = "".join(state["text"])
            state["text"] = None
        elif tag in ("trkpt", "rtept") and point is not None:
            try:
                lat, lon = float(point["lat"]), float(point["lon"])
            except (TypeError, ValueError):
                lat = lon = None
            t = parse_gpx_time(point.get("time"))
            if t is not None and lat is not None and valid_gps(lat, lon):
                if elevations:
                    try:
                        ele = float(point.get("ele"))
                        ele = ele if abs(ele) < 20000 else None     # 9999 and -9999 mean "no value" to some devices
                    except (TypeError, ValueError):
                        ele = None
                    current.append((t, lat, lon, ele))
                else:
                    current.append((t, lat, lon))
            state["point"] = None
        elif tag in ("trkseg", "rte"):
            if current:
                segments.append(current)
            current = []

    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = text
    # wherever it is in the file, and whatever the file's encoding
    parser.StartDoctypeDeclHandler = parser.EntityDeclHandler = _refuse
    with open(path, "rb") as f:
        try:
            parser.ParseFile(f)
        except expat.ExpatError as e:
            raise ValueError(f"not a readable GPX file ({e})") from None
    if current:
        segments.append(current)
    return segments


def _is_gpx(name: str) -> bool:
    return name.lower().endswith(".gpx")


def find_gpx_files(input_dir: Path, extra=(), exclude_dirs=()) -> list:
    """.gpx files in the photos folder (found like the photos are, skipping
    hidden and system folders) plus any given with --gpx (a file or folder)."""
    found = list_media_files(input_dir, exclude_dirs, quiet=True, want=_is_gpx)
    for p in extra:
        p = Path(p)
        if p.is_dir():
            found += list_media_files(p, quiet=True, want=_is_gpx)
        else:
            found.append(p)
    unique = {}
    for p in found:
        try:
            unique.setdefault(p.resolve(), p)
        except OSError:
            unique.setdefault(p, p)
    return sorted(unique.values())


def _distance_m(a: tuple, b: tuple) -> float:
    """Great-circle distance in metres between two (lat, lon) positions."""
    la1, lo1, la2, lo2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * 6_371_000 * asin(sqrt(h))


def split_at_jumps(points: list) -> tuple:
    """Cut a recording, [(utc seconds, lat, lon), ...] in time order, wherever consecutive points
    are a long way apart: [[...], [...]]. A hop is a jump when it is at least JUMP_MIN_M and either
    needs an impossible speed or is JUMP_FACTOR times longer than the hops around it (normal for
    the recording: a car's 1-minute hops are long but so are their neighbours, a walker's are
    short). A lone stray point between two jumps ends up as a piece of its own and is dropped.
    Returns (the pieces, how many cuts were made); without a jump the recording comes back whole."""
    n = len(points)
    if n < 2:
        return [points], 0
    hops = [_distance_m(points[i][1:], points[i + 1][1:]) for i in range(n - 1)]
    cuts = []
    for i, d in enumerate(hops):
        if d < JUMP_MIN_M:
            continue
        dt = points[i + 1][0] - points[i][0]
        if dt <= 0 or d / dt * 3.6 > MAX_SPEED_KMH:
            cuts.append(i + 1)
            continue
        around = hops[max(0, i - JUMP_CONTEXT):i] + hops[i + 1:i + 1 + JUMP_CONTEXT]
        if len(around) >= 4 and d > JUMP_FACTOR * median(around):
            cuts.append(i + 1)
    if not cuts:
        return [points], 0
    pieces = [points[a:b] for a, b in zip([0] + cuts, cuts + [n])]
    return [p for p in pieces if len(p) >= 2], len(cuts)


class _Recording:
    """One GPX segment: points in time order."""

    def __init__(self, points: list):
        points = sorted(points, key=lambda p: p[:3])
        self.t = [p[0] for p in points]
        self.pos = [(p[1], p[2]) for p in points]
        self.ele = [p[3] if len(p) > 3 else None for p in points]   # metres, where the file says


class Track:
    """Every recorded segment of every GPX file. Each is used on its own, so
    two devices recording at the same time (or one file given twice) never
    get their points mixed, and no position is made up across a gap in a
    recording. A recording with a long jump in it (see split_at_jumps) is
    used as separate recordings, so neither the map nor a photo's position
    crosses the jump."""

    def __init__(self, segments: list):
        seen, self.recordings, self.jumps = set(), [], 0
        for seg in segments:
            key = tuple(seg)
            if seg and key not in seen:          # the same track given twice counts once
                seen.add(key)
                pieces, cuts = split_at_jumps(sorted(seg, key=lambda p: p[:3]))
                self.jumps += cuts
                self.recordings += [_Recording(p) for p in pieces]

    def __len__(self):
        return sum(len(r.t) for r in self.recordings)

    def position_at(self, ts: float, max_gap: float = MAX_GAP_S, edge: float = EDGE_S) -> Optional[tuple]:
        """(lat, lon) at UTC time ts, or None when no recording says. Where
        several do, the one with a point closest in time wins."""
        best, best_gap = None, None
        for r in self.recordings:
            n = len(r.t)
            if ts < r.t[0] - edge or ts > r.t[-1] + edge:
                continue
            i = bisect_left(r.t, ts)
            if i < n and r.t[i] == ts:
                found, gap = r.pos[i], 0.0
            elif 0 < i < n and r.t[i] - r.t[i - 1] <= max_gap:
                f = (ts - r.t[i - 1]) / (r.t[i] - r.t[i - 1])
                (la, lo), (lb, lob) = r.pos[i - 1], r.pos[i]
                found, gap = (la + f * (lb - la), _lon_between(lo, lob, f)), min(ts - r.t[i - 1], r.t[i] - ts)
            else:
                gap, j = min((abs(ts - r.t[j]), j) for j in (i - 1, i) if 0 <= j < n)
                if gap > edge:
                    continue
                found = r.pos[j]
            if best_gap is None or gap < best_gap:
                best, best_gap = found, gap
        return best

    def stretches(self, start: float, end: float, with_elevation: bool = False) -> list:
        """The points from start (inclusive) to end (exclusive), per recording,
        split where it paused for more than BREAK_S. Points are (lat, lon), or
        (lat, lon, elevation or None) with ``with_elevation``."""
        out = []
        for r in self.recordings:
            lo, hi = bisect_left(r.t, start), bisect_left(r.t, end)   # end itself is the next day
            current = []
            for i in range(lo, hi):
                if current and r.t[i] - r.t[i - 1] > BREAK_S:
                    out.append(current)
                    current = []
                current.append((*r.pos[i], r.ele[i]) if with_elevation else r.pos[i])
            if current:
                out.append(current)
        return [s for s in out if len(s) >= 2]


def _lon_between(a: float, b: float, f: float) -> float:
    """The longitude a fraction f of the way from a to b, the short way round: across
    the antimeridian (179.99 to -179.99, Fiji) it stays near 180, not off Africa."""
    d = ((b - a + 180) % 360) - 180
    return ((a + f * d + 180) % 360) - 180


# ---------------------------------------------------------------- time zones

class TimeZones:
    """The UTC offset (minutes) to assume for a file that doesn't record its
    own: what the files of the same day say most often, else --timezone or
    --tz-offset, else what the whole trip says most often."""

    VOTERS = ("exif", "gps", "apple")   # files that state their offset

    def __init__(self, items: list, tz_offset_hours: Optional[float] = None,
                 timezone_name: Optional[str] = None):
        by_day, overall = {}, Counter()
        for it in items:
            if it.utc_offset is not None and it.utc_offset_src in self.VOTERS and not it.dt_is_fallback:
                by_day.setdefault(it.dt.strftime("%Y-%m-%d"), Counter())[it.utc_offset] += 1
                overall[it.utc_offset] += 1
        self.by_day = {k: c.most_common(1)[0][0] for k, c in by_day.items()}
        self.fixed = None if tz_offset_hours is None else int(round(tz_offset_hours * 60))
        self.zone = get_timezone(timezone_name) if timezone_name else None
        self.overall = overall.most_common(1)[0][0] if overall else None

    def for_day(self, date_key: str) -> Optional[int]:
        found = self.by_day.get(date_key)
        if found is not None:
            return found
        if self.zone:
            date = datetime.strptime(date_key, "%Y-%m-%d").date()
            return int(datetime.combine(date, datetime.min.time(), self.zone).utcoffset().total_seconds() // 60)
        return self.fixed if self.fixed is not None else self.overall

    def utc_timestamp(self, item) -> Optional[float]:
        """The moment `item` was taken, as a UTC timestamp, or None."""
        if item.dt_is_fallback:
            return None
        offset = item.utc_offset
        if offset is None:
            offset = self.by_day.get(item.dt.strftime("%Y-%m-%d"))
        if offset is None and self.zone:
            return item.dt.replace(tzinfo=self.zone).timestamp()
        if offset is None:
            offset = self.fixed if self.fixed is not None else self.overall
        if offset is None:
            return None
        return (item.dt - timedelta(minutes=offset)).replace(tzinfo=timezone.utc).timestamp()


def localize_utc_videos(items: list, tz_offset_hours: Optional[float] = None,
                        timezone_name: Optional[str] = None) -> int:
    """Videos that record only a UTC time (most Android phones, GoPro, DJI) were given this
    computer's offset when read, which puts them on the wrong day when the computer is in
    another zone than the trip was. Without --timezone or --tz-offset, move them into the
    zone the trip's own photos state: what the files of that day say most often, else what
    the whole trip says most often. Returns how many moved; nothing moves when no file
    states its offset."""
    if tz_offset_hours is not None or timezone_name:
        return 0
    zones = TimeZones(items)
    if zones.overall is None:
        return 0
    moved = 0
    for it in items:
        if it.utc_offset_src != "utc" or it.utc_offset is None or it.dt_is_fallback:
            continue
        utc = it.dt - timedelta(minutes=it.utc_offset)
        day = (utc + timedelta(minutes=zones.overall)).strftime("%Y-%m-%d")
        offset = zones.by_day.get(day, zones.overall)
        if offset != it.utc_offset:
            it.dt = utc + timedelta(minutes=offset)
            it.utc_offset = offset
            if "date_note" in it.detail:          # the Details panel's date, made from the old time
                it.detail["date_note"] = format_long_date(it.dt)
            moved += 1
    return moved


# ---------------------------------------------------------------- applying

GPX_CACHE_FORMAT = 1     # bump when read_gpx starts answering differently


class GpxCache:
    """The points read_gpx(elevations=True) found in each GPX file, kept between runs so an
    unchanged file (same path, size and modification time) is not parsed again.

    The file is one line of JSON listing the GPX files and their segment lengths, followed by
    the points as raw doubles (time, lat, lon, elevation; NaN for no elevation). It only
    holds numbers and names, so reading a damaged or foreign file can't run anything."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.entries = {}       # GPX path -> (size, mtime_ns, segments)
        self.used = set()
        self.dirty = False
        try:
            self._read()
        except FileNotFoundError:
            pass
        except Exception as e:      # cut short (EOFError), garbled, ...: it is only a cache, rebuilt as needed
            print(f"! ignoring unreadable GPX cache {self.path} ({e})", file=sys.stderr)
            self.entries = {}

    def _read(self):
        with open(self.path, "rb") as f:
            header = json.loads(f.readline())
            if header["format"] != GPX_CACHE_FORMAT or header["byteorder"] != sys.byteorder:
                return
            for name, size, mtime_ns, lengths in header["files"]:
                segments = []
                for n in lengths:
                    values = array("d")
                    values.fromfile(f, 4 * n) if n else None    # raises if cut short
                    segments.append([(t, la, lo, ele if ele == ele else None) for t, la, lo, ele
                                     in zip(values[0::4], values[1::4], values[2::4], values[3::4])])
                self.entries[name] = (size, mtime_ns, segments)

    def read(self, path: Path) -> list:
        """read_gpx(path, elevations=True), from the cache when the file is unchanged."""
        name = str(path)
        st = Path(path).stat()
        hit = self.entries.get(name)
        if hit is not None and hit[:2] == (st.st_size, st.st_mtime_ns):
            self.used.add(name)
            return hit[2]
        segments = read_gpx(path, elevations=True)
        self.entries[name] = (st.st_size, st.st_mtime_ns, segments)
        self.used.add(name)
        self.dirty = True
        return segments

    def save(self):
        stale = set(self.entries) - self.used
        for name in stale:
            del self.entries[name]
        if not (self.dirty or stale):
            return
        files, values = [], array("d")
        for name, (size, mtime_ns, segments) in self.entries.items():
            files.append([name, size, mtime_ns, [len(s) for s in segments]])
            for segment in segments:
                for t, la, lo, ele in segment:
                    values.extend((t, la, lo, nan if ele is None else ele))
        header = json.dumps({"format": GPX_CACHE_FORMAT, "byteorder": sys.byteorder, "files": files})
        try:
            atomic_write_bytes(self.path, header.encode("utf-8") + b"\n" + values.tobytes())
            self.dirty = False
        except OSError as e:
            print(f"! could not save the GPX cache {self.path}: {e}", file=sys.stderr)


def load_tracks(files: list, cache: Optional[GpxCache] = None) -> Optional[Track]:
    segments = []
    for f in files:
        try:
            got = cache.read(f) if cache else read_gpx(f, elevations=True)
        except (OSError, ValueError) as e:
            print(f"  ! skipping GPX file {f.name}: {e}", file=sys.stderr)
            continue
        if not got:
            print(f"  ! {f.name} has no track points with a time; skipped", file=sys.stderr)
        segments += got
    if cache:
        cache.save()
    track = Track(segments)
    if len(track):
        print(f"Read {len(track)} track point(s) from {len(files)} GPX file(s).")
        if track.jumps:
            print(f"  Cut the track at {track.jumps} long jump(s) between points, so the maps don't draw "
                  f"a straight line across them.")
    return track if len(track) else None


def locate_from_track(items: list, track: Track, zones: TimeZones, quiet: bool = False) -> int:
    """Give files without a location their position on the track. Returns how
    many got one; says so (unless `quiet`) when the time zone, not the track, was missing."""
    located = no_zone = 0
    for it in items:
        if it.has_gps or it.dt_is_fallback:
            continue
        ts = zones.utc_timestamp(it)
        if ts is None:
            no_zone += 1
            continue
        pos = track.position_at(ts)
        if pos is None:
            continue
        it.lat, it.lon = round(pos[0], 6), round(pos[1], 6)
        it.detail["gps_display"] = format_gps_display(it.lat, it.lon) + " (from GPX track)"
        located += 1
    if quiet:
        return located
    if located:
        print(f"Placed {located} file(s) without a location on the GPX track.")
    if no_zone:
        print(f"  {no_zone} file(s) without a location couldn't be matched to the GPX track: their "
              f"time zone is unknown. Pass --timezone or --tz-offset to say what it was.")
    return located


def simplify(points: list, tolerance_m: float) -> list:
    """Ramer-Douglas-Peucker: drop points that sit within tolerance_m of the
    line through their neighbours (iterative, so long tracks don't recurse)."""
    if len(points) < 3:
        return list(points)
    k = cos(radians(sum(p[0] for p in points) / len(points)))   # metres per degree of longitude shrink
    lon0 = points[0][1]

    def xy(p):
        # longitude relative to the first point, the short way round, so a track
        # crossing the antimeridian isn't measured as going round the world
        return (((p[1] - lon0 + 180) % 360) - 180) * 111_320 * k, p[0] * 110_540

    pts = [xy(p) for p in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    tol2 = tolerance_m ** 2
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        worst, worst_d2 = None, tol2
        for i in range(a + 1, b):
            px, py = pts[i]
            if length2 == 0:
                d2 = (px - ax) ** 2 + (py - ay) ** 2
            else:
                u = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
                d2 = (px - ax - u * dx) ** 2 + (py - ay - u * dy) ** 2
            if d2 > worst_d2:
                worst, worst_d2 = i, d2
        if worst is not None:
            keep[worst] = True
            stack += [(a, worst), (worst, b)]
    return [p for p, k_ in zip(points, keep) if k_]


def simplified_stretches(stretches: list, tolerance_m: float, max_points: int) -> list:
    """Each stretch simplified, coarser and coarser until all fit in max_points,
    with coordinates rounded to about a metre."""
    while True:
        out = [simplify(s, tolerance_m) for s in stretches]
        if sum(len(s) for s in out) <= max_points or tolerance_m > 5000:
            return [[[round(lat, 5), round(lon, 5)] for lat, lon in s] for s in out]
        tolerance_m *= 2


def attach_day_tracks(days: list, track: Track, zones: TimeZones,
                      tolerance_m: float = 8, max_points: int = 2000) -> int:
    """Set each real day's `track`: the part of the GPX track recorded on that
    local date. Returns how many days got one."""
    count = 0
    for d in days:
        if d.is_unknown:
            continue
        date = datetime.strptime(d.date_key, "%Y-%m-%d")
        zone_bounds = None
        if zones.zone:
            first = datetime.combine(date.date(), datetime.min.time(), zones.zone)
            last = datetime.combine((date + timedelta(days=1)).date(), datetime.min.time(), zones.zone)
            zone_bounds = first.timestamp(), last.timestamp()
            # The offset the day's own photos state wins when the zone never has it that day
            # (photos in Tokyo, --timezone Europe/Paris), as when placing photos
            # (TimeZones.utc_timestamp), so the track is cut where the photos' day ends. On a
            # DST day the zone has two offsets and its own 23- or 25-hour day is right.
            voted = zones.by_day.get(d.date_key)
            zone_offsets = {int(t.utcoffset().total_seconds() // 60) for t in (first, last)}
            if voted is not None and voted not in zone_offsets:
                zone_bounds = None
        if zone_bounds is not None:
            start, end = zone_bounds
        else:
            offset = zones.for_day(d.date_key)
            if offset is None:
                continue
            start = (date - timedelta(minutes=offset)).replace(tzinfo=timezone.utc).timestamp()
            end = start + 86400
        raw = track.stretches(start, end, with_elevation=True)
        stretches = [[(lat, lon) for lat, lon, _ele in s] for s in raw]
        if stretches:
            climbs = [climb_m([p[2] for p in s]) for s in raw]
            if any(c is not None for c in climbs):          # only where the file has elevations
                d.ascent_m = sum(c[0] for c in climbs if c)
                d.descent_m = sum(c[1] for c in climbs if c)
            fine = [simplify(s, tolerance_m) for s in stretches]   # GPS jitter would add phantom metres
            d.track_km = sum(route_distance_km(s) for s in fine)
            d.track = simplified_stretches(fine, tolerance_m, max_points)
            d.track_overview = simplified_stretches(d.track, 60, 300)   # for the homepage map
            count += 1
    return count


def apply_gpx(items: list, input_dir: Path, gpx_args=(), tz_offset: Optional[float] = None,
              exclude_dirs=(), timezone_name: Optional[str] = None, cache_file: Optional[Path] = None) -> tuple:
    """Find and read the GPX files, place unlocated files on the track.
    Returns (track or None, TimeZones), for attach_day_tracks once the
    days are known."""
    zones = TimeZones(items, tz_offset, timezone_name)
    files = find_gpx_files(input_dir, gpx_args, exclude_dirs)
    if not files:
        return None, zones
    track = load_tracks(files, GpxCache(cache_file) if cache_file else None)
    if track is not None:
        locate_from_track(items, track, zones)
    return track, zones
