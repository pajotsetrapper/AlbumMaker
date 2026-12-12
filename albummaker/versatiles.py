# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Print-resolution maps rendered with the public VersaTiles vector tiles."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from importlib import resources
from pathlib import Path
from typing import Optional

from PIL import Image

from . import __version__
from .util import external_tool_env

_MAX_MERCATOR_LAT = 85.05112878
_TILE_SIZE = 512


def _node_executable() -> Path:
    if getattr(sys, "frozen", False):
        executable = Path(sys._MEIPASS) / "bin" / ("node.exe" if os.name == "nt" else "node")
    else:
        executable = (
            Path(__file__).resolve().parents[1]
            / "node_modules" / "node" / "bin"
            / ("node.exe" if os.name == "nt" else "node")
        )
        if not executable.is_file():
            found = shutil.which("node")
            executable = Path(found) if found else Path()
    if not executable.is_file():
        raise ValueError(
            "VersaTiles print maps need Node.js 22 or later. Install Node.js and "
            "the project dependencies with `npm ci`, then retry the export."
        )
    try:
        result = subprocess.run(
            [str(executable), "--version"], check=True, capture_output=True,
            text=True, timeout=10, env=external_tool_env(),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Could not check the bundled Node.js runtime: {exc}") from exc
    version = result.stdout.strip().lstrip("v").split(".", 1)[0]
    if not version.isdigit() or int(version) < 22:
        raise ValueError(
            f"VersaTiles print maps need Node.js 22 or later; found {result.stdout.strip()!r}."
        )
    return executable


def check_renderer_runtime() -> None:
    executable = _node_executable()
    root = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    try:
        subprocess.run(
            [
                str(executable), "--input-type=module", "-e",
                "import('@versatiles/png-renderer')",
            ],
            check=True, cwd=root, capture_output=True, text=True, timeout=30,
            env=external_tool_env(),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"The bundled VersaTiles print-map renderer is not ready: {exc}") from exc


def _mercator_y(latitude: float) -> float:
    latitude = max(-_MAX_MERCATOR_LAT, min(_MAX_MERCATOR_LAT, latitude))
    radians = math.radians(latitude)
    return (1 - math.asinh(math.tan(radians)) / math.pi) / 2


def _check_points(points: list[tuple[float, float]]) -> None:
    if not points:
        raise ValueError("A map view needs at least one GPS point.")
    for latitude, longitude in points:
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            raise ValueError("GPS coordinates for print maps must be finite numbers.")
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValueError("GPS coordinates for print maps are outside valid latitude/longitude ranges.")


def _padded_extent(points: list[tuple[float, float]]):
    """Padded extent of the points in world units (0-1): center and spans."""
    sin_lon = sum(math.sin(math.radians(lon)) for _, lon in points)
    cos_lon = sum(math.cos(math.radians(lon)) for _, lon in points)
    center_lon = math.degrees(math.atan2(sin_lon, cos_lon))
    longitudes = [
        center_lon + (lon - center_lon + 180) % 360 - 180
        for _, lon in points
    ]
    xs = [(longitude + 180) / 360 for longitude in longitudes]
    ys = [_mercator_y(latitude) for latitude, _ in points]

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 0.03 / 360)
    span_y = max(max_y - min_y, 0.00008)
    pad_x, pad_y = span_x * 0.13, span_y * 0.13
    span_x += pad_x * 2
    span_y += pad_y * 2
    return (min_x + max_x) / 2, (min_y + max_y) / 2, span_x, span_y


def _map_view(
    points: list[tuple[float, float]], width: int, height: int
) -> tuple[float, float, float]:
    _check_points(points)
    if width <= 0 or height <= 0:
        raise ValueError("Map dimensions must be positive.")
    center_x, center_y, span_x, span_y = _padded_extent(points)
    center_lon = center_x * 360 % 360 - 180
    center_lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * center_y))))
    zoom = min(
        math.log2(width / (_TILE_SIZE * span_x)),
        math.log2(height / (_TILE_SIZE * span_y)),
    )
    return center_lon, center_lat, max(0.0, min(17.0, zoom))


# --- route and marker preparation -------------------------------------------

def _xy(point: tuple[float, float], center_lon: float) -> tuple[float, float]:
    lon = center_lon + (point[1] - center_lon + 180) % 360 - 180
    return (lon + 180) / 360, _mercator_y(point[0])


def _simplify(points: list[tuple[float, float]], tolerance: float,
              center_lon: float) -> list[tuple[float, float]]:
    """Ramer-Douglas-Peucker on the map plane; drops jitter, keeps the shape."""
    if len(points) < 3:
        return list(points)
    xy = [_xy(point, center_lon) for point in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = xy[first], xy[last]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        far, far_index = 0.0, -1
        for index in range(first + 1, last):
            px, py = xy[index]
            if length == 0:
                distance = math.hypot(px - x1, py - y1)
            else:
                distance = abs(dy * (px - x1) - dx * (py - y1)) / length
            if distance > far:
                far, far_index = distance, index
        if far > tolerance and far_index > 0:
            keep[far_index] = True
            stack.extend([(first, far_index), (far_index, last)])
    return [point for point, kept in zip(points, keep) if kept]


def _great_circle(a: tuple[float, float], b: tuple[float, float],
                  step_degrees: float = 2.0) -> list[tuple[float, float]]:
    """Points along the great circle from a to b (both ends included)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    v1 = (math.cos(lat1) * math.cos(lon1), math.cos(lat1) * math.sin(lon1), math.sin(lat1))
    v2 = (math.cos(lat2) * math.cos(lon2), math.cos(lat2) * math.sin(lon2), math.sin(lat2))
    dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(v1, v2))))
    angle = math.acos(dot)
    steps = int(math.degrees(angle) / step_degrees)
    if steps < 1 or math.sin(angle) < 1e-9:
        return [a, b]
    result = [a]
    for index in range(1, steps + 1):
        t = index / (steps + 1)
        k1 = math.sin((1 - t) * angle) / math.sin(angle)
        k2 = math.sin(t * angle) / math.sin(angle)
        x, y, z = (k1 * p + k2 * q for p, q in zip(v1, v2))
        result.append((math.degrees(math.atan2(z, math.hypot(x, y))),
                       math.degrees(math.atan2(y, x))))
    result.append(b)
    return result


def _prepare_track(track: list[tuple[float, float]], center_lon: float,
                   unit: float) -> list[tuple[float, float]]:
    cleaned = _simplify(track, unit * 0.004, center_lon)
    result: list[tuple[float, float]] = []
    for point in cleaned:
        if result and _angle_between(result[-1], point) > _ARC_FROM_DEGREES:
            result.extend(_great_circle(result[-1], point)[1:])
        else:
            result.append(point)
    return result


_ARC_FROM_DEGREES = 8.0


def _angle_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dot = (math.sin(lat1) * math.sin(lat2)
           + math.cos(lat1) * math.cos(lat2) * math.cos(lon2 - lon1))
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


def _cluster(points: list[tuple[float, float]], center_lon: float,
             cell: float) -> list[tuple[float, float]]:
    """Merge markers closer than ``cell`` (world units) into one at their mean."""
    groups: dict[tuple[int, int], list[tuple[float, float]]] = {}
    for point in points:
        x, y = _xy(point, center_lon)
        groups.setdefault((int(x // cell), int(y // cell)), []).append(point)
    clustered = []
    for group in groups.values():
        clustered.append((sum(p[0] for p in group) / len(group),
                          _mean_longitude([p[1] for p in group])))
    return clustered


def _mean_longitude(values: list[float]) -> float:
    sin_sum = sum(math.sin(math.radians(v)) for v in values)
    cos_sum = sum(math.cos(math.radians(v)) for v in values)
    return math.degrees(math.atan2(sin_sum, cos_sum))


def prepare_map(tracks: list[list[tuple[float, float]]],
                photo_points: list[tuple[float, float]]):
    """Clean up a map's data before drawing.

    Returns (tracks, markers, points): the route without GPS jitter and with long
    legs bent along the great circle (as flights are), photo markers merged where
    they would overlap, and every point the view has to show.
    """
    raw = photo_points + [point for track in tracks for point in track]
    if not raw:
        return [], [], []
    _check_points(raw)
    center_x, _center_y, span_x, span_y = _padded_extent(raw)
    center_lon = center_x * 360 % 360 - 180
    unit = max(span_x, span_y)
    prepared = [_prepare_track(track, center_lon, unit) for track in tracks if len(track) >= 2]
    markers = _cluster(photo_points, center_lon, unit * 0.022)
    points = markers + [point for track in prepared for point in track]
    return prepared, markers, points or raw


def map_aspect(tracks: list[list[tuple[float, float]]],
               photo_points: list[tuple[float, float]]) -> Optional[float]:
    """Width / height of the area the map has to show (None without GPS data)."""
    _tracks, _markers, points = prepare_map(tracks, photo_points)
    if not points:
        return None
    _cx, _cy, span_x, span_y = _padded_extent(points)
    return span_x / span_y


STYLE_URL = "https://tiles.versatiles.org/assets/styles/colorful/style.json"


class VersaTilesRenderer:
    @staticmethod
    def preflight(timeout: float = 15) -> None:
        """Fail early, with a clear message, when maps cannot be drawn: the bundled
        Node.js renderer must start and the map service must be reachable."""
        check_renderer_runtime()
        request = urllib.request.Request(
            STYLE_URL, headers={"User-Agent": f"AlbumMaker/{__version__}"})
        try:
            with urllib.request.urlopen(request, timeout=timeout):
                pass
        except (OSError, ValueError) as exc:
            raise ValueError(
                "The print maps need internet access, but the VersaTiles map service could not "
                f"be reached ({exc}). Check your connection and try again."
            ) from exc

    def __init__(self) -> None:
        self._process: Optional[subprocess.Popen] = None
        self._stderr = tempfile.TemporaryFile()
        self._script_context = resources.as_file(
            resources.files("albummaker").joinpath("static", "versatiles_renderer.mjs")
        )
        self._script = Path(self._script_context.__enter__())

    def __enter__(self) -> VersaTilesRenderer:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

    def _start(self) -> None:
        if self._process is not None:
            return
        executable = _node_executable()
        env = external_tool_env() or dict(os.environ)
        env["ALBUMMAKER_USER_AGENT"] = f"AlbumMaker/{__version__} (https://github.com/pajotsetrapper/AlbumMaker)"
        try:
            self._process = subprocess.Popen(
                [str(executable), str(self._script)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._stderr,
                text=True, encoding="utf-8", bufsize=1, env=env,
            )
        except OSError as exc:
            raise ValueError(f"Could not start the VersaTiles map renderer: {exc}") from exc

    def _renderer_error(self, message: str) -> ValueError:
        self._stderr.flush()
        self._stderr.seek(0)
        detail = self._stderr.read().decode("utf-8", errors="replace").strip()
        if detail:
            message = f"{message} ({detail})"
        return ValueError(f"VersaTiles print map rendering failed: {message}")

    def render(
        self,
        width_px: int,
        height_px: int,
        dpi: int,
        tracks: list[list[tuple[float, float]]],
        photo_points: list[tuple[float, float]],
        style,
    ) -> Image.Image:
        tracks, photo_points, points = prepare_map(tracks, photo_points)
        center_lon, center_lat, zoom = _map_view(
            points, round(width_px * 96 / dpi), round(height_px * 96 / dpi)
        )
        scale = dpi / 96
        output_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        output_path = Path(output_file.name)
        output_file.close()
        request = {
            "lon": center_lon,
            "lat": center_lat,
            "zoom": zoom,
            "width": round(width_px / scale),
            "height": round(height_px / scale),
            "scale": scale,
            "tracks": tracks,
            "photoPoints": photo_points,
            "routeColor": style.route,
            "routeWidth": max(4, width_px // 220),
            "markerColor": style.accent,
            "markerOutline": style.panel,
            "markerRadius": max(5, width_px // 150),
            "markerOutlineWidth": max(2, max(5, width_px // 150) // 3),
            "output": str(output_path),
        }
        try:
            self._start()
            assert self._process is not None and self._process.stdin is not None
            assert self._process.stdout is not None
            self._process.stdin.write(json.dumps(request, allow_nan=False) + "\n")
            self._process.stdin.flush()
            response_line = self._process.stdout.readline()
            if not response_line:
                raise self._renderer_error("The renderer exited without returning a map.")
            try:
                response = json.loads(response_line)
            except json.JSONDecodeError as exc:
                raise self._renderer_error(f"The renderer returned an invalid response: {exc}") from exc
            if not response.get("ok"):
                raise self._renderer_error(str(response.get("error", "unknown renderer error")))
            with Image.open(output_path) as rendered:
                return rendered.convert("RGB")
        except (OSError, BrokenPipeError) as exc:
            raise self._renderer_error(str(exc)) from exc
        finally:
            try:
                output_path.unlink()
            except FileNotFoundError:
                pass

    def close(self) -> None:
        if self._process is not None:
            if self._process.stdin is not None:
                self._process.stdin.close()
            try:
                self._process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self._process.terminate()
                try:
                    self._process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait()
            self._process = None
        self._stderr.close()
        self._script_context.__exit__(None, None, None)
