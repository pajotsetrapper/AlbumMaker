# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Route facts shown on the maps: distance, climbing and descent.

They are optional and off by default (``--route-info``). Distance comes from the GPX track
(or from photo to photo); climbing and descent need elevations in the GPX file (``<ele>``),
so a day without them just shows no climb.
"""

from __future__ import annotations

from typing import Iterable, Optional, Sequence

ROUTE_INFO_ITEMS = ("distance", "ascent", "descent")
CLIMB_STEP_M = 3.0        # a rise or fall smaller than this is GPS noise, not climbing
SMOOTHING_POINTS = 5      # elevations are averaged over this many points before counting
MIN_ELEVATION_SHARE = 0.5 # a stretch counts only if this share of its points has an elevation


def parse_route_info(text) -> tuple:
    """The items asked for with ``--route-info``: "distance,ascent" (or "all", or "") as a
    tuple in a fixed order. Raises ValueError for anything else."""
    if isinstance(text, (tuple, list)):
        text = ",".join(text)
    words = [w.strip().lower() for w in str(text or "").replace(" ", ",").split(",") if w.strip()]
    if words in (["none"], ["off"]):
        words = []
    if "all" in words:
        words = list(ROUTE_INFO_ITEMS)
    unknown = [w for w in words if w not in ROUTE_INFO_ITEMS]
    if unknown:
        raise ValueError(f"unknown route info {', '.join(unknown)}; choose from "
                         f"{', '.join(ROUTE_INFO_ITEMS)} or all")
    return tuple(item for item in ROUTE_INFO_ITEMS if item in words)


def climb_m(elevations: Sequence[Optional[float]]) -> Optional[tuple]:
    """(ascent, descent) in metres along one stretch of recorded elevations, or None when too
    few of the points have one. The elevations are smoothed, and only rises and falls of at
    least CLIMB_STEP_M count, so a GPS that wobbles by a metre does not add up to a mountain."""
    known = [e for e in elevations if e is not None]
    if len(elevations) < 2 or len(known) < 2 or len(known) < MIN_ELEVATION_SHARE * len(elevations):
        return None
    half = SMOOTHING_POINTS // 2
    smooth = [sum(known[max(0, i - half):i + half + 1]) / len(known[max(0, i - half):i + half + 1])
              for i in range(len(known))]
    ascent = descent = 0.0
    reference = smooth[0]
    for value in smooth[1:]:
        if value - reference >= CLIMB_STEP_M:
            ascent += value - reference
            reference = value
        elif reference - value >= CLIMB_STEP_M:
            descent += reference - value
            reference = value
    return ascent, descent


def day_route_info(day, selection: Iterable[str]) -> dict:
    """The selected facts of a day that are known: {"distance": km, "ascent": m, "descent": m}."""
    out = {}
    for item in selection:
        if item == "distance":
            km = day.distance_km
            if km > 0:
                out["distance"] = km
        elif item == "ascent" and getattr(day, "ascent_m", None) is not None:
            out["ascent"] = day.ascent_m
        elif item == "descent" and getattr(day, "descent_m", None) is not None:
            out["descent"] = day.descent_m
    return out


def sum_route_info(infos: Iterable[dict]) -> dict:
    """Add up the facts of several days (a day without a fact adds nothing)."""
    total: dict = {}
    for info in infos:
        for key, value in (info or {}).items():
            total[key] = total.get(key, 0.0) + value
    return total


def format_route_info(info: dict) -> str:
    """"12.4 km · 450 m up · 380 m down": only what is in `info`, in a fixed order."""
    parts = []
    km = info.get("distance")
    if km:
        parts.append(f"{km:.0f} km" if km >= 100 else f"{km:.1f} km")
    if info.get("ascent") is not None:
        parts.append(f"{round(info['ascent']):,} m up".replace(",", " "))
    if info.get("descent") is not None:
        parts.append(f"{round(info['descent']):,} m down".replace(",", " "))
    return " \u00b7 ".join(parts)
