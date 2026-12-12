# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Print-service album formats and their verified page dimensions."""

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
    page_increment: int = 2
    spine_widths_mm: tuple[tuple[int, float], ...] = ()
    pdf_output: bool = True


PROVIDERS = (
    ("blurb", "Blurb"),
    ("fotofabriek", "Fotofabriek"),
    ("cewe", "CEWE"),
    ("albelli", "Albelli"),
    ("smartphoto", "smartphoto"),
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


def _cewe_spine_table(
    ranges: tuple[tuple[int, int, float], ...]
) -> tuple[tuple[int, float], ...]:
    return tuple(
        (page_count, width_mm)
        for first, last, width_mm in ranges
        for page_count in range(first, last + 1, 4)
    )


_CEWE_HARDCOVER_SPINES = _cewe_spine_table((
    (26, 38, 7.0), (42, 54, 8.3), (58, 70, 9.6), (74, 86, 10.9),
    (90, 102, 12.2), (106, 118, 13.5), (122, 134, 14.8),
    (138, 150, 16.1), (154, 166, 17.4), (170, 178, 18.7),
))
_CEWE_SOFTCOVER_SPINES = _cewe_spine_table((
    (26, 38, 3.2), (42, 54, 4.6), (58, 70, 5.9), (74, 86, 7.3),
    (90, 102, 8.7), (106, 118, 10.1), (122, 134, 11.5),
    (138, 150, 12.9), (154, 154, 14.3),
))
_CEWE_COMPACT_HARDCOVER_SPINES = _cewe_spine_table((
    (26, 38, 7.0), (42, 54, 8.3), (58, 70, 9.6), (74, 74, 10.9),
))
_CEWE_COMPACT_SOFTCOVER_SPINES = _cewe_spine_table((
    (26, 38, 3.2), (42, 54, 4.6), (58, 70, 5.9), (74, 74, 7.3),
))
_CEWE_XXL_LANDSCAPE_SPINES = _cewe_spine_table((
    (26, 38, 8.6), (42, 54, 10.0), (58, 70, 11.3), (74, 86, 12.7),
    (90, 102, 14.0), (106, 118, 15.4), (122, 134, 16.8),
    (138, 150, 18.2), (154, 166, 19.6), (170, 178, 21.0),
))

# Dimensions and page/spine tables are from the CEWE Photobook Template
# Generator v0.1.24 (2020). Cover sizes include the template's hinge area.
_CEWE_FORMATS = (
    AlbumFormat(
        "compact-landscape-hardcover", "CEWE Compact liggend (19 × 15 cm) hardcover",
        page_mm=(190, 148), interior_bleed_mm=(3, 3),
        cover_mm=(397.5, 153), cover_hinge_mm=5, reference_spine_mm=7.5,
        min_pages=26, max_pages=74, page_increment=4,
        spine_widths_mm=_CEWE_COMPACT_HARDCOVER_SPINES,
    ),
    AlbumFormat(
        "medium-square-hardcover", "CEWE Medium vierkant (21 × 21 cm) hardcover",
        page_mm=(205, 205), interior_bleed_mm=(3, 3),
        cover_mm=(427.5, 210), cover_hinge_mm=5, reference_spine_mm=7.5,
        min_pages=26, max_pages=154, page_increment=4,
        spine_widths_mm=_CEWE_HARDCOVER_SPINES[:33],
    ),
    AlbumFormat(
        "large-portrait-hardcover", "CEWE Large staand (21 × 28 cm) hardcover",
        page_mm=(205, 270), interior_bleed_mm=(3, 3),
        cover_mm=(427.5, 275), cover_hinge_mm=5, reference_spine_mm=7.5,
        min_pages=26, max_pages=178, page_increment=4,
        spine_widths_mm=_CEWE_HARDCOVER_SPINES,
    ),
    AlbumFormat(
        "large-landscape-hardcover", "CEWE Large liggend (28 × 21 cm) hardcover",
        page_mm=(270, 205), interior_bleed_mm=(3, 3),
        cover_mm=(557.5, 210), cover_hinge_mm=5, reference_spine_mm=7.5,
        min_pages=26, max_pages=178, page_increment=4,
        spine_widths_mm=_CEWE_HARDCOVER_SPINES,
    ),
    AlbumFormat(
        "xl-square-hardcover", "CEWE XL vierkant (30 × 30 cm) hardcover",
        page_mm=(290, 290), interior_bleed_mm=(3, 3),
        cover_mm=(599.5, 296), cover_hinge_mm=6, reference_spine_mm=7.5,
        min_pages=26, max_pages=178, page_increment=4,
        spine_widths_mm=_CEWE_HARDCOVER_SPINES,
    ),
    AlbumFormat(
        "xxl-portrait-hardcover", "CEWE XXL staand (28 × 36 cm) hardcover",
        page_mm=(270, 356), interior_bleed_mm=(3, 3),
        cover_mm=(559.5, 362), cover_hinge_mm=6, reference_spine_mm=7.5,
        min_pages=26, max_pages=178, page_increment=4,
        spine_widths_mm=_CEWE_HARDCOVER_SPINES,
    ),
    AlbumFormat(
        "xxl-landscape-hardcover", "CEWE XXL liggend (38 × 29 cm) hardcover",
        page_mm=(382, 290), interior_bleed_mm=(3, 3),
        cover_mm=(786.6, 296), cover_hinge_mm=7, reference_spine_mm=8.6,
        min_pages=26, max_pages=178, page_increment=4,
        spine_widths_mm=_CEWE_XXL_LANDSCAPE_SPINES,
    ),
    AlbumFormat(
        "compact-landscape-softcover", "CEWE Compact liggend (19 × 15 cm) softcover",
        cover_type="softcover", page_mm=(190, 148), interior_bleed_mm=(3, 3),
        cover_mm=(383.2, 148), reference_spine_mm=3.2,
        min_pages=26, max_pages=74, page_increment=4,
        spine_widths_mm=_CEWE_COMPACT_SOFTCOVER_SPINES,
    ),
    AlbumFormat(
        "medium-square-softcover", "CEWE Medium vierkant (21 × 21 cm) softcover",
        cover_type="softcover", page_mm=(205, 205), interior_bleed_mm=(3, 3),
        cover_mm=(413.2, 205), reference_spine_mm=3.2,
        min_pages=26, max_pages=154, page_increment=4,
        spine_widths_mm=_CEWE_SOFTCOVER_SPINES[:33],
    ),
    AlbumFormat(
        "large-portrait-softcover", "CEWE Large staand (21 × 28 cm) softcover",
        cover_type="softcover", page_mm=(205, 270), interior_bleed_mm=(3, 3),
        cover_mm=(413.2, 270), reference_spine_mm=3.2,
        min_pages=26, max_pages=154, page_increment=4,
        spine_widths_mm=_CEWE_SOFTCOVER_SPINES,
    ),
    AlbumFormat(
        "large-landscape-softcover", "CEWE Large liggend (28 × 21 cm) softcover",
        cover_type="softcover", page_mm=(270, 205), interior_bleed_mm=(3, 3),
        cover_mm=(543.2, 205), reference_spine_mm=3.2,
        min_pages=26, max_pages=130, page_increment=4,
        spine_widths_mm=_CEWE_SOFTCOVER_SPINES[:27],
    ),
)

_ALBELLI_FORMATS = (
    AlbumFormat("large-landscape", "Large liggend (28 × 21 cm)",
                page_mm=(280, 210), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("small-square", "Small vierkant (10 × 10 cm)",
                page_mm=(100, 100), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("small-landscape", "Small liggend (13 × 10 cm)",
                page_mm=(130, 100), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("medium-landscape", "Medium liggend (20 × 15 cm)",
                page_mm=(200, 150), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("medium-portrait", "Medium staand (15 × 20 cm)",
                page_mm=(150, 200), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("medium-square", "Medium vierkant (15 × 15 cm)",
                page_mm=(150, 150), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("large-portrait", "Large staand (21 × 28 cm)",
                page_mm=(210, 280), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("large-square", "Large vierkant (21 × 21 cm)",
                page_mm=(210, 210), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("xl-landscape", "XL liggend (39 × 29 cm)",
                page_mm=(390, 290), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("xl-portrait", "XL staand (27 × 36 cm)",
                page_mm=(270, 360), min_pages=24, max_pages=120, pdf_output=False),
    AlbumFormat("xl-square", "XL vierkant (30 × 30 cm)",
                page_mm=(300, 300), min_pages=24, max_pages=120, pdf_output=False),
)

_SMARTPHOTO_FORMATS = (
    AlbumFormat("l-hardcover-landscape", "L liggend harde fotokaft (29.2 × 21 cm)",
                page_mm=(292, 210), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-softcover-landscape", "L liggend zachte fotokaft (28.3 × 20.3 cm)",
                cover_type="softcover", page_mm=(283, 203),
                min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-spiral-landscape", "L liggend spiraalbinding (28.3 × 20.3 cm)",
                cover_type="spiral", page_mm=(283, 203),
                min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("m-hardcover-landscape", "M liggend harde fotokaft (19 × 13.6 cm)",
                page_mm=(190, 136), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("m-softcover-landscape", "M liggend zachte fotokaft (18 × 13 cm)",
                cover_type="softcover", page_mm=(180, 130),
                min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("m-spiral-landscape", "M liggend spiraalbinding (18 × 13 cm)",
                cover_type="spiral", page_mm=(180, 130),
                min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("xl-hardcover-landscape", "XL liggend hardcover (38.95 × 28.1 cm)",
                page_mm=(389.5, 281), min_pages=20, max_pages=100, pdf_output=False),
)

_FORMATS = {
    "blurb": _BLURB_FORMATS,
    "fotofabriek": _FOTOFABRIEK_FORMATS,
    "cewe": _CEWE_FORMATS,
    "albelli": _ALBELLI_FORMATS,
    "smartphoto": _SMARTPHOTO_FORMATS,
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


def cewe_spine_width_mm(profile: AlbumFormat, page_count: int) -> float:
    """Return a CEWE template's exact spine width for a supported page count."""
    for supported_pages, width_mm in profile.spine_widths_mm:
        if supported_pages == page_count:
            return width_mm
    raise ValueError(
        f"CEWE does not list a spine width for {profile.label} at {page_count} pages."
    )
