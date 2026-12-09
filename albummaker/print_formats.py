# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Print-service album formats and their verified PDF dimensions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AlbumFormat:
    key: str
    label: str
    cover_type: str = "hardcover"
    page_points: Optional[tuple[float, float]] = None
    page_mm: Optional[tuple[float, float]] = None
    interior_bleed_mm: tuple[float, float] = (0, 0)
    cover_mm: Optional[tuple[float, float]] = None
    cover_bleed_mm: tuple[float, float] = (0, 0)
    cover_hinge_mm: float = 0
    reference_spine_mm: float = 0
    spine_adjustment_mm: int = 0
    min_pages: int = 0
    max_pages: Optional[int] = None


PROVIDERS = (
    ("blurb", "Blurb"),
    ("fotofabriek", "Fotofabriek"),
)

_BLURB_FORMATS = (
    AlbumFormat("10x8-landscape", "Standaard liggend (10 × 8 inch)",
                page_points=(693, 594), min_pages=20),
)

# Dimensions are the PDF uploader's page and cover sizes, including bleed. Cover
# dimensions use the 24-page spine width for their cover type.
_FOTOFABRIEK_FORMATS = (
    AlbumFormat("a4-portrait", "Hardcover A4 staand", page_mm=(216, 303),
                interior_bleed_mm=(3, 3), cover_mm=(477, 342),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("a4-landscape", "Hardcover A4 liggend", page_mm=(303, 216),
                interior_bleed_mm=(3, 3), cover_mm=(646, 253),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("35x29-landscape", "Hardcover 35 × 29 cm liggend", page_mm=(356, 296),
                interior_bleed_mm=(3, 3), cover_mm=(758, 335),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("29x35-portrait", "Hardcover 29 × 35 cm staand", page_mm=(296, 356),
                interior_bleed_mm=(3, 3), cover_mm=(642, 395),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("a5-portrait", "Hardcover A5 staand", page_mm=(154, 216),
                interior_bleed_mm=(3, 3), cover_mm=(354, 255),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("a5-landscape", "Hardcover A5 liggend", page_mm=(216, 154),
                interior_bleed_mm=(3, 3), cover_mm=(478, 193),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("a6-landscape", "Hardcover A6 liggend", page_mm=(154, 111),
                interior_bleed_mm=(3, 3), cover_mm=(358, 150),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("30x30-square", "Hardcover 30 × 30 cm vierkant", page_mm=(306, 306),
                interior_bleed_mm=(3, 3), cover_mm=(654, 343),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("21x21-square", "Hardcover 21 × 21 cm vierkant", page_mm=(216, 216),
                interior_bleed_mm=(3, 3), cover_mm=(478, 254),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("15x15-square", "Hardcover 15 × 15 cm vierkant", page_mm=(154, 154),
                interior_bleed_mm=(3, 3), cover_mm=(354, 193),
                cover_bleed_mm=(19, 19), cover_hinge_mm=10,
                reference_spine_mm=6, min_pages=24, max_pages=200),
    AlbumFormat("a4-portrait-softcover", "Softcover A4 staand",
                cover_type="softcover", page_mm=(216, 303),
                interior_bleed_mm=(3, 3), cover_mm=(429, 303),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("a4-landscape-softcover", "Softcover A4 liggend",
                cover_type="softcover", page_mm=(303, 216),
                interior_bleed_mm=(3, 3), cover_mm=(603, 216),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("a5-portrait-softcover", "Softcover A5 staand",
                cover_type="softcover", page_mm=(154, 216),
                interior_bleed_mm=(3, 3), cover_mm=(305, 216),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("a5-landscape-softcover", "Softcover A5 liggend",
                cover_type="softcover", page_mm=(216, 154),
                interior_bleed_mm=(3, 3), cover_mm=(429, 154),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("a6-landscape-softcover", "Softcover A6 liggend",
                cover_type="softcover", page_mm=(154, 111),
                interior_bleed_mm=(3, 3), cover_mm=(305, 111),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("30x30-square-softcover", "Softcover 30 × 30 cm vierkant",
                cover_type="softcover", page_mm=(306, 306),
                interior_bleed_mm=(3, 3), cover_mm=(609, 306),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("21x21-square-softcover", "Softcover 21 × 21 cm vierkant",
                cover_type="softcover", page_mm=(216, 216),
                interior_bleed_mm=(3, 3), cover_mm=(429, 216),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
    AlbumFormat("15x15-square-softcover", "Softcover 15 × 15 cm vierkant",
                cover_type="softcover", page_mm=(154, 154),
                interior_bleed_mm=(3, 3), cover_mm=(305, 154),
                cover_bleed_mm=(3, 3), reference_spine_mm=3,
                spine_adjustment_mm=-3, min_pages=24, max_pages=200),
)

_FORMATS = {
    "blurb": _BLURB_FORMATS,
    "fotofabriek": _FOTOFABRIEK_FORMATS,
}


def formats_for_provider(provider: str) -> tuple[AlbumFormat, ...]:
    try:
        return _FORMATS[provider]
    except KeyError as exc:
        raise ValueError(f"Unknown print service: {provider}") from exc


def album_format(provider: str, format_key: str) -> AlbumFormat:
    for profile in formats_for_provider(provider):
        if profile.key == format_key:
            return profile
    raise ValueError(f"Format {format_key!r} is not available for {provider}.")


def fotofabriek_spine_width_mm(page_count: int) -> int:
    """Return Fotofabriek's standard hardcover spine width for an even page count."""
    if page_count < 24 or page_count > 200 or page_count % 2:
        raise ValueError("Fotofabriek hardcover books require an even 24–200 pages.")
    ranges = (
        (24, 34, 6), (36, 46, 7), (48, 60, 8), (62, 70, 9),
        (72, 82, 10), (84, 98, 11), (100, 114, 12), (116, 126, 13),
        (128, 138, 14), (140, 154, 15), (156, 170, 16), (172, 186, 17),
        (188, 196, 18), (198, 200, 19),
    )
    for first, last, width in ranges:
        if first <= page_count <= last:
            return width
    raise ValueError(f"Fotofabriek does not list a hardcover spine for {page_count} pages.")
