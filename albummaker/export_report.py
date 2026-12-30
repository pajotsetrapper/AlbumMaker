# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""EXPORT-INFO.html: what was exported, what to check before ordering, and how long it took."""

from __future__ import annotations

import re
from html import escape
from pathlib import Path
from urllib.parse import quote

from .util import atomic_write_text

REPORT_NAME = "EXPORT-INFO.html"

_STYLE = """
:root{color-scheme:light dark;--line:#8884;--warn:#d9820022;--ok:#2a9d4a22}
body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}
.cards{display:flex;flex-wrap:wrap;gap:.75rem}
.card{border:1px solid var(--line);border-radius:8px;padding:.6rem 1rem}
.card b{display:block;font-size:1.4rem}
.warn,.ok{padding:.75rem 1rem;border-radius:8px;background:var(--warn)}
.ok{background:var(--ok)}
table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid var(--line);padding:.3rem .6rem;text-align:left}
.num{text-align:right}
.pages{display:grid;grid-template-columns:repeat(auto-fill,minmax(9rem,1fr));gap:.75rem}
.pages img{width:100%;border:1px solid var(--line)}
li{margin:.3rem 0}
"""


def _text(value: str) -> str:
    """Escaped text, with web addresses turned into links."""
    # a " in the text must not end the href="..." attribute a link puts it in
    return re.sub(r"(https://[^\s<]*[^\s<.,)])", r'<a href="\1">\1</a>',
                  escape(value, quote=False).replace('"', "&quot;"))


def _list(lines: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{_text(line.strip())}</li>" for line in lines if line) + "</ul>"


def _table(head: tuple, rows: list[tuple]) -> str:
    """A table; every column after the first is right-aligned. Cells are HTML."""
    def row(cells, tag):
        return "<tr>" + "".join(
            f"<{tag}{' class=num' if index else ''}>{cell}</{tag}>"
            for index, cell in enumerate(cells)) + "</tr>"
    return "<table>" + row(head, "th") + "".join(row(cells, "td") for cells in rows) + "</table>"


def _page_link(book_page: int, offset: int) -> str:
    """A link to the JPG of a book page (``offset``: blank pages in front of it)."""
    return f'<a href="pages/page-{book_page - offset:03d}.jpg">{book_page}</a>'


def write_report(output_dir: Path, *, title: str, facts: list[tuple[str, str]],
                 about: list[str], checks: list[str], order: list[str],
                 soft: list[tuple[float, str, int]], minimum_dpi: int,
                 timings: list[tuple[str, float]], total_seconds: float,
                 page_seconds: dict[int, float], workers: int, page_offset: int = 0) -> Path:
    """Write the report next to the exported files and return its path. ``soft`` holds
    (DPI, file, book page) of the photos below ``minimum_dpi``, lowest first;
    ``page_seconds`` the drawing time of each numbered page JPG."""
    parts = [
        "<!doctype html><html lang=en><head><meta charset=utf-8>",
        '<meta name=viewport content="width=device-width,initial-scale=1">',
        f"<title>Export info: {escape(title)}</title><style>{_STYLE}</style></head><body>",
        f"<h1>{_text(title)}</h1><div class=cards>",
        *(f"<div class=card>{_text(label)}<b>{_text(value)}</b></div>" for label, value in facts),
        "</div><h2>Check before ordering</h2>",
    ]
    if soft:
        parts.append(f"<p class=warn>{len(soft)} photo(s) print below {minimum_dpi} DPI and may "
                     "look soft. Select a page number to look at it.</p>")
        parts.append(_table(("Photo", "DPI", "Page"), [
            (_text(name), f"{dpi:.0f}", _page_link(page, page_offset)) for dpi, name, page in soft]))
    elif page_seconds and minimum_dpi > 0:
        parts.append(f"<p class=ok>No photo prints below {minimum_dpi} DPI.</p>")
    parts.append(_list(checks))
    if order:
        parts.append("<h2>Ordering</h2>" + _list(order))

    parts.append("<h2>Performance</h2>")
    total = max(total_seconds, 1e-9)
    parts.append(_table(("Step", "Seconds", "Share"), [
        (_text(name), f"{seconds:.1f}", f"{seconds / total:.0%}") for name, seconds in timings
    ] + [("<b>Total</b>", f"<b>{total_seconds:.1f}</b>", "")]))
    if page_seconds:
        drawing = sum(page_seconds.values())
        slowest = sorted(page_seconds.items(), key=lambda pair: -pair[1])[:5]
        parts.append(f"<p>{len(page_seconds)} pages drawn, on average "
                     f"{drawing / len(page_seconds):.2f} s each, with up to {workers} at a time. "
                     "Times of pages drawn side by side overlap.</p><h3>Slowest pages</h3>")
        parts.append(_table(("Page", "Seconds"), [
            (_page_link(number + page_offset, page_offset), f"{seconds:.2f}")
            for number, seconds in slowest]))

    if page_seconds:
        parts.append("<h2>Pages</h2><div class=pages>")
        parts.extend(
            f'<a href="pages/{quote(name)}"><img loading=lazy src="pages/{quote(name)}" '
            f'alt="Page {number + page_offset}"><br>Page {number + page_offset}</a>'
            for number in sorted(page_seconds) for name in [f"page-{number:03d}.jpg"])
        parts.append("</div>")
    parts.append("<h2>About this export</h2>" + _list(about) + "</body></html>\n")
    path = output_dir / REPORT_NAME
    atomic_write_text(path, "\n".join(parts))
    return path
