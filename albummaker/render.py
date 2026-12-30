# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""The pages: Jinja templates, CSS and JavaScript (real files in
albummaker/templates and albummaker/static), and the data that fills them. Both
scripts render the same pages; a SiteUrls subclass decides where links point."""

from __future__ import annotations

import functools
import hashlib
from typing import Optional

from jinja2 import Environment, FunctionLoader, StrictUndefined  # noqa: F401
from markupsafe import Markup  # noqa: F401

from .content import _text, day_text, photo_entry, print_choices, trip_title
from .corrections import camera_summary
from .model import DAY_COLORS, UNKNOWN_DAY_COLOR, DayGroup, MediaItem
from .offline import DEFAULT_TILE_URL
from .places import ATTRIBUTION as PLACES_ATTRIBUTION
from .routeinfo import format_route_info
from .print_formats import editor_print_options, page_count_limits
from .scan import format_long_date
from .site_templates import DEFAULT_TEMPLATE, template_info
from .util import read_resource, script_json

CSS = read_resource("static", "style.css")
WORLD_LAND_JSON = read_resource("static", "world_land.json").strip()
JS = read_resource("static", "script.js").replace("__WORLD_LAND__", WORLD_LAND_JSON)
# changes whenever the CSS or JS does: the live server puts it in the asset
# URLs, so browsers can cache them for good and still never see a stale copy
PREVIEW_IMAGE_SIZE = 1200    # the picture in a link preview: sharp, but small enough for chat apps to accept
ASSET_VERSION = hashlib.sha1((CSS + "\0" + JS).encode("utf-8")).hexdigest()[:12]


def _load_template(name: str):
    # "journal/day.html" is a file in a sub-folder of albummaker/templates
    return read_resource("templates", *name.split("/"))


_JINJA = Environment(loader=FunctionLoader(_load_template), autoescape=True)


# One layout per page type: index.html is the trip homepage, day.html a day page.
# (These three, CSS and JS above, and ASSET_VERSION are the "classic" template;
# get_template() gives the others.)
INDEX_TEMPLATE = _JINJA.get_template("index.html")
DAY_TEMPLATE = _JINJA.get_template("day.html")
LIBRARY_TEMPLATE = _JINJA.get_template("library.html")


class Template:
    """A site template, loaded: its three page layouts, and the stylesheet and
    script it serves (the shared ones plus the template's own additions).
    See albummaker/site_templates.py."""

    def __init__(self, name: str):
        self.info = template_info(name)
        self.name = self.info.name
        self.css = CSS
        self.js = JS
        for extra in self.info.css:
            self.css = self.css.rstrip("\n") + "\n\n" + read_resource("static", extra)
        for extra in self.info.js:
            self.js = self.js.rstrip("\n") + "\n\n" + read_resource("static", extra)
        self.asset_version = ASSET_VERSION if not (self.info.css or self.info.js) else hashlib.sha1(
            (self.css + "\0" + self.js).encode("utf-8")).hexdigest()[:12]
        prefix = self.info.folder + "/" if self.info.folder else ""
        self.index = _JINJA.get_template(prefix + "index.html")
        self.day = _JINJA.get_template(prefix + "day.html")
        self.library = _JINJA.get_template(prefix + "library.html")


@functools.lru_cache(maxsize=None)
def get_template(name: Optional[str] = None) -> Template:
    """The template called `name` (None: the default, see DEFAULT_TEMPLATE)."""
    return Template(name or DEFAULT_TEMPLATE)


class SiteUrls:
    """Where the pages link to. Each script subclasses this: generate_site
    links to files by relative path, album_server to its own routes.
    `from_index` is True for links on the homepage rather than a day page,
    which matters for relative paths."""
    footer = ""     # the line at the bottom of every page
    tile_url = DEFAULT_TILE_URL   # what the maps ask for; {z}/{x}/{y} are filled in by Leaflet
    api_base = ""                 # put before /api/... when the pages save an edit
    template = get_template(DEFAULT_TEMPLATE)   # the look of the pages (see site_templates.py)

    def library_href(self, from_index: bool) -> Optional[str]:
        """The page listing every trip, when this trip is part of a library."""
        return None

    def vendor_url(self, from_index: bool) -> Optional[str]:
        """Folder (ending in /) holding local copies of Leaflet and the fonts,
        or None to use the copies on the internet."""
        return None

    def hi_thumb(self, item: MediaItem, from_index: bool) -> Optional[str]:
        """The larger thumbnail the page may swap in where a screen can use
        more pixels (L/XL sizes, high-resolution displays), or None when
        there is no larger version."""
        return None

    def hero(self, item: MediaItem, from_index: bool) -> str:
        """A picture for a full-width banner: the large thumbnail if there is
        one, else the normal thumbnail (subclasses may do better)."""
        return self.hi_thumb(item, from_index) or self.thumb(item, from_index)

    def home(self, from_index: bool) -> str:
        raise NotImplementedError

    def assets_prefix(self, from_index: bool) -> str:
        raise NotImplementedError

    def day(self, date_key: str, from_index: bool) -> str:
        raise NotImplementedError

    def thumb(self, item: MediaItem, from_index: bool) -> str:
        raise NotImplementedError

    def display(self, item: MediaItem) -> str:
        raise NotImplementedError

    def download(self, item: MediaItem) -> str:
        raise NotImplementedError

    def live(self, item: MediaItem) -> str:
        """URL of item.live_clip (only called when there is one)."""
        raise NotImplementedError

    def asset(self, name: str, from_index: bool) -> str:
        """URL of style.css / script.js."""
        return f"{self.assets_prefix(from_index)}assets/{name}"

    def absolute(self, url: Optional[str]) -> Optional[str]:
        """`url` (a path on this site) with the site's address in front, or None when the
        address is not known. A static site is not told where it will be put online."""
        return None

    def preview_image(self, item: MediaItem) -> Optional[str]:
        """A picture for a link preview (a path, see absolute()), or None for no picture."""
        return None



def pick_cover(d: DayGroup, content: dict) -> MediaItem:
    """The day's cover: the one chosen in trip_content.json, else the first
    photo (not a video frame), else the first item. A chosen cover must match
    one of the item's paths exactly, so "IMG_1.jpg" never picks
    "phone/IMG_1.jpg"."""
    entry = content.get("days", {}).get(d.date_key)
    want = entry.get("cover") if isinstance(entry, dict) else None
    # no cover chosen for this day: the trip's cover, if it was taken that day
    for chosen in (want, content.get("cover")):
        if isinstance(chosen, str):
            for it in d.items:
                if chosen in it.content_keys:
                    return it
    for it in d.items:
        if it.media_type == "image":
            return it
    return d.items[0]


def social_meta(urls: SiteUrls, title: str, description: str, page: str,
                cover: Optional[MediaItem]) -> dict:
    """What the link-preview tags in the page head (templates/social_meta.html) say:
    what WhatsApp, iMessage and the like show when the page's link is pasted into a chat.
    `page` is the page's own path; the url and the image are None where the address is unknown."""
    return {"title": title, "description": description, "url": urls.absolute(page),
            "image": urls.absolute(urls.preview_image(cover)) if cover is not None else None}


def _places_credit(days: list) -> str:
    """GeoNames' licence asks for credit wherever its place names are shown."""
    return PLACES_ATTRIBUTION if any(it.place for d in days for it in d.items) else ""


def _day_ranks(days: list) -> dict:
    """1-based rank among *real* days only, so "Day 3 of 5" always means
    "day 3 of 5 actual trip days": the unknown-date bucket (if any)
    doesn't consume a number and isn't counted in that denominator."""
    ranks = {}
    for d in days:
        if not d.is_unknown:
            ranks[d.date_key] = len(ranks) + 1
    return ranks


def _day_title(d, content: dict, ranks: dict) -> tuple:
    """(title, description) for a day, with the default title filled in."""
    title, description = day_text(content, d.date_key)
    if d.is_unknown and not description:
        description = ("Photos and videos with no usable capture date, or with one that looked "
                       "wrong (the Details panel of each says which). They are kept together "
                       "here rather than being given a day they weren't taken on.")
    return title or ("Unsorted" if d.is_unknown else f"Day {ranks[d.date_key]}"), description


def trip_cover_item(days: list, content: dict) -> Optional[MediaItem]:
    """The trip's cover photo: the one chosen in trip_content.json, wherever it
    was taken, else the first day's cover. None for a trip without files."""
    real = [d for d in days if not d.is_unknown] or days
    want = content.get("cover")
    if isinstance(want, str) and want:
        for d in days:              # wherever it was taken, Unsorted included
            for it in d.items:
                if want in it.content_keys:
                    return it
    for d in real:
        if d.items:
            return pick_cover(d, content)
    return None


def _preview_items(d: DayGroup, cover: MediaItem, content: dict, count: int) -> list:
    """Up to `count` files for a day's card on the homepage: the cover first,
    then favorites, then photos spread over the rest of the day (hidden ones
    never; photos before videos)."""
    if count <= 0 or cover is None:
        return []
    rest = [it for it in d.items if it is not cover and not photo_entry(content, it)["hidden"]]
    rest = [it for it in rest if it.media_type == "image"] or rest
    want = count - 1
    chosen = [it for it in rest if photo_entry(content, it)["favorite"]][:want]
    others = [it for it in rest if not any(it is c for c in chosen)]
    need = min(want - len(chosen), len(others))
    if need > 0:
        step = len(others) / need
        chosen += [others[int(i * step + step / 2)] for i in range(need)]
    chosen.sort(key=lambda it: next(i for i, x in enumerate(d.items) if x is it))   # keep the day's order
    return [cover] + chosen


def _time_range(d: DayGroup) -> str:
    """'08:12 \u2013 19:40' from the day's first to last capture time ('' when unknown)."""
    if d.is_unknown or not d.items:
        return ""
    times = [it.dt for it in d.items if not it.dt_is_fallback]
    if not times:
        return ""
    first, last = min(times).strftime("%H:%M"), max(times).strftime("%H:%M")
    return first if first == last else f"{first} \u2013 {last}"


def build_index_context(days: list, content: dict, urls: SiteUrls, editable: bool = False) -> dict:
    """Template variables for the template's index page."""
    ranks = _day_ranks(days)
    previews = urls.template.info.previews
    summaries = []
    for d in days:
        title, desc = _day_title(d, content, ranks)
        rank = ranks.get(d.date_key)
        cover = pick_cover(d, content) if d.items else None
        summaries.append({
            "href": urls.day(d.date_key, from_index=True),
            "date_display": "Date unknown" if d.is_unknown else format_long_date(d.date_obj),
            "title": title,
            "excerpt": (desc[:110] + "\u2026") if len(desc) > 110 else desc,
            "cover": urls.thumb(cover, from_index=True) if cover else None,
            "cover_hi": urls.hi_thumb(cover, from_index=True) if cover else None,
            "photo_count": d.photo_count,
            "video_count": d.video_count,
            "color": UNKNOWN_DAY_COLOR if d.is_unknown else DAY_COLORS[(rank - 1) % len(DAY_COLORS)],
            "route": d.route,
            "track": d.track_overview,
            "places": d.places,
            "label": ("Unsorted" if d.is_unknown else f"Day {rank}") + f" \u2014 {d.date_key}",
            "is_unknown": d.is_unknown,
            "day_number": rank,
            "previews": [{"thumb": urls.thumb(it, from_index=True), "hi": urls.hi_thumb(it, from_index=True),
                          "video": it.media_type == "video"}
                         for it in _preview_items(d, cover, content, previews)],
            "time_range": _time_range(d),
            "hero": urls.hero(cover, from_index=True) if cover else None,
        })

    from .library import format_date_span     # (library imports this module, so not at the top)
    real = [d for d in days if not d.is_unknown]
    trip_cover = trip_cover_item(days, content)
    date_span = format_date_span(real[0].date_obj, real[-1].date_obj) if real else ""
    return dict(
        page_title=trip_title(content),
        social=social_meta(urls, trip_title(content), date_span or _text(content.get("subtitle")),
                           urls.home(from_index=True), trip_cover),
        library_href=urls.library_href(from_index=True),
        library_href_json=script_json(urls.library_href(from_index=True)),
        home_href=urls.home(from_index=True),
        assets_prefix=urls.assets_prefix(from_index=True),
        css_href=urls.asset("style.css", from_index=True),
        js_href=urls.asset("script.js", from_index=True),
        vendor=urls.vendor_url(from_index=True),
        tile_url_json=script_json(urls.tile_url),
        footer=urls.footer,
        title=trip_title(content),
        editable=editable,
        # the Camera clocks panel (editing only)
        cameras=camera_summary([it for d in days for it in d.items], content) if editable else [],
        raw_title=_text(content.get("title")).strip(),
        raw_subtitle=_text(content.get("subtitle")).strip(),
        api_base_json=script_json(urls.api_base),
        subtitle=_text(content.get("subtitle")),
        day_count=len(ranks),
        photo_count=sum(d.photo_count for d in days),
        video_count=sum(d.video_count for d in days),
        distance_km=round(sum(d.distance_km for d in days), 1),
        days=summaries,
        # (the maps don't need the homepage cards' extra photos)
        days_json=script_json([{k: v for k, v in s.items() if k not in ("previews", "time_range", "hero")} for s in summaries]),
        places_credit=_places_credit(days),
        date_span=date_span,
        place_count=len({p for d in days for p in d.places}),
        hero=urls.hero(trip_cover, from_index=True) if trip_cover else None,
    )


def build_day_context(days: list, i: int, content: dict, urls: SiteUrls,
                      editable: bool = False) -> dict:
    """Template variables for DAY_TEMPLATE, for days[i]."""
    ranks = _day_ranks(days)
    d = days[i]
    title, desc = _day_title(d, content, ranks)

    items_ctx, slides, route_thumbs, route_slide_indices = [], [], [], []
    for idx, it in enumerate(d.items):
        pe = photo_entry(content, it)
        item_ctx = {"thumb_url": urls.thumb(it, from_index=False), "media_type": it.media_type,
                    "live": it.live_clip is not None, "caption": pe["caption"],
                    "favorite": pe["favorite"], "hidden": pe["hidden"],
                    "layout": pe["layout"] if editable else "",
                    "hi_url": urls.hi_thumb(it, from_index=False),
                    # width / height, for layouts that fit photos into rows
                    "ratio": round(it.width / it.height, 3) if it.width and it.height else 1.5}
        if not d.is_unknown:
            # only show a time badge when it's a real capture time: a
            # file-modified fallback time isn't worth presenting as fact
            item_ctx["time_display"] = it.dt.strftime("%H:%M")
        items_ctx.append(item_ctx)

        slide = {
            "type": it.media_type,
            "display": urls.display(it),
            "time": None if d.is_unknown else it.dt.isoformat(),
            "lat": it.lat,
            "lon": it.lon,
            "detail": it.detail,
            "downloadUrl": urls.download(it),
        }
        slide["key"] = it.key   # what #p=... in a link points at
        slide["caption"] = pe["caption"]
        slide["favorite"] = pe["favorite"]
        slide["hidden"] = pe["hidden"]
        if editable:
            slide["rel"] = it.rel   # what edits are saved against; visitors never get it
            slide["layout"] = pe["layout"]   # print-album hint; editors only
            # for the date, camera clock and location editors (editors only)
            slide["edit_time"] = it.dt.replace(microsecond=0).isoformat()
            slide["dt_fix"] = it.dt_fix
            slide["location_fix"] = it.location_fix
            if it.media_type == "image" and it.detail.get("camera"):
                slide["camera"] = it.detail["camera"]
        if it.media_type == "video":
            slide["poster"] = urls.thumb(it, from_index=False)
        if it.live_clip is not None:
            slide["live"] = urls.live(it)
        slides.append(slide)

    # the day map's route only includes items with GPS, in the order they were taken (the
    # photos may be shown in an order set by hand), so its index doesn't line up with the
    # slides list: this records which slide each map point corresponds to, so clicking a
    # marker can open the right photo
    slide_of = {id(it): idx for idx, it in enumerate(d.items)}
    for it in d.by_time:
        if it.has_gps:
            route_thumbs.append(urls.thumb(it, from_index=False))
            route_slide_indices.append(slide_of[id(it)])

    # the print album counter (editing only): visible favourite photos in the whole trip
    trip_favorites = sum(
        1 for day in days for it in day.items
        if it.media_type == "image" and (pe := photo_entry(content, it))["favorite"] and not pe["hidden"]
    ) if editable else 0

    prev_day = days[i - 1] if i > 0 else None
    next_day = days[i + 1] if i < len(days) - 1 else None
    prev_href = urls.day(prev_day.date_key, from_index=False) if prev_day else None
    next_href = urls.day(next_day.date_key, from_index=False) if next_day else None

    def neighbour(day):
        """Title and cover of the previous/next day, for templates that show them."""
        if day is None:
            return "", None
        cover = pick_cover(day, content) if day.items else None
        return _day_title(day, content, ranks)[0], urls.thumb(cover, from_index=False) if cover else None
    prev_title, prev_cover = neighbour(prev_day)
    next_title, next_cover = neighbour(next_day)
    day_cover = pick_cover(d, content) if d.items else None

    return dict(
        page_title=f"{title} \u2014 {trip_title(content)}",
        social=social_meta(urls, f"{title} \u2014 {trip_title(content)}",
                           "" if d.is_unknown else format_long_date(d.date_obj),
                           urls.day(d.date_key, from_index=False), day_cover),
        library_href=urls.library_href(from_index=False),
        api_base_json=script_json(urls.api_base),
        home_href=urls.home(from_index=False),
        home_href_json=script_json(urls.home(from_index=False)),
        assets_prefix=urls.assets_prefix(from_index=False),
        css_href=urls.asset("style.css", from_index=False),
        js_href=urls.asset("script.js", from_index=False),
        vendor=urls.vendor_url(from_index=False),
        tile_url_json=script_json(urls.tile_url),
        footer=urls.footer,
        trip_title=trip_title(content),
        day_number=ranks.get(d.date_key),
        day_total=len(ranks),
        is_unknown=d.is_unknown,
        day_title=title,
        date_display="Date unknown" if d.is_unknown else format_long_date(d.date_obj),
        date_key=d.date_key,
        date_key_json=script_json(d.date_key),
        editable=editable,
        custom_order=d.custom_order,
        print_counter_json=script_json({
            "tripFavorites": trip_favorites, "tripCoverSet": bool(content.get("cover")),
            **page_count_limits(),
            # the "Print album" panel (editing only): the services and formats, and this trip's choice
            **({"options": editor_print_options(), "choice": print_choices(content)} if editable else {}),
        }),
        raw_title=day_text(content, d.date_key)[0],
        raw_description=day_text(content, d.date_key)[1],
        description=[p.strip() for p in desc.split("\n\n") if p.strip()],
        route=d.route,
        route_json=script_json(d.route),
        track=d.track,
        track_json=script_json(d.track),
        route_info_json=script_json(format_route_info(d.route_info) if d.route_info else ""),
        places=d.places,
        # offered to the editor for a day that has no title yet
        title_suggestion="" if day_text(content, d.date_key)[0] else " \u00b7 ".join(d.places),
        places_credit=_places_credit([d]),
        route_thumbs_json=script_json(route_thumbs),
        route_slide_indices_json=script_json(route_slide_indices),
        items=items_ctx,
        slides_json=script_json(slides),
        prev_href=prev_href,
        prev_href_json=script_json(prev_href),
        prev_label=prev_day.date_key if prev_day else "",
        next_href=next_href,
        next_href_json=script_json(next_href),
        next_label=next_day.date_key if next_day else "",
        prev_title=prev_title, prev_cover=prev_cover,
        next_title=next_title, next_cover=next_cover,
        hero=urls.hero(day_cover, from_index=False) if day_cover else None,
        photo_count=d.photo_count,
        video_count=d.video_count,
        distance_km=round(d.distance_km, 1),
        time_range=_time_range(d),
    )
