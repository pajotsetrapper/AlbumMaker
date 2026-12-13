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
    # Layflat books start on a left page; the album is laid out for a right-hand
    # first page, so the export adds a blank page in front and one at the end.
    first_page_left: bool = False


# Services that take PDFs first, then the online editors that take JPG pages.
PROVIDERS = (
    ("fotofabriek", "Fotofabriek"),
    ("cewe", "CEWE"),
    ("albelli", "Albelli"),
    ("smartphoto", "smartphoto"),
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


def _spine_table(
    ranges: tuple[tuple[int, int, float], ...], step: int = 4
) -> tuple[tuple[int, float], ...]:
    return tuple(
        (page_count, width_mm)
        for first, last, width_mm in ranges
        for page_count in range(first, last + 1, step)
    )


_cewe_spine_table = _spine_table


# Spine widths of Fotofabriek's "Vlakliggend" (layflat) books on standard paper,
# from https://www.fotofabriek.nl/faq/rugdiktes/ (24-140 pages, even counts).
_FOTOFABRIEK_LAYFLAT_SPINES = (
    (24, 28, 10), (30, 42, 12), (44, 52, 14), (54, 66, 17), (68, 82, 20),
    (84, 90, 22), (92, 100, 24), (102, 114, 27), (116, 128, 30), (130, 140, 33),
)

# Interior pages equal the hardcover page sizes. Layflat covers are read from the
# Fotofabriek uploader (incl. 19 mm bleed, 24 pages, 10 mm spine); they are NOT the
# hardcover cover plus a fixed amount, so a new size must be read there. All eight
# sizes below were confirmed in the uploader.
def _fotofabriek_layflat(key: str, label: str, page_mm: tuple[float, float],
                         cover_mm: tuple[float, float]) -> AlbumFormat:
    return AlbumFormat(
        key, f"Vlakliggend {label}", cover_type="layflat", page_mm=page_mm,
        interior_bleed_mm=(3, 3), cover_mm=cover_mm, cover_bleed_mm=(19, 19),
        cover_hinge_mm=10, reference_spine_mm=10, min_pages=24, max_pages=140,
        spine_widths_mm=_spine_table(_FOTOFABRIEK_LAYFLAT_SPINES, 2),
        first_page_left=True,
    )


_FOTOFABRIEK_FORMATS += (
    _fotofabriek_layflat("a4-portrait-layflat", "A4 staand", (216, 303), (484, 342)),
    _fotofabriek_layflat("a4-landscape-layflat", "A4 liggend", (303, 216), (653, 253)),
    _fotofabriek_layflat("35x29-landscape-layflat", "35 × 29 cm liggend", (356, 296), (765, 335)),
    _fotofabriek_layflat("a5-portrait-layflat", "A5 staand", (154, 216), (361, 255)),
    _fotofabriek_layflat("a5-landscape-layflat", "A5 liggend", (216, 154), (477, 193)),
    _fotofabriek_layflat("30x30-square-layflat", "30 × 30 cm vierkant", (306, 306), (661, 343)),
    _fotofabriek_layflat("21x21-square-layflat", "21 × 21 cm vierkant", (216, 216), (483, 254)),
    _fotofabriek_layflat("15x15-square-layflat", "15 × 15 cm vierkant", (154, 154), (351, 193)),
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

# Sizes and page limits are from albelli.be's photo book overview: hardcover
# books take 24-160 pages and softcover books 24-60. Layflat ("platliggend premium")
# is offered for the large and XL sizes and for medium square (24-60 pages); it
# does not change the page size. Window-cover books (24-120 pages) use the large
# liggend page size and are chosen in the editor.
_ALBELLI_FORMATS = (
    AlbumFormat("large-landscape", "Large liggend (28 × 21 cm) hardcover",
                page_mm=(280, 210), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("large-landscape-layflat", "Large liggend (28 × 21 cm) platliggend",
                cover_type="layflat", page_mm=(280, 210), min_pages=24,
                max_pages=160, pdf_output=False),
    AlbumFormat("large-landscape-softcover", "Large liggend (28 × 21 cm) softcover",
                cover_type="softcover", page_mm=(280, 210), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("small-square", "Small vierkant (10 × 10 cm) softcover",
                cover_type="softcover", page_mm=(100, 100), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("small-landscape", "Small liggend (13 × 10 cm) hardcover",
                page_mm=(130, 100), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("medium-landscape", "Medium liggend (20 × 15 cm) hardcover",
                page_mm=(200, 150), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("medium-landscape-softcover", "Medium liggend (20 × 15 cm) softcover",
                cover_type="softcover", page_mm=(200, 150), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("medium-portrait", "Medium staand (15 × 20 cm) hardcover",
                page_mm=(150, 200), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("medium-square", "Medium vierkant (14 × 14 cm) hardcover",
                page_mm=(140, 140), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("medium-square-layflat", "Medium vierkant (14 × 14 cm) platliggend",
                cover_type="layflat", page_mm=(140, 140), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("medium-square-softcover", "Medium vierkant (14 × 14 cm) softcover",
                cover_type="softcover", page_mm=(140, 140), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("large-portrait", "Large staand (21 × 28 cm) hardcover",
                page_mm=(210, 280), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("large-portrait-layflat", "Large staand (21 × 28 cm) platliggend",
                cover_type="layflat", page_mm=(210, 280), min_pages=24,
                max_pages=160, pdf_output=False),
    AlbumFormat("large-portrait-softcover", "Large staand (21 × 28 cm) softcover",
                cover_type="softcover", page_mm=(210, 280), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("large-square", "Large vierkant (21 × 21 cm) hardcover",
                page_mm=(210, 210), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("large-square-layflat", "Large vierkant (21 × 21 cm) platliggend",
                cover_type="layflat", page_mm=(210, 210), min_pages=24,
                max_pages=160, pdf_output=False),
    AlbumFormat("large-square-softcover", "Large vierkant (21 × 21 cm) softcover",
                cover_type="softcover", page_mm=(210, 210), min_pages=24,
                max_pages=60, pdf_output=False),
    AlbumFormat("xl-landscape", "XL liggend (39 × 29 cm) hardcover",
                page_mm=(390, 290), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("xl-landscape-layflat", "XL liggend (39 × 29 cm) platliggend",
                cover_type="layflat", page_mm=(390, 290), min_pages=24,
                max_pages=160, pdf_output=False),
    AlbumFormat("xl-portrait", "XL staand (27 × 36 cm) hardcover",
                page_mm=(270, 360), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("xl-square", "XL vierkant (30 × 30 cm) hardcover",
                page_mm=(300, 300), min_pages=24, max_pages=160, pdf_output=False),
    AlbumFormat("xl-square-layflat", "XL vierkant (30 × 30 cm) platliggend",
                cover_type="layflat", page_mm=(300, 300), min_pages=24,
                max_pages=160, pdf_output=False),
)

# Sizes are as printed on the smartphoto.nl / smartphoto.ch configurator and
# technical-details pages (confirmed). They are the book sizes: the inner pages may
# be slightly smaller than the cover, and smartphoto publishes no page-level data. Hard covers (photo, leather, linen) share one size and
# always have lay-flat binding; soft and spiral books are glued or wire-o bound.
_SMARTPHOTO_FORMATS = (
    AlbumFormat("l-hardcover-landscape", "L liggend harde fotokaft (29.2 × 21 cm)",
                page_mm=(292, 210), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-softcover-landscape", "L liggend zachte fotokaft (28.3 × 20.3 cm)",
                cover_type="softcover", page_mm=(283, 203), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-spiral-landscape", "L liggend spiraalbinding (28.3 × 20.3 cm)",
                cover_type="spiral", page_mm=(283, 203), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-hardcover-portrait", "L staand harde fotokaft (22 × 28.1 cm)",
                page_mm=(220, 281), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-softcover-portrait", "L staand zachte fotokaft (21 × 27.5 cm)",
                cover_type="softcover", page_mm=(210, 275), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-spiral-portrait", "L staand spiraalbinding (21 × 27.5 cm)",
                cover_type="spiral", page_mm=(210, 275), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-hardcover-square", "L vierkant harde fotokaft (21 × 21.3 cm)",
                page_mm=(210, 213), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-softcover-square", "L vierkant zachte fotokaft (20.5 × 20.5 cm)",
                cover_type="softcover", page_mm=(205, 205), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("l-spiral-square", "L vierkant spiraalbinding (20.5 × 20.5 cm)",
                cover_type="spiral", page_mm=(205, 205), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("m-hardcover-landscape", "M liggend harde fotokaft (19 × 13.6 cm)",
                page_mm=(190, 136), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("m-softcover-landscape", "M liggend zachte fotokaft (18 × 13 cm)",
                cover_type="softcover", page_mm=(180, 130), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("m-spiral-landscape", "M liggend spiraalbinding (18 × 13 cm)",
                cover_type="spiral", page_mm=(180, 130), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("xl-hardcover-landscape", "XL liggend hardcover (38.95 × 28.1 cm)",
                page_mm=(389.5, 281), min_pages=20, max_pages=100, pdf_output=False),
    AlbumFormat("xl-hardcover-square", "XL vierkant hardcover (27.6 × 28.1 cm)",
                page_mm=(276, 281), min_pages=20, max_pages=100, pdf_output=False),
)

_COVER_ORDER = {"hardcover": 0, "softcover": 1, "layflat": 2, "spiral": 3}


def _dropdown_order(formats: tuple[AlbumFormat, ...]) -> tuple[AlbumFormat, ...]:
    """Group by cover type (hardcover, softcover, layflat, spiral), then small to
    large by page area; equal areas keep portrait before landscape."""
    def key(profile: AlbumFormat):
        width, height = profile.page_mm
        return (_COVER_ORDER.get(profile.cover_type, len(_COVER_ORDER)),
                round(width * height), width > height)
    return tuple(sorted(formats, key=key))


_FORMATS = {
    "fotofabriek": _dropdown_order(_FOTOFABRIEK_FORMATS),
    "cewe": _dropdown_order(_CEWE_FORMATS),
    "albelli": _dropdown_order(_ALBELLI_FORMATS),
    "smartphoto": _dropdown_order(_SMARTPHOTO_FORMATS),
}


# The format chosen when a service is selected, before the user picks another.
DEFAULT_FORMATS = {
    "fotofabriek": "a4-portrait",
    "cewe": "large-portrait-hardcover",
    "albelli": "large-landscape",
    "smartphoto": "l-hardcover-landscape",
}


SPREAD_CHOICES = ("off", "few", "some", "many")
SPREAD_LABELS = (("off", "Never"), ("few", "Few"), ("some", "Some"), ("many", "Many"))
COVER_LABELS = {"hardcover": "Hardcover", "softcover": "Softcover",
                "layflat": "Layflat (vlakliggend)", "spiral": "Spiral (rings)"}


def editor_print_options() -> dict:
    """What the editor's "Print album" panel offers: services, their formats and page limits.
    Layflat books start and end on a blank page that the album does not design, so their
    limits are given for the designed pages."""
    providers, formats = [], {}
    for key, label in PROVIDERS:
        providers.append([key, label + (" (PDF)" if provider_makes_pdf(key) else "")])
        formats[key] = [
            {"key": f.key, "label": f.label, "cover": COVER_LABELS.get(f.cover_type, f.cover_type),
             "minPages": f.min_pages - (2 if f.first_page_left else 0),
             "maxPages": f.max_pages - (2 if f.first_page_left else 0)}
            for f in formats_for_provider(key)]
    return {"providers": providers, "formats": formats,
            "spreads": [list(pair) for pair in SPREAD_LABELS], "defaults": dict(DEFAULT_FORMATS)}


def page_count_limits() -> dict:
    """The fewest and the most pages any print format accepts, for the editor's page counter."""
    formats = [fmt for key in DEFAULT_FORMATS for fmt in formats_for_provider(key)]
    return {"minPages": min(f.min_pages for f in formats), "maxPages": max(f.max_pages for f in formats),
            "maxPhotosPerPage": 6}


def formats_that_fit(designed_pages: int, current: Optional[AlbumFormat] = None,
                     per_service: int = 3) -> list[tuple[str, AlbumFormat]]:
    """Formats that take an album of ``designed_pages`` designed pages (a layflat book adds a
    blank page at each end), as (service, format) pairs: the current format's own service
    first, then the others. Within a service the ones like the current format (same cover,
    nearest size) come first, so the album changes as little as possible."""
    def area(profile: AlbumFormat) -> float:
        return profile.page_mm[0] * profile.page_mm[1]

    current_provider = next((key for key, _label in PROVIDERS
                             if current is not None and current in formats_for_provider(key)), None)
    keys = [key for key, _label in PROVIDERS]
    keys.sort(key=lambda key: key != current_provider)     # stable: the others keep their order
    found: list[tuple[str, AlbumFormat]] = []
    for key in keys:
        fitting = [f for f in formats_for_provider(key) if f is not current
                   and designed_pages + (2 if f.first_page_left else 0) <= f.max_pages]
        if current is not None:
            fitting.sort(key=lambda f: (f.cover_type != current.cover_type,
                                        abs(area(f) - area(current))))
        found.extend((key, f) for f in fitting[:per_service])
    return found


def provider_makes_pdf(provider: str) -> bool:
    """Whether the service's formats come with print-ready PDFs (otherwise only
    JPG pages for its online editor)."""
    return any(profile.pdf_output for profile in formats_for_provider(provider))


def formats_for_provider(provider: str) -> tuple[AlbumFormat, ...]:
    try:
        return _FORMATS[provider]
    except KeyError as exc:
        raise ValueError(f"Unknown print service: {provider}") from exc


def album_format(provider: str, format_key: str) -> AlbumFormat:
    for profile in formats_for_provider(provider):
        if profile.key == format_key:
            return profile
    available = ", ".join(profile.key for profile in formats_for_provider(provider))
    raise ValueError(
        f"Format {format_key!r} is not available for {provider}. Available formats: {available}."
    )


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


def fotofabriek_profile_spine_width_mm(profile: AlbumFormat, page_count: int) -> float:
    """Spine width for a Fotofabriek format: its own table (layflat) or the
    standard hardcover table plus the format's softcover adjustment."""
    if profile.spine_widths_mm:
        for supported_pages, width_mm in profile.spine_widths_mm:
            if supported_pages == page_count:
                return width_mm
        raise ValueError(
            f"Fotofabriek does not list a spine width for {profile.label} at "
            f"{page_count} pages (24-140, even counts)."
        )
    return fotofabriek_spine_width_mm(page_count) + profile.spine_adjustment_mm


def cewe_spine_width_mm(profile: AlbumFormat, page_count: int) -> float:
    """Return a CEWE template's exact spine width for a supported page count."""
    for supported_pages, width_mm in profile.spine_widths_mm:
        if supported_pages == page_count:
            return width_mm
    raise ValueError(
        f"CEWE does not list a spine width for {profile.label} at {page_count} pages."
    )
