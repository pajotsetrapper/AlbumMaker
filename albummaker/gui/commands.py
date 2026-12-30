# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Translate GUI settings to the existing AlbumMaker CLI arguments."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Optional

from ..site_templates import DEFAULT_TEMPLATE, effective_library_template
from ..routeinfo import parse_route_info
from .settings import expand_user


def _command_prefix(python: str, subcommand: str) -> list[str]:
    if getattr(sys, "frozen", False):
        executable = "albummaker-cli.exe" if sys.platform == "win32" else "albummaker-cli"
        bundled_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidates = [bundled_dir / "bin" / executable]
        if sys.platform == "darwin":
            contents = Path(sys.executable).resolve().parent.parent
            candidates.append(contents / "Resources" / "bin" / executable)
        cli = next((candidate for candidate in candidates if candidate.is_file()), candidates[0])
        if not cli.is_file():
            raise ValueError(f"The packaged command runner is missing: {cli}")
        return [str(cli), subcommand]
    archive = _zipapp_archive()
    if archive is not None:
        return [python, "-u", str(archive), subcommand]
    return [python, "-u", "-m", "albummaker", subcommand]


_MODULE_FILE = __file__


def _zipapp_archive() -> Optional[Path]:
    """The .pyz (or .zip) this code is running from, or None. It is told from where this
    module was loaded, not from sys.argv[0]: `python albummaker.pyz gui` replaces argv[0]
    with "albummaker gui" before the window starts."""
    for parent in Path(_MODULE_FILE).parents:
        if parent.suffix.lower() in (".pyz", ".zip") and parent.is_file():
            return parent
    launcher = Path(sys.argv[0])
    if launcher.suffix.lower() in (".pyz", ".zip") and launcher.is_file():
        return launcher
    return None


def _validate_common(build: dict, large_thumb_size: Optional[int] = None) -> None:
    thumb_size = int(build.get("thumb_size", 400))
    if large_thumb_size is None:
        large_thumb_size = int(build.get("large_thumb_size", 0))
    if not 16 <= thumb_size <= 4096:
        raise ValueError("Thumbnail size must be between 16 and 4096 pixels.")
    if large_thumb_size and (not 16 <= large_thumb_size <= 4096 or large_thumb_size <= thumb_size):
        raise ValueError("High-resolution thumbnail size must be larger than the normal size, or Off.")
    tz_offset = normalize_tz_offset(build.get("tz_offset", ""))
    if tz_offset:
        try:
            hours = float(tz_offset)
        except ValueError as exc:
            raise ValueError("Video UTC offset must be a number, such as 2 or -5.5.") from exc
        if not -24 <= hours <= 24:      # (also refuses nan and inf)
            raise ValueError("Video UTC offset must be between -24 and 24 hours, such as 2 or -5.5.")


def normalize_tz_offset(value) -> str:
    """A video UTC offset as the command line wants it: "-5,5" (typed with a decimal
    comma, as in Dutch or German) becomes "-5.5"."""
    return str(value).strip().replace(",", ".")


def _append_bool(args: list[str], enabled: bool, flag: str) -> None:
    if enabled:
        args.append(flag)


def _append_value(args: list[str], flag: str, value: str) -> None:
    value = str(value).strip()
    if value:
        args.extend((flag, value))


def _shared_options(build: dict) -> list[str]:
    args = []
    _append_value(args, "--tz-offset", normalize_tz_offset(build.get("tz_offset", "")))
    _append_bool(args, build.get("no_dedupe", False), "--no-dedupe")
    _append_bool(args, build.get("no_live_photos", False), "--no-live-photos")
    _append_bool(args, build.get("no_date_check", False), "--no-date-check")
    no_gpx = bool(build.get("no_gpx", False))
    _append_bool(args, no_gpx, "--no-gpx")
    _append_bool(args, build.get("no_places", False), "--no-places")
    _append_value(args, "--route-info", ",".join(parse_route_info(build.get("route_info", ""))))
    if not no_gpx:
        for gpx in build.get("gpx_files", []):
            if str(gpx).strip():
                args.extend(("--gpx", str(expand_user(gpx))))
    return args


def _validate_date_range(build: dict) -> Optional[tuple[str, str]]:
    if build.get("no_date_check", False):
        return None
    start = str(build.get("date_range_start", "")).strip()
    end = str(build.get("date_range_end", "")).strip()
    if bool(start) != bool(end):
        raise ValueError("Enter both the start and end dates, or leave both blank.")
    if not start:
        return None
    try:
        first = datetime.strptime(start, "%Y-%m-%d").date()
        last = datetime.strptime(end, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Dates must use YYYY-MM-DD format.") from exc
    if last < first:
        raise ValueError("The end date must be on or after the start date.")
    return start, end


def _library_with_date_range(
    library_file: Path, date_range: Optional[tuple[str, str]]
) -> Path:
    if date_range is None:
        return library_file
    start, end = date_range
    lines = []
    for line in library_file.read_text(encoding="utf-8").splitlines():
        parts = line.split("|")
        option = f"--date-range {start} {end}"
        if len(parts) == 1:
            parts.extend(("", f" {option}"))
        elif len(parts) == 3:
            parts[2] += f" {option}"
        else:
            raise ValueError("The generated trip library file has an invalid line.")
        lines.append(" | ".join(part.strip() for part in parts))
    library_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return library_file


def server_command(python: str, library_file: Path, settings: dict) -> list[str]:
    server, build, advanced = settings["server"], settings["build"], settings["advanced"]
    _validate_common(build, int(server.get("large_thumb_size", 2400)))
    if not 1 <= int(server["port"]) <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    if int(server.get("memory_cache_mb", 512)) < 16:
        raise ValueError("Image cache must be at least 16 MB.")
    tile_cache = str(advanced.get("tile_cache", "")).strip()
    if not tile_cache:
        raise ValueError("Choose a map tile cache folder before starting the live server.")
    tile_url = str(advanced.get("tile_url", "")).strip()
    if tile_url and not (
        tile_url.startswith(("http://", "https://"))
        and all(part in tile_url for part in ("{z}", "{x}", "{y}"))
    ):
        raise ValueError("Tile URL must start with http:// or https:// and contain {z}, {x}, and {y}.")
    date_range = _validate_date_range(build)
    library = _library_with_date_range(library_file, date_range)
    args = _command_prefix(python, "serve") + ["--library", str(library)]
    # The server stops by itself when this app closes its input (Stop, or this app
    # quitting or crashing): a clean exit, so nothing is left running on the port,
    # and the packaged helper's launcher can remove its unpacked files.
    args.append("--stop-on-stdin-eof")
    args.extend(("--library-title", settings["library"]["title"].strip() or "Trips"))
    # (no --template: the live server remembers the one picked on its library page)
    args.extend(("--port", str(server["port"])))
    args.extend(_shared_options(build))
    _append_value(args, "--thumb-size", build.get("thumb_size", "400"))
    _append_value(args, "--large-thumb-size", server.get("large_thumb_size", "2400"))
    _append_value(args, "--memory-cache-mb", server.get("memory_cache_mb", "512"))
    _append_bool(args, server.get("lan", False), "--lan")
    _append_bool(args, server.get("read_only", False), "--read-only")
    _append_bool(args, server.get("editor_link_only", False), "--editor-link-only")
    _append_bool(args, server.get("verbose", True), "--verbose")
    _append_value(args, "--tile-cache", tile_cache)
    _append_value(args, "--tile-url", advanced.get("tile_url", ""))
    _append_value(args, "--index-cache", advanced.get("index_cache", ""))
    for hostname in advanced.get("allow_hosts", []):
        _append_value(args, "--allow-host", hostname)
    return args


def build_command(python: str, library_file: Path, output_dir: str, settings: dict) -> list[str]:
    build = settings["build"]
    _validate_common(build)
    workers = build.get("workers", "")
    if workers and int(workers) < 1:
        raise ValueError("Parallel workers must be at least 1, or Automatic.")
    date_range = _validate_date_range(build)
    library = _library_with_date_range(library_file, date_range)
    args = _command_prefix(python, "build") + [
        "--library", str(library), "--output", str(expand_user(output_dir))
    ]
    args.extend(("--library-title", settings["library"]["title"].strip() or "Trips"))
    args.extend(("--template", settings["library"].get("template") or DEFAULT_TEMPLATE))
    args.extend(_shared_options(build))
    _append_value(args, "--thumb-size", build.get("thumb_size", "400"))
    _append_value(args, "--large-thumb-size", build.get("large_thumb_size", "1600"))
    _append_value(args, "--workers", build.get("workers", ""))
    _append_bool(args, build.get("force", False), "--force")
    return args


def print_album_command(python: str, trip_dir: Path, output_dir: str, settings: dict,
                        timezone: str = "",
                        provider: str = "fotofabriek",
                        album_format: str = "a4-portrait",
                        library_file: Optional[Path] = None,
                        spreads: str = "some", album_template: str = "",
                        shared_highlights: bool = True,
                        reorder_for_spreads: bool = True,
                        find_books: bool = False) -> list[str]:
    build = settings["build"]
    _validate_common(build)
    if timezone and str(build.get("tz_offset", "")).strip():
        raise ValueError("Choose either the trip's time zone or a fixed video UTC offset, not both.")
    date_range = _validate_date_range(build)
    # the print design: the one chosen for the album, else the site template
    template = album_template or effective_library_template(
        library_file,
        settings["library"].get("template") or DEFAULT_TEMPLATE,
    )
    args = _command_prefix(python, "album") + [
        "-i", str(expand_user(trip_dir)), "-o", str(expand_user(output_dir)),
        "--template", template,
        "--provider", provider, "--album-format", album_format,
        "--spreads", spreads, "--suggest-lines",
        "--shared-highlights" if shared_highlights else "--no-shared-highlights",
        "--reorder-for-spreads" if reorder_for_spreads else "--no-reorder-for-spreads",
    ]
    index_cache = str(settings.get("advanced", {}).get("index_cache", "") or "").strip()
    if index_cache:       # the live server's folder: the export reads each photo's metadata only once
        args.extend(("--index-cache", str(expand_user(index_cache))))
    if find_books:
        args.append("--find-books")     # the user agreed to the long search for another book
    options = dict(build)
    if timezone:
        options["tz_offset"] = ""
        args.extend(("--timezone", timezone))
    args.extend(_shared_options(options))
    if date_range:
        args.extend(("--date-range", *date_range))
    return args


def offline_assets_command(python: str) -> list[str]:
    return _command_prefix(python, "serve") + ["--fetch-offline-assets"]


def ffmpeg_install_command(python: str) -> list[str]:
    """Install FFmpeg with the system package manager (the user already agreed)."""
    return _command_prefix(python, "install-ffmpeg") + ["--yes"]
