# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
import html
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from albummaker.gui.commands import (
    _command_prefix,
    build_command,
    ffmpeg_install_command,
    offline_assets_command,
    print_album_command,
    server_command,
)
from albummaker.gui.progress import RunProgress
from albummaker.gui.settings import (
    SettingsError,
    default_settings,
    load_settings,
    load_settings_or_recover,
    prepare_metadata_cache,
    prepare_tile_cache,
    save_settings,
    settings_path,
    validate_settings,
    write_library_file,
)
from albummaker.app_paths import config_dir, offline_assets_dir
from albummaker.library import read_trip_list, trip_args
from albummaker.print_formats import DEFAULT_FORMATS, formats_for_provider
from albummaker import timezones
from albummaker.timezones import (
    clean_recent_zones,
    get_timezone,
    remember_recent_zone,
    selectable_timezones,
    timezone_choices,
    timezone_dropdown_groups,
    timezone_label,
    timezone_search_choices,
    utc_offset_text,
)


class GuiSettingsTests(unittest.TestCase):
    def test_timezone_choices_include_bundled_database_without_system_zoneinfo(self):
        with mock.patch("albummaker.timezones.available_timezones", return_value=set()):
            choices = timezone_choices()
        self.assertIn("Europe/Paris", choices)
        self.assertIn("America/Los_Angeles", choices)
        self.assertGreater(len(choices), 100)
        self.assertEqual(get_timezone("Europe/Paris").key, "Europe/Paris")
        self.assertEqual(choices, sorted(set(choices)))

    def test_timezone_search_choices_match_city_and_region_names(self):
        suggestions = dict((label, zone) for label, zone in timezone_search_choices())
        for zone in ("Europe/Brussels", "Asia/Bangkok"):
            self.assertEqual(suggestions[timezone_label(zone)], zone)
        brussels = timezone_label("Europe/Brussels")
        self.assertTrue(brussels.startswith("Brussels \u00b7 UTC"), brussels)
        self.assertTrue(brussels.endswith(" \u00b7 Europe"), brussels)

    def test_timezone_search_choices_are_built_once(self):
        # the app asks for them whenever a time zone is edited; reading the whole
        # time-zone database each time made a long trip list slow to open
        self.assertIs(timezone_search_choices(), timezone_search_choices())

    def test_timezone_label_matches_the_search_choices_and_names_automatic(self):
        self.assertEqual(timezone_label(""), "Automatic")
        winter = datetime(2026, 1, 15, 12, tzinfo=timezone.utc)
        summer = datetime(2026, 7, 15, 12, tzinfo=timezone.utc)
        self.assertEqual(timezone_label("America/Los_Angeles", winter),
                         "Los Angeles \u00b7 UTC-08:00 \u00b7 America")
        self.assertEqual(timezone_label("America/Los_Angeles", summer),
                         "Los Angeles \u00b7 UTC-07:00 \u00b7 America")
        for label, zone in list(timezone_search_choices())[:20]:
            self.assertEqual(timezone_label(zone), label)

    def test_utc_offsets_are_shown_with_the_zone_s_own_sign_and_minutes(self):
        when = datetime(2026, 1, 15, 12, tzinfo=timezone.utc)
        self.assertEqual(utc_offset_text("Europe/Brussels", when), "UTC+01:00")
        self.assertEqual(utc_offset_text("America/New_York", when), "UTC-05:00")
        self.assertEqual(utc_offset_text("Asia/Kolkata", when), "UTC+05:30")
        self.assertEqual(utc_offset_text("Asia/Kathmandu", when), "UTC+05:45")
        self.assertEqual(utc_offset_text("not/a_zone", when), "")

    def test_the_full_list_leaves_out_old_aliases_and_oddities_but_keeps_real_places(self):
        zones = set(selectable_timezones())
        for kept in ("Europe/Brussels", "America/Argentina/Buenos_Aires", "Asia/Kolkata", "UTC"):
            self.assertIn(kept, zones)
        for dropped in ("Factory", "localtime", "EST5EDT", "Etc/GMT+5", "Etc/GMT-2", "GMT"):
            self.assertNotIn(dropped, zones)
        self.assertFalse([zone for zone in zones if zone.startswith("Etc/")])
        self.assertLess(len(zones), len(timezone_choices()))
        labels = [label for label, _zone in timezone_search_choices()]
        self.assertEqual(len(labels), len(set(labels)))          # a label names exactly one zone
        self.assertEqual(timezone_label("UTC"), timezones.UTC_LABEL)

    def test_dropdown_groups_are_automatic_then_pinned_then_everything_else_once(self):
        with mock.patch("albummaker.timezones.local_timezone_name", return_value="Europe/Brussels"):
            groups = timezone_dropdown_groups("", ["Asia/Tokyo", "Europe/Brussels", "Europe/Paris"])
        self.assertEqual(groups[0], [("Automatic", "")])
        self.assertEqual([zone for _label, zone in groups[1]],
                         ["Europe/Brussels", "Asia/Tokyo", "Europe/Paris", "UTC"])
        self.assertTrue(groups[1][0][0].endswith(" \u00b7 this computer"))
        everything = [zone for group in groups for _label, zone in group if zone]
        self.assertEqual(len(everything), len(set(everything)))   # no zone twice
        self.assertEqual(set(everything), set(selectable_timezones()))
        self.assertEqual([label for label, _ in groups[2]],
                         sorted((label for label, _ in groups[2]), key=str.casefold))

    def test_dropdown_groups_without_a_known_local_zone_or_recents(self):
        with mock.patch("albummaker.timezones.local_timezone_name", return_value=""):
            groups = timezone_dropdown_groups("", [])
        self.assertEqual([[zone for _label, zone in group][:1] for group in groups[:2]],
                         [[""], ["UTC"]])
        with mock.patch("albummaker.timezones.local_timezone_name", return_value=""):
            groups = timezone_dropdown_groups("", ["nonsense", "Asia/Tokyo"])   # unusable ones are skipped
        self.assertEqual([zone for _label, zone in groups[1]], ["Asia/Tokyo", "UTC"])

    def test_a_zone_the_full_list_leaves_out_stays_selectable_when_it_is_already_set(self):
        left_out = next(zone for zone in timezone_choices() if zone.startswith("Etc/GMT+"))
        with mock.patch("albummaker.timezones.local_timezone_name", return_value=""):
            groups = timezone_dropdown_groups(left_out, [])
        self.assertEqual([zone for _label, zone in groups[0]], ["", left_out])

    def test_this_computers_zone_is_read_from_the_environment_and_never_guessed(self):
        timezones.local_timezone_name.cache_clear()
        try:
            with mock.patch.dict(os.environ, {"TZ": ":Europe/Brussels"}):
                self.assertEqual(timezones.local_timezone_name(), "Europe/Brussels")
            timezones.local_timezone_name.cache_clear()
            with mock.patch.dict(os.environ, {"TZ": "Etc/UTC"}):
                self.assertEqual(timezones.local_timezone_name(), "UTC")
            timezones.local_timezone_name.cache_clear()
            with mock.patch.dict(os.environ, {"TZ": "CET-1CEST"}), \
                    mock.patch("albummaker.timezones._local_timezone_candidates",
                               return_value=iter(["CET-1CEST", "not/a_zone"])):
                self.assertEqual(timezones.local_timezone_name(), "")
        finally:
            timezones.local_timezone_name.cache_clear()

    def test_recent_zones_go_first_without_repeats_and_are_capped(self):
        recent = []
        for zone in ("Asia/Tokyo", "Europe/Paris", "Asia/Tokyo", "Asia/Bangkok", "Africa/Cairo",
                     "Europe/Rome", "America/Lima"):
            recent = remember_recent_zone(recent, zone)
        self.assertEqual(recent, ["America/Lima", "Europe/Rome", "Africa/Cairo",
                                  "Asia/Bangkok", "Asia/Tokyo"])
        self.assertEqual(remember_recent_zone(recent, ""), recent)      # Automatic is not "recent"

    def test_recent_zones_in_a_settings_file_are_cleaned_not_rejected(self):
        self.assertEqual(clean_recent_zones(["Asia/Tokyo", "nonsense", 7, "Asia/Tokyo", ""]), ["Asia/Tokyo"])
        self.assertEqual(clean_recent_zones("Asia/Tokyo"), [])
        self.assertEqual(len(clean_recent_zones(["Africa/Cairo", "Asia/Tokyo", "Asia/Bangkok", "Europe/Rome",
                                                 "Europe/Paris", "America/Lima", "Asia/Seoul"])), 5)

    def test_recent_zones_are_saved_and_loaded_with_the_settings(self):
        self.assertEqual(default_settings()["recent_time_zones"], [])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            settings = default_settings()
            settings["recent_time_zones"] = ["Asia/Tokyo", "Europe/Paris"]
            save_settings(settings, path)
            self.assertEqual(load_settings(path)["recent_time_zones"], ["Asia/Tokyo", "Europe/Paris"])
            data = json.loads(path.read_text(encoding="utf-8"))
            data["recent_time_zones"] = ["Asia/Tokyo", "gone/forever", 5]
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_settings(path)["recent_time_zones"], ["Asia/Tokyo"])
            del data["recent_time_zones"]                        # a file from before this setting
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_settings(path)["recent_time_zones"], [])

    def test_metadata_cache_folder_is_created_and_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache" / "metadata"
            self.assertEqual(prepare_metadata_cache(str(cache)), cache.resolve())
            self.assertTrue(cache.is_dir())

            existing_file = Path(tmp) / "not-a-folder"
            existing_file.write_text("data", encoding="utf-8")
            with self.assertRaisesRegex(SettingsError, "Could not create the metadata cache folder"):
                prepare_metadata_cache(str(existing_file))

    def test_metadata_cache_folder_is_required(self):
        with self.assertRaisesRegex(SettingsError, "Choose a metadata cache folder"):
            prepare_metadata_cache("  ")

    def test_map_tile_cache_folder_is_created_and_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache" / "tiles"
            self.assertEqual(prepare_tile_cache(str(cache)), cache.resolve())
            self.assertTrue(cache.is_dir())
        with self.assertRaisesRegex(SettingsError, "Choose a map tile cache folder"):
            prepare_tile_cache("")

    def test_settings_round_trip_and_default_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config" / "settings.json"
            settings = default_settings()
            settings["trips"] = [{"path": "/photos/Japan", "timezone": "Asia/Tokyo"}]
            settings["server"]["editor_link_only"] = True
            settings["library"]["title"] = "Family Holidays"
            save_settings(settings, path)

            loaded = load_settings(path)
            self.assertEqual(
                loaded["trips"],
                [{"path": "/photos/Japan", "timezone": "Asia/Tokyo"}],
            )
            self.assertTrue(loaded["server"]["editor_link_only"])
            self.assertEqual(loaded["build"]["thumb_size"], 400)
            self.assertEqual(loaded["server"]["large_thumb_size"], 2400)
            self.assertTrue(loaded["advanced"]["tile_cache"])
            self.assertEqual(loaded["appearance"]["theme"], "dark")
            self.assertEqual(loaded["library"]["title"], "Family Holidays")

            settings["appearance"]["theme"] = "light"
            save_settings(settings, path)
            self.assertEqual(load_settings(path)["appearance"]["theme"], "light")

    def test_theme_values_are_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = default_settings()
            settings["appearance"]["theme"] = "midnight"
            with self.assertRaisesRegex(SettingsError, "appearance.theme"):
                save_settings(settings, Path(tmp) / "settings.json")

    def test_library_title_must_be_nonempty_and_reasonably_short(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = default_settings()
            settings["library"]["title"] = " "
            with self.assertRaisesRegex(SettingsError, "library.title"):
                save_settings(settings, Path(tmp) / "settings.json")
            settings["library"]["title"] = "x" * 201
            with self.assertRaisesRegex(SettingsError, "library.title"):
                save_settings(settings, Path(tmp) / "settings.json")

    def test_album_format_must_be_available_for_its_print_service(self):
        settings = default_settings()
        settings["library"].update({"album_provider": "fotofabriek", "album_format": "a5-landscape"})
        self.assertEqual(validate_settings(settings)["library"]["album_format"], "a5-landscape")
        settings["library"]["album_format"] = 5
        with self.assertRaisesRegex(SettingsError, "must be text"):
            validate_settings(settings)

    def test_an_unknown_print_service_or_format_falls_back_and_keeps_the_trips(self):
        for provider, album_format, expect in (
            ("fotofabriek", "10x8-landscape", ("fotofabriek", "a4-portrait")),
            ("smartphoto", "gone-format", ("smartphoto", "l-hardcover-landscape")),
            ("cewe", "a4-portrait", ("cewe", "large-portrait-hardcover")),
            ("Fotofabriek", "a5-landscape", ("fotofabriek", "a5-landscape")),
            ("nobody", "whatever", ("fotofabriek", "a4-portrait")),
        ):
            settings = default_settings()
            settings["library"].update({"album_provider": provider, "album_format": album_format})
            settings["trips"] = [{"path": tempfile.gettempdir(), "timezone": ""}]
            checked = validate_settings(settings)
            self.assertEqual((checked["library"]["album_provider"],
                              checked["library"]["album_format"]), expect, (provider, album_format))
            self.assertEqual(len(checked["trips"]), 1)
        settings = default_settings()
        settings["library"].pop("album_format")
        settings["library"]["album_provider"] = "albelli"
        self.assertEqual(validate_settings(settings)["library"]["album_format"], "large-landscape")

    def test_settings_saved_with_the_removed_blurb_service_fall_back_to_the_default(self):
        settings = default_settings()
        settings["library"].update({"album_provider": "blurb", "album_format": "10x8-landscape"})
        library = validate_settings(settings)["library"]
        self.assertEqual((library["album_provider"], library["album_format"]),
                         ("fotofabriek", "a4-portrait"))

    def test_panorama_spread_setting_defaults_to_some_and_must_be_a_known_level(self):
        settings = default_settings()
        self.assertEqual(settings["library"]["album_spreads"], "some")
        for level in ("off", "few", "some", "many"):
            settings["library"]["album_spreads"] = level
            self.assertEqual(validate_settings(settings)["library"]["album_spreads"], level)
        settings["library"]["album_spreads"] = "lots"
        with self.assertRaisesRegex(SettingsError, "album_spreads"):
            validate_settings(settings)
        older = default_settings()
        del older["library"]["album_spreads"]
        self.assertEqual(validate_settings(older)["library"]["album_spreads"], "some")

    def test_default_cache_folders_live_beside_settings_file(self):
        settings = default_settings()
        settings_file_folder = settings_path().parent
        self.assertEqual(
            Path(settings["advanced"]["index_cache"]),
            settings_file_folder / "metadata-cache",
        )
        self.assertEqual(
            Path(settings["advanced"]["tile_cache"]),
            settings_file_folder / "tile-cache",
        )
        self.assertEqual(offline_assets_dir(), settings_file_folder / "offline-assets")

    def test_default_caches_are_kept_out_of_the_roaming_profile_on_windows(self):
        from albummaker.app_paths import cache_dir
        with mock.patch("albummaker.app_paths.sys.platform", "win32"), mock.patch.dict(
            "os.environ",
            {"APPDATA": "C:/Users/example/AppData/Roaming", "LOCALAPPDATA": "C:/Users/example/AppData/Local",
             "ALBUMMAKER_CONFIG_DIR": ""},
            clear=False,
        ):
            self.assertEqual(cache_dir(), Path("C:/Users/example/AppData/Local/AlbumMaker"))
            settings = default_settings()
            self.assertEqual(Path(settings["advanced"]["tile_cache"]),
                             Path("C:/Users/example/AppData/Local/AlbumMaker/tile-cache"))
            self.assertEqual(config_dir(), Path("C:/Users/example/AppData/Roaming/AlbumMaker"))

    def test_output_folders_must_be_complete_paths(self):
        from albummaker.gui.settings import absolute_folder
        self.assertEqual(absolute_folder("~/sites", "the site"), Path.home() / "sites")
        for relative in ("site", "./site", ""):
            with self.assertRaisesRegex(SettingsError, "complete folder path"):
                absolute_folder(relative, "the site")

    def test_application_data_directory_uses_platform_conventions(self):
        with mock.patch("albummaker.app_paths.sys.platform", "darwin"), mock.patch(
            "albummaker.app_paths.Path.home", return_value=Path("/home/example")
        ), mock.patch.dict(
            "os.environ", {"ALBUMMAKER_CONFIG_DIR": ""}, clear=False
        ):
            self.assertEqual(
                config_dir(), Path("/home/example/Library/Application Support/AlbumMaker")
            )

        with mock.patch("albummaker.app_paths.sys.platform", "win32"), mock.patch.dict(
            "os.environ",
            {"APPDATA": "/Users/example/AppData/Roaming", "ALBUMMAKER_CONFIG_DIR": ""},
            clear=False,
        ):
            self.assertEqual(config_dir(), Path("/Users/example/AppData/Roaming/AlbumMaker"))

        with mock.patch("albummaker.app_paths.sys.platform", "linux"), mock.patch.dict(
            "os.environ",
            {"XDG_CONFIG_HOME": "/home/example/.config", "ALBUMMAKER_CONFIG_DIR": ""},
            clear=False,
        ):
            self.assertEqual(config_dir(), Path("/home/example/.config/albummaker"))

    def test_trip_paths_are_saved_and_time_zones_are_validated(self):
        settings = default_settings()
        settings["trips"] = [{"path": "/photos/Italy", "timezone": ""}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            save_settings(settings, path)
            self.assertEqual(
                load_settings(path)["trips"],
                [{"path": "/photos/Italy", "timezone": ""}],
            )
            settings["trips"] = [{"path": "/photos/Italy", "timezone": "Not/AZone"}]
            with self.assertRaisesRegex(SettingsError, "Unknown IANA time zone"):
                save_settings(settings, path)

    def test_rejects_invalid_settings_version_and_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text('{"version": 0}', encoding="utf-8")     # (a newer version is read: see below)
            with self.assertRaises(SettingsError):
                load_settings(path)

            settings = default_settings()
            settings["server"]["port"] = "8000"
            with self.assertRaises(SettingsError):
                save_settings(settings, path)
            settings["server"]["port"] = 70000
            with self.assertRaises(SettingsError):
                save_settings(settings, path)

    def test_writes_library_file_compatible_with_paths_containing_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            trip = Path(tmp) / "Japan Family Trip"
            trip.mkdir()
            library = write_library_file([str(trip)], Path(tmp) / "gui-trip-library.txt")

            entries = read_trip_list(library)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].path.resolve(), trip.resolve())

    def test_writes_each_trip_time_zone_into_library_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            japan = Path(tmp) / "Japan Family Trip"
            japan.mkdir()
            france = Path(tmp) / "France"
            france.mkdir()
            library = write_library_file(
                [
                    {"path": str(japan), "timezone": "Asia/Tokyo"},
                    {"path": str(france), "timezone": "Europe/Paris"},
                ],
                Path(tmp) / "gui-trip-library.txt",
            )
            entries = read_trip_list(library)
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0].options, ["--timezone", "Asia/Tokyo"])
            self.assertEqual(entries[1].options, ["--timezone", "Europe/Paris"])
            args = __import__("argparse").Namespace(
                input=None, content=None, tz_offset=2.0, timezone=None, no_dedupe=False,
                no_live_photos=False, date_range=None, no_date_check=False, gpx=[],
                no_gpx=False, no_places=False, thumb_size=400,
            )
            trip_args_out, _ = trip_args(args, entries[0], library)
            self.assertEqual(trip_args_out.timezone, "Asia/Tokyo")
            self.assertIsNone(trip_args_out.tz_offset)

    def test_library_path_delimiters_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            # '|' cannot be used in a Windows file name, so the folder is not
            # created; the check under test only looks at the path text
            trip = Path(tmp) / "Trip|Name"
            with mock.patch.object(Path, "is_dir", return_value=True):
                with self.assertRaisesRegex(SettingsError, "cannot contain"):
                    write_library_file([str(trip)], Path(tmp) / "library.txt")


class PackagedLaunchTests(unittest.TestCase):
    """The GUI cannot run here without PySide6, so guard the launch code by source."""

    def test_launch_has_no_windows_only_process_hook(self):
        source = (Path(__file__).resolve().parent.parent / "albummaker" / "gui" / "app.py").read_text(encoding="utf-8")
        # An exception inside this hook is invisible in the windowed app and stops the helper starting.
        self.assertNotIn("setCreateProcessArgumentsModifier", source)
        self.assertIn("PYINSTALLER_RESET_ENVIRONMENT", source)

    def test_frozen_cli_supports_worker_processes(self):
        source = (Path(__file__).resolve().parent.parent / "tools" / "frozen_cli.py").read_text(encoding="utf-8")
        self.assertIn("multiprocessing.freeze_support()", source)

    def test_frozen_cli_includes_the_print_album_command_module(self):
        source = (Path(__file__).resolve().parent.parent / "tools" / "build_executable.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("albummaker.print_album", source)


class GuiCommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.trip = self.root / "Trip With Spaces"
        self.trip.mkdir()
        self.library = write_library_file([str(self.trip)], self.root / "library.txt")
        self.settings = default_settings()
        self.settings["build"]["date_range_start"] = "2024-05-01"
        self.settings["build"]["date_range_end"] = "2024-05-03"

    def test_ffmpeg_install_command_asks_the_cli_to_install_without_prompting(self):
        command = ffmpeg_install_command(sys.executable)
        self.assertEqual(command[-2:], ["install-ffmpeg", "--yes"])

    def test_server_command_includes_editor_link_and_server_settings(self):
        self.settings["library"]["title"] = "Family Holidays"
        self.settings["server"].update({
            "port": 8123,
            "large_thumb_size": 0,
            "lan": True,
            "editor_link_only": True,
            "read_only": True,
            "verbose": True,
        })
        command = server_command("python", self.library, self.settings)

        self.assertIn("--editor-link-only", command)
        self.assertIn("--read-only", command)
        self.assertIn("--lan", command)
        self.assertEqual(command[command.index("--library-title") + 1], "Family Holidays")
        self.assertEqual(command[command.index("--port") + 1], "8123")
        self.assertEqual(
            command[command.index("--tile-cache") + 1],
            self.settings["advanced"]["tile_cache"],
        )
        from albummaker.server import build_parser
        args = build_parser().parse_args(command[command.index("serve") + 1:])
        self.assertEqual(args.large_thumb_size, 0)
        entry = read_trip_list(self.library)[0]
        self.assertEqual(
            entry.options,
            ["--date-range", "2024-05-01", "2024-05-03"],
        )
        _, date_range = trip_args(args, entry, self.library)
        self.assertEqual(date_range[0].strftime("%Y-%m-%d"), "2024-05-01")
        self.assertEqual(date_range[1].strftime("%Y-%m-%d"), "2024-05-04")

    def test_server_command_stops_when_its_input_is_closed(self):
        command = server_command("python", self.library, self.settings)
        self.assertIn("--stop-on-stdin-eof", command)

    def test_video_utc_offset_accepts_a_decimal_comma_and_refuses_out_of_range(self):
        self.settings["build"]["tz_offset"] = "-5,5"
        command = build_command("python", self.library, "/tmp/out", self.settings)
        self.assertEqual(command[command.index("--tz-offset") + 1], "-5.5")
        for bad in ("30", "nan", "inf", "abc"):
            self.settings["build"]["tz_offset"] = bad
            with self.assertRaisesRegex(ValueError, "Video UTC offset"):
                build_command("python", self.library, "/tmp/out", self.settings)

    def test_server_command_requires_a_tile_cache_folder(self):
        self.settings["advanced"]["tile_cache"] = ""
        with self.assertRaisesRegex(ValueError, "map tile cache folder"):
            server_command("python", self.library, self.settings)

    def test_route_info_is_off_by_default_and_passed_when_chosen(self):
        from albummaker.build import build_parser
        output = str(self.root / "Generated Site")
        command = build_command("python", self.library, output, self.settings)
        self.assertNotIn("--route-info", command)
        self.settings["build"]["route_info"] = "distance,ascent"
        command = build_command("python", self.library, output, self.settings)
        self.assertEqual(command[command.index("--route-info") + 1], "distance,ascent")
        args = build_parser().parse_args(command[command.index("build") + 1:])
        self.assertEqual(args.route_info, ("distance", "ascent"))

    def test_build_command_maps_media_options_and_output(self):
        self.settings["library"]["title"] = "Summer Trips"
        self.settings["build"].update({
            "no_dedupe": True,
            "no_live_photos": True,
            "workers": 3,
            "force": True,
            "gpx_files": ["/tracks/route.gpx"],
        })
        output = str(self.root / "Generated Site")
        command = build_command("python", self.library, output, self.settings)

        from albummaker.build import build_parser
        build_parser().parse_args(command[command.index("build") + 1:])
        self.assertIn("--no-dedupe", command)
        self.assertIn("--no-live-photos", command)
        self.assertIn("--force", command)
        self.assertEqual(command[command.index("--workers") + 1], "3")
        self.assertEqual(command[command.index("--gpx") + 1], str(Path("/tracks/route.gpx")))
        self.assertEqual(command[command.index("--output") + 1], output)
        self.assertEqual(command[command.index("--library-title") + 1], "Summer Trips")
        self.assertEqual(
            read_trip_list(self.library)[0].options[-3:],
            ["--date-range", "2024-05-01", "2024-05-03"],
        )

    def test_print_album_command_uses_the_selected_trip_template_and_build_options(self):
        self.settings["library"]["template"] = "journal"
        self.settings["build"].update({"no_dedupe": True, "no_gpx": True})
        output = str(self.root / "Print album")
        command = print_album_command("python", self.trip, output, self.settings, "Europe/Brussels")

        from albummaker.print_album import build_parser
        args = build_parser().parse_args(command[command.index("album") + 1:])
        self.assertEqual(args.input, self.trip)
        self.assertEqual(args.output, Path(output))
        self.assertEqual(args.template, "journal")
        self.assertEqual(args.timezone, "Europe/Brussels")
        self.assertEqual(args.date_range[0].strftime("%Y-%m-%d"), "2024-05-01")
        self.assertIn("--no-dedupe", command)
        self.assertIn("--no-gpx", command)

    def test_print_album_command_uses_the_live_library_template_choice(self):
        self.settings["library"]["template"] = "classic"
        (self.root / "library_settings.json").write_text(
            '{"template": "scrapbook"}',
            encoding="utf-8",
        )
        command = print_album_command(
            "python",
            self.trip,
            str(self.root / "Print album"),
            self.settings,
            library_file=self.library,
        )

        from albummaker.print_album import build_parser
        args = build_parser().parse_args(command[command.index("album") + 1:])
        self.assertEqual(args.template, "scrapbook")

    def test_print_album_command_passes_the_selected_service_and_format(self):
        self.settings["library"].update({
            "album_provider": "fotofabriek",
            "album_format": "a5-landscape",
        })
        command = print_album_command(
            "python", self.trip, str(self.root / "Print album"), self.settings,
            provider="fotofabriek", album_format="a5-landscape",
        )
        from albummaker.print_album import build_parser
        args = build_parser().parse_args(command[command.index("album") + 1:])
        self.assertEqual(args.provider, "fotofabriek")
        self.assertEqual(args.album_format, "a5-landscape")

    def test_print_album_command_passes_the_panorama_spread_choice(self):
        from albummaker.print_album import build_parser

        def parsed(**kwargs):
            command = print_album_command("python", self.trip, str(self.root / "out"),
                                          self.settings, **kwargs)
            return build_parser().parse_args(command[command.index("album") + 1:])

        self.assertEqual(parsed().spreads, "some")
        self.assertEqual(parsed(spreads="few").spreads, "few")
        self.assertEqual(parsed(spreads="off").spreads, "off")

    def test_print_album_command_rejects_conflicting_trip_timezone(self):
        self.settings["build"]["tz_offset"] = "2"
        with self.assertRaisesRegex(ValueError, "either the trip's time zone"):
            print_album_command("python", self.trip, str(self.root / "out"), self.settings,
                                "Europe/Brussels")

    def test_date_range_appends_to_per_trip_timezone(self):
        timezone_library = write_library_file(
            [{"path": str(self.trip), "timezone": "Asia/Tokyo"}],
            self.root / "timezone-library.txt",
        )
        build_command("python", timezone_library, str(self.root / "out"), self.settings)
        self.assertEqual(
            read_trip_list(timezone_library)[0].options,
            ["--timezone", "Asia/Tokyo", "--date-range", "2024-05-01", "2024-05-03"],
        )

    def test_invalid_date_range_and_thumbnail_sizes_are_rejected(self):
        self.settings["build"]["date_range_end"] = ""
        with self.assertRaisesRegex(ValueError, "both the start and end"):
            build_command("python", self.library, str(self.root / "out"), self.settings)

        self.settings["build"]["date_range_end"] = "2024-05-03"
        self.settings["build"]["large_thumb_size"] = 400
        with self.assertRaisesRegex(ValueError, "larger than"):
            build_command("python", self.library, str(self.root / "out"), self.settings)

        self.settings["build"]["large_thumb_size"] = 0
        self.settings["build"]["date_range_start"] = "2024-0501"
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            build_command("python", self.library, str(self.root / "out"), self.settings)

    def test_offline_assets_command_uses_cli_subcommand(self):
        self.assertEqual(
            offline_assets_command("python"),
            ["python", "-u", "-m", "albummaker", "serve", "--fetch-offline-assets"],
        )

    def test_zipapp_launches_its_bundled_cli(self):
        from albummaker.gui import commands
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "albummaker.pyz"
            archive.touch()
            inside = str(archive / "albummaker" / "gui" / "commands.py")
            # `python albummaker.pyz gui` has replaced argv[0] by the time the window starts
            with mock.patch.object(commands, "_MODULE_FILE", inside), \
                    mock.patch("albummaker.gui.commands.sys.argv", ["albummaker gui"]):
                command = offline_assets_command("python")
            self.assertEqual(command, ["python", "-u", str(archive), "serve", "--fetch-offline-assets"])
            with mock.patch("albummaker.gui.commands.sys.argv", [str(archive)]):   # started some other way
                self.assertEqual(commands._zipapp_archive(), archive)
        self.assertIsNone(commands._zipapp_archive())

    def test_frozen_gui_launches_its_bundled_cli_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            helper_dir = Path(tmp) / "bin"
            helper_dir.mkdir()
            helper = helper_dir / (
                "albummaker-cli.exe" if sys.platform == "win32" else "albummaker-cli"
            )
            helper.touch()
            with mock.patch("albummaker.gui.commands.sys.frozen", True, create=True), mock.patch(
                "albummaker.gui.commands.sys._MEIPASS", tmp, create=True
            ):
                self.assertEqual(_command_prefix("ignored-python", "serve"), [str(helper), "serve"])

    def test_explicit_ignore_options_take_precedence(self):
        self.settings["build"]["no_date_check"] = True
        self.settings["build"]["no_gpx"] = True
        self.settings["build"]["gpx_files"] = ["/tracks/ignored.gpx"]
        command = build_command("python", self.library, str(self.root / "out"), self.settings)

        self.assertIn("--no-date-check", command)
        self.assertIn("--no-gpx", command)
        self.assertNotIn("--date-range", command)
        self.assertNotIn("--gpx", command)


class SettingsRecoveryTests(unittest.TestCase):
    """A damaged settings file must not stop the desktop app."""

    NOW = datetime(2026, 11, 11, 9, 30, 5)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "settings.json"

    def test_missing_file_gives_defaults_without_a_warning(self):
        loaded = load_settings_or_recover(self.path)
        self.assertEqual(loaded.settings, default_settings())
        self.assertFalse(loaded.recovered)
        self.assertTrue(loaded.can_save)

    def test_valid_file_loads_normally(self):
        settings = default_settings()
        settings["library"]["title"] = "Holidays"
        save_settings(settings, self.path)
        loaded = load_settings_or_recover(self.path)
        self.assertFalse(loaded.recovered)
        self.assertEqual(loaded.settings["library"]["title"], "Holidays")
        self.assertTrue(self.path.exists())

    def test_a_value_of_the_wrong_type_is_recovered_from_like_damage(self):
        settings = default_settings()
        settings["library"]["template"] = 5                 # hand-edited: not text
        self.path.write_text(json.dumps(settings), encoding="utf-8")
        loaded = load_settings_or_recover(self.path, now=self.NOW)
        self.assertTrue(loaded.recovered)
        self.assertIn("template", loaded.problem)
        self.assertEqual(loaded.settings, default_settings())

    def test_a_home_folder_of_an_unknown_user_does_not_raise(self):
        from albummaker.gui.settings import expand_user
        unknown = expand_user("~no-such-user-here/photos")
        if os.name != "nt":
            # POSIX looks the user up and keeps the path as written when it is missing.
            # Windows never looks it up: it just swaps the last part of the home folder.
            self.assertEqual(unknown, Path("~no-such-user-here/photos"))
        self.assertIsInstance(unknown, Path)
        self.assertEqual(expand_user("~/photos"), Path.home() / "photos")

    def test_damaged_file_is_moved_aside_and_defaults_are_used(self):
        self.path.write_text('{"version": 1, "trips": [', encoding="utf-8")
        loaded = load_settings_or_recover(self.path, now=self.NOW)
        backup = self.folder / "settings.json.bad-20261111-093005"
        self.assertTrue(loaded.recovered)
        self.assertTrue(loaded.can_save)
        self.assertEqual(loaded.moved_to, backup)
        self.assertEqual(loaded.settings, default_settings())
        self.assertIn("Could not read settings", loaded.problem)
        self.assertFalse(self.path.exists())
        self.assertEqual(backup.read_text(encoding="utf-8"), '{"version": 1, "trips": [')
        # the defaults can now be saved where the damaged file was
        save_settings(loaded.settings, self.path)
        self.assertEqual(load_settings(self.path), default_settings())

    def test_invalid_values_are_reported_and_an_earlier_backup_is_kept(self):
        earlier = self.folder / "settings.json.bad-20261111-093005"
        earlier.write_text("earlier", encoding="utf-8")
        self.path.write_text(json.dumps({"version": 0}), encoding="utf-8")
        loaded = load_settings_or_recover(self.path, now=self.NOW)
        self.assertIn("Unsupported settings version", loaded.problem)
        self.assertEqual(loaded.moved_to, self.folder / "settings.json.bad-20261111-093005-1")
        self.assertEqual(earlier.read_text(encoding="utf-8"), "earlier")
        self.assertEqual(json.loads(loaded.moved_to.read_text(encoding="utf-8")), {"version": 0})

    def test_a_newer_versions_file_is_read_and_a_copy_is_kept(self):
        saved = default_settings()
        saved["version"] = 99
        saved["trips"] = [{"path": "/photos/Italy", "timezone": ""}]
        saved["library"]["title"] = "Holidays"
        saved["future_section"] = {"something": True}
        self.path.write_text(json.dumps(saved), encoding="utf-8")
        loaded = load_settings_or_recover(self.path, now=self.NOW)
        self.assertFalse(loaded.recovered)          # nothing was reset: the trip list is still there
        self.assertTrue(loaded.can_save)
        self.assertEqual(loaded.settings["trips"], saved["trips"])
        self.assertEqual(loaded.settings["library"]["title"], "Holidays")
        self.assertEqual(loaded.settings["version"], 1)        # saved as this version's file
        copy = self.folder / "settings.json.v99-20261111-093005"
        self.assertEqual(json.loads(copy.read_text(encoding="utf-8")), saved)
        self.assertTrue(self.path.exists())
        self.assertIn(str(copy), loaded.notes[0])

    def test_a_newer_versions_file_is_not_saved_over_without_a_copy(self):
        saved = default_settings()
        saved["version"] = 99
        self.path.write_text(json.dumps(saved), encoding="utf-8")
        with mock.patch("albummaker.gui.settings.shutil.copy2", side_effect=PermissionError("denied")):
            loaded = load_settings_or_recover(self.path, now=self.NOW)
        self.assertFalse(loaded.can_save)
        self.assertIn("denied", loaded.save_blocked)

    def test_a_choice_this_version_does_not_offer_falls_back_alone(self):
        saved = default_settings()
        saved["trips"] = [{"path": "/photos/Italy", "timezone": ""}]
        saved["library"].update(template="neon", album_spreads="lots", album_template="neon")
        self.path.write_text(json.dumps(saved), encoding="utf-8")
        loaded = load_settings_or_recover(self.path, now=self.NOW)
        self.assertFalse(loaded.recovered)
        self.assertEqual(loaded.settings["trips"], saved["trips"])
        self.assertEqual(loaded.settings["library"]["template"], default_settings()["library"]["template"])
        self.assertEqual(loaded.settings["library"]["album_spreads"], "some")
        self.assertEqual(loaded.settings["library"]["album_template"], "")
        self.assertEqual(len(loaded.notes), 3)
        self.assertTrue(any("neon" in note for note in loaded.notes))
        # the window's own values are still checked strictly when saved
        with self.assertRaises(SettingsError):
            validate_settings(saved)

    def test_file_that_cannot_be_moved_is_left_alone_and_saving_is_blocked(self):
        self.path.write_text("not json", encoding="utf-8")
        with mock.patch("albummaker.gui.settings.os.rename", side_effect=PermissionError("denied")):
            loaded = load_settings_or_recover(self.path, now=self.NOW)
        self.assertTrue(loaded.recovered)
        self.assertIsNone(loaded.moved_to)
        self.assertFalse(loaded.can_save)
        self.assertIn("denied", loaded.move_error)
        self.assertEqual(loaded.settings, default_settings())
        self.assertEqual(self.path.read_text(encoding="utf-8"), "not json")


try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
except Exception:  # PySide6 is optional; the GUI tests above do not need it
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_window(self, **kwargs):
        from albummaker.gui.app import MainWindow
        window = MainWindow(default_settings(), **kwargs)
        self.addCleanup(window.deleteLater)
        return window

    def test_settings_are_not_written_while_the_damaged_file_is_in_place(self):
        window = self.make_window(save_blocked_reason="denied")
        with mock.patch("albummaker.gui.app.save_settings") as save:
            window.library_title.setText("Changed")
            self.assertTrue(window._save_from_ui())
            save.assert_not_called()
        self.assertEqual(window.settings["library"]["title"], "Changed")
        self.assertTrue(window._unsaved_changes())
        self.assertEqual(window.status_label.text(), "Settings are not being saved")

    def test_the_stop_timer_only_kills_the_task_it_was_set_for(self):
        from PySide6.QtCore import QProcess
        window = self.make_window()
        running = QProcess.ProcessState.Running
        stopped_task, new_task = mock.Mock(), mock.Mock()
        stopped_task.state.return_value = new_task.state.return_value = running
        window._process = stopped_task
        timers = []
        with mock.patch.object(window, "_terminate_process"), \
                mock.patch("albummaker.gui.app.QTimer.singleShot", lambda ms, f: timers.append(f)):
            window._stop_process()
        self.assertEqual(len(timers), 1)
        # the task stopped quickly, and the server was started again before the timer fired
        window._process = new_task
        with mock.patch.object(window, "_kill_process_tree") as kill:
            timers[0]()
            kill.assert_not_called()
            window._process = stopped_task          # still the same task: it is killed
            timers[0]()
            kill.assert_called_once()
        window._process = None

    def test_a_server_is_first_asked_to_stop_by_closing_its_input(self):
        from PySide6.QtCore import QProcess
        window = self.make_window()
        task = mock.Mock()
        task.state.return_value = QProcess.ProcessState.Running
        window._process, window._graceful_stop = task, True
        timers = []
        with mock.patch.object(window, "_terminate_process") as terminate, \
                mock.patch("albummaker.gui.app.QTimer.singleShot", lambda ms, f: timers.append(f)):
            window._stop_process()
            task.closeWriteChannel.assert_called_once()
            terminate.assert_not_called()           # not yet: the server may stop by itself
            self.assertEqual(len(timers), 1)
            timers[0]()                             # it did not stop in time
            terminate.assert_called_once()
        window._process = None

    def test_a_server_that_stops_by_itself_when_its_input_closes_is_not_forced(self):
        from PySide6.QtCore import QProcess
        window = self.make_window()
        process = QProcess(window)
        process.finished.connect(window._on_finished)
        script = "import sys\nsys.stdin.read()\nprint('bye')"
        window._process, window._process_kind, window._graceful_stop = process, "server", True
        process.start(sys.executable, ["-c", script])
        self.assertTrue(process.waitForStarted(5000))
        with mock.patch.object(window, "_terminate_process") as terminate, \
                mock.patch.object(window, "_show_problem"):
            window._stop_process()
            self.assertTrue(process.waitForFinished(5000))
            terminate.assert_not_called()
        self.assertEqual(process.exitCode(), 0)

    def test_a_failure_while_reporting_a_finished_task_still_frees_the_window(self):
        window = self.make_window()
        window._process, window._process_kind = mock.Mock(), "build"
        with mock.patch.object(window, "_task_finished", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                window._on_finished(0, None)
        self.assertIsNone(window._process)          # a new task can be started

    def test_print_album_export_does_not_need_the_other_trip_folders(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as out:
            window = self.make_window()
            window._add_trip_item(tmp)
            window._add_trip_item(str(Path(tmp) / "unplugged-disk-trip"))     # does not exist
            window._update_trip_count()
            window.album_radio.setChecked(True)
            window.trip_table.selectRow(0)
            window.output_dir.setText(str(Path(out) / "print"))
            with mock.patch.object(window, "_save_from_ui", return_value=True), \
                    mock.patch("albummaker.gui.app.QMessageBox.warning") as warning, \
                    mock.patch.object(window, "_launch") as launch:
                window._export_print_album()
            warning.assert_not_called()
            launch.assert_called_once()

    def test_a_relative_output_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            window = self.make_window()
            window._add_trip_item(tmp)
            window._update_trip_count()
            window.output_dir.setText("site")
            with mock.patch.object(window, "_save_from_ui", return_value=True), \
                    mock.patch("albummaker.gui.app.QMessageBox.warning") as warning, \
                    mock.patch.object(window, "_launch") as launch:
                window._build_site()
            launch.assert_not_called()
            self.assertIn("complete folder path", warning.call_args[0][2])

    def test_video_utc_offset_uses_a_decimal_point_in_every_language(self):
        from PySide6.QtCore import QLocale
        from PySide6.QtGui import QValidator
        previous = QLocale()
        QLocale.setDefault(QLocale("nl_BE"))
        self.addCleanup(QLocale.setDefault, previous)
        window = self.make_window()
        validator = window.tz_offset.validator()
        self.assertEqual(validator.validate("-5.5", 0)[0], QValidator.State.Acceptable)
        window.tz_offset.setText("-5,5")              # saved by an earlier version
        self.assertEqual(window._settings_from_ui()["build"]["tz_offset"], "-5.5")

    def test_closing_the_window_stops_a_task_without_reporting_a_problem(self):
        from PySide6.QtCore import QProcess
        window = self.make_window()
        process = QProcess(window)
        process.finished.connect(window._on_finished)
        process.start(sys.executable, ["-c", "import time; time.sleep(30)"])
        self.assertTrue(process.waitForStarted(5000))
        window._process, window._process_kind = process, "offline assets"
        window._pending_server_start = True          # the server was to start once it finished
        with mock.patch.object(window, "_save_from_ui", return_value=True), \
                mock.patch.object(window, "_show_problem") as problem, \
                mock.patch.object(window, "_start_server") as start:
            window.close()
        self.assertEqual(process.state(), QProcess.ProcessState.NotRunning)
        problem.assert_not_called()
        start.assert_not_called()

    def test_the_print_albums_multi_line_error_reaches_the_problem_dialog(self):
        window = self.make_window()
        script = ("import sys; print('Indexing'); "
                  "print('AlbumMaker print album: CEWE takes at most 178 pages; it needs 182.'); "
                  "print('To make it fit, do one of these:'); print('  - Choose fewer favourites'); "
                  "sys.exit(1)")
        with mock.patch.object(window, "_show_problem") as problem:
            window._launch("print album", [sys.executable, "-c", script])
            process = window._process
            self.assertTrue(process.waitForFinished(10000))
            from PySide6.QtWidgets import QApplication
            for _ in range(20):
                QApplication.processEvents()
        self.assertIn("182", window._last_problem)
        self.assertIn("Choose fewer favourites", window._last_problem)
        self.assertFalse(window._last_problem.startswith("AlbumMaker"))

    def test_books_that_fit_become_buttons_and_pick_the_book(self):
        window = self.make_window()
        script = ("print('@book fotofabriek|a4-landscape|154|few'); "
                  "print('AlbumMaker print album: too long'); import sys; sys.exit(1)")
        with mock.patch.object(window, "_show_problem") as problem:
            window._launch("print album", [sys.executable, "-c", script])
            self.assertTrue(window._process.waitForFinished(10000))
            from PySide6.QtWidgets import QApplication
            for _ in range(20):
                QApplication.processEvents()
        self.assertEqual(window._suggested_books, [("fotofabriek", "a4-landscape", "154", "few")])
        self.assertEqual(sum("@book fotofabriek" in line for line in window.log_view.toPlainText().splitlines()), 1,
                         "only the command line mentions it; the line itself is not logged")
        with mock.patch.object(window, "_export_print_album") as export:
            window._use_suggested_book("fotofabriek", "a4-landscape", "few")
        self.assertEqual(window.album_provider_combo.currentData(), "fotofabriek")
        self.assertEqual(window.album_format_combo.currentData(), "a4-landscape")
        self.assertEqual(window.album_spreads_combo.currentData(), "few")
        export.assert_called_once()
        window._suggested_books = [("fotofabriek", "a4-landscape", "154", "few")]
        with mock.patch.object(window, "_present_result"), \
                mock.patch("albummaker.gui.app.ResultDialog") as dialog:
            window._show_problem("print album", False)
        buttons = dialog.call_args[0][4]
        self.assertTrue(buttons[0][0].startswith("Use "), buttons[0][0])
        self.assertIn("154 pages", buttons[0][0])
        self.assertEqual([b[0] for b in buttons[-2:]], ["Show activity", "Close"])

    def test_the_app_asks_before_searching_for_a_book_that_fits(self):
        window = self.make_window()
        script = ("print('@search'); print('AlbumMaker print album: too long'); "
                  "import sys; sys.exit(1)")
        with mock.patch.object(window, "_show_problem") as problem:
            window._launch("print album", [sys.executable, "-c", script])
            self.assertTrue(window._process.waitForFinished(10000))
            from PySide6.QtWidgets import QApplication
            for _ in range(20):
                QApplication.processEvents()
        self.assertTrue(window._search_offered)
        self.assertNotIn("@search", window.log_view.toPlainText().replace(script, ""))
        # "Search for a book" exports again with the search switched on; "Not now" shows the problem
        from PySide6.QtWidgets import QMessageBox
        with mock.patch.object(QMessageBox, "exec"), \
                mock.patch.object(QMessageBox, "clickedButton", lambda box: box.buttons()[1]), \
                mock.patch.object(window, "_show_problem") as problem:
            window._offer_book_search("too long")
        problem.assert_called_once()
        self.assertFalse(window._search_offered)

    def test_the_app_asks_whether_to_keep_searching_and_answers_the_search(self):
        window = self.make_window()
        script = ("import sys; print('@more 12|45|1', flush=True); "
                  "print('reply:' + sys.stdin.readline().strip(), flush=True)")
        from PySide6.QtWidgets import QApplication, QMessageBox
        with mock.patch.object(QMessageBox, "exec"), \
                mock.patch.object(QMessageBox, "clickedButton", lambda box: box.buttons()[0]):
            window._launch("print album", [sys.executable, "-c", script])
            import time
            end = time.monotonic() + 15
            while "reply:y" not in window.log_view.toPlainText() and time.monotonic() < end:
                QApplication.processEvents()      # the question is asked from the event loop
                time.sleep(0.02)
        self.assertIn("reply:y", window.log_view.toPlainText())
        self.assertNotIn("@more", window.log_view.toPlainText().replace(script, ""))

    def test_a_running_server_can_be_stopped_and_the_album_exported_in_one_click(self):
        from PySide6.QtCore import QProcess
        window = self.make_window()
        window.album_radio.setChecked(True)
        window.output_dir.setText("C:/albums/out")
        process = mock.Mock()
        process.state.return_value = QProcess.ProcessState.Running
        window._process, window._process_kind, window._server_ready = process, "server", True
        with mock.patch.object(window, "_can_export_album_after_server", return_value=True):
            window._update_workflow()
            self.assertEqual(window.run_button.text(), "Stop server and export album")
            with mock.patch.object(window, "_stop_process") as stop:
                window._handle_run_button()
            stop.assert_called_once()
            self.assertTrue(window._album_after_stop)
        # without a usable album choice the button just stops the server, as before
        window._album_after_stop = False
        with mock.patch.object(window, "_can_export_album_after_server", return_value=False):
            window._update_workflow()
            self.assertEqual(window.run_button.text(), "Stop server")
            with mock.patch.object(window, "_stop_process"):
                window._handle_run_button()
            self.assertFalse(window._album_after_stop)
        window._process = None

    def test_the_album_is_exported_once_the_server_has_stopped(self):
        from PySide6.QtCore import QProcess
        window = self.make_window()
        window._process_kind, window._server_ready, window._stopping = "server", True, True
        window._album_after_stop = True
        with mock.patch.object(window, "_export_print_album") as export, \
                mock.patch.object(window, "_cleanup_process"), mock.patch.object(window, "_update_actions"):
            window._on_finished(0, QProcess.ExitStatus.NormalExit)
        export.assert_called_once()
        self.assertFalse(window._album_after_stop)

    def test_the_book_being_checked_is_shown_while_searching(self):
        window = self.make_window()
        script = "print('@check 2|9|Fotofabriek A4, hardcover')"
        shown = []
        with mock.patch.object(window.status_label, "setText", side_effect=shown.append):
            window._launch("print album", [sys.executable, "-c", script])
            self.assertTrue(window._process.waitForFinished(10000))
            from PySide6.QtWidgets import QApplication
            for _ in range(20):
                QApplication.processEvents()
        self.assertTrue(any("Fotofabriek A4, hardcover (2 of 9)" in text for text in shown), shown)

    def test_the_search_flag_is_only_sent_after_the_user_agreed(self):
        from albummaker.gui.commands import print_album_command
        from albummaker.gui.settings import default_settings
        args = print_album_command(sys.executable, Path("trip"), "out", default_settings())
        self.assertNotIn("--find-books", args)
        args = print_album_command(sys.executable, Path("trip"), "out", default_settings(), find_books=True)
        self.assertIn("--find-books", args)

    def test_clicking_a_use_button_picks_that_book_and_exports(self):
        from PySide6.QtWidgets import QApplication, QPushButton
        window = self.make_window()
        window._suggested_books = [("fotofabriek", "a4-landscape", "154", "few")]
        shown = []
        with mock.patch.object(window, "_present_result", side_effect=shown.append):
            window._show_problem("print album", False)
        use = [b for b in shown[0].findChildren(QPushButton) if b.text().startswith("Use ")]
        self.assertEqual(len(use), 1)
        with mock.patch.object(window, "_export_print_album") as export:
            use[0].click()                      # a real click, as the user does
            for _ in range(10):
                QApplication.processEvents()
        export.assert_called_once()
        self.assertEqual(window.album_provider_combo.currentData(), "fotofabriek")
        self.assertEqual(window.album_format_combo.currentData(), "a4-landscape")
        self.assertEqual(window.album_spreads_combo.currentData(), "few")

    def test_the_print_design_is_chosen_for_the_album_and_remembered(self):
        from albummaker.gui.commands import print_album_command
        from albummaker.gui.settings import default_settings, validate_settings, SettingsError
        window = self.make_window()
        self.assertEqual(window.album_template_combo.currentData(), "")     # follows the site template
        names = [window.album_template_combo.itemData(i) for i in range(window.album_template_combo.count())]
        self.assertEqual(names, ["", "classic", "journal", "scrapbook", "cinema"])
        window.album_template_combo.setCurrentIndex(window.album_template_combo.findData("journal"))
        self.assertEqual(window._settings_from_ui()["library"]["album_template"], "journal")
        settings = default_settings()
        settings["library"]["template"] = "cinema"
        command = print_album_command("python", Path("trip"), "out", settings)
        self.assertEqual(command[command.index("--template") + 1], "cinema")
        command = print_album_command("python", Path("trip"), "out", settings, album_template="scrapbook")
        self.assertEqual(command[command.index("--template") + 1], "scrapbook")
        settings["library"]["album_template"] = "neon"
        with self.assertRaisesRegex(SettingsError, "album_template"):
            validate_settings(settings)
        del settings["library"]["album_template"]
        self.assertEqual(validate_settings(settings)["library"]["album_template"], "")

    def test_sharing_the_page_of_a_highlighted_photo_is_chosen_remembered_and_passed_on(self):
        from albummaker.gui.commands import print_album_command
        from albummaker.gui.settings import default_settings, validate_settings, SettingsError
        window = self.make_window()
        self.assertTrue(window.album_shared_check.isChecked())            # on by default
        window.album_shared_check.setChecked(False)
        self.assertFalse(window._settings_from_ui()["library"]["album_shared"])
        settings = default_settings()
        command = print_album_command("python", Path("trip"), "out", settings)
        self.assertIn("--shared-highlights", command)
        cache = command[command.index("--index-cache") + 1]     # the live server's metadata folder
        self.assertEqual(Path(cache), Path(settings["advanced"]["index_cache"]))
        settings["advanced"]["index_cache"] = ""
        self.assertNotIn("--index-cache", print_album_command("python", Path("trip"), "out", settings))
        settings["advanced"]["index_cache"] = cache
        command = print_album_command("python", Path("trip"), "out", settings, shared_highlights=False)
        self.assertIn("--no-shared-highlights", command)
        self.assertNotIn("--shared-highlights", command)
        settings["library"]["album_shared"] = "yes"
        with self.assertRaisesRegex(SettingsError, "album_shared"):
            validate_settings(settings)
        del settings["library"]["album_shared"]
        self.assertTrue(validate_settings(settings)["library"]["album_shared"])    # older settings files

    def test_a_task_that_asks_a_question_gets_no_input_instead_of_waiting(self):
        window = self.make_window()
        reader = "import sys; print('read', repr(sys.stdin.read()))"
        with mock.patch.object(window, "_update_ffmpeg_button"):
            window._launch("ffmpeg setup", [sys.executable, "-c", reader])
            process = window._process
            self.assertTrue(process.waitForFinished(10000), "the task waited for input")
        window._read_process_output()
        self.assertIn("read ''", window.log_view.toPlainText())

    def test_the_server_is_ready_on_the_port_it_was_started_with(self):
        window = self.make_window()
        window.port.setValue(8123)
        reader = "print('Serving at http://127.0.0.1:8123/', flush=True); import time; time.sleep(30)"
        with mock.patch.object(window, "_show_preparing"), mock.patch.object(window, "_show_server_ready") as ready:
            window._launch("server", [sys.executable, "-c", reader, "--port", "8123"])
            window.port.setValue(9000)                     # changed while it starts
            process = window._process
            self.assertTrue(process.waitForReadyRead(10000))
            window._read_process_output()
            window._stopping = True
            process.kill()
            process.waitForFinished(5000)
        self.assertEqual(window._server_port, "8123")
        ready.assert_called()

    def test_a_character_split_between_two_reads_is_shown_whole(self):
        window = self.make_window()
        name = "Trip 1: \u6771\u4eac\n".encode("utf-8")
        chunks = [name[:10], name[10:]]                   # the cut is inside the first character
        window._process = mock.Mock()
        window._process.readAllStandardOutput.side_effect = chunks
        window._read_process_output()
        window._read_process_output()
        window._process = None
        self.assertIn("Trip 1: \u6771\u4eac", window.log_view.toPlainText())
        self.assertNotIn("\ufffd", window.log_view.toPlainText())

    def test_adding_trips_skips_ones_already_listed_without_asking_the_disk(self):
        from PySide6.QtWidgets import QDialog
        window = self.make_window()
        home = str(Path.home())
        window._add_trip_item(home)
        dialog = mock.MagicMock()
        dialog.exec.return_value = QDialog.DialogCode.Accepted
        dialog.selectedFiles.return_value = [home + os.sep, str(Path.home() / "Pictures")]
        with mock.patch("albummaker.gui.app.QFileDialog", return_value=dialog), \
                mock.patch("albummaker.gui.app.QMessageBox"), \
                mock.patch.object(Path, "resolve", side_effect=AssertionError("asked the disk")):
            window._add_trip()
        self.assertEqual(window._trip_paths(), [home, str(Path.home() / "Pictures")])

    def test_settings_are_saved_normally(self):
        window = self.make_window()
        with mock.patch("albummaker.gui.app.save_settings") as save:
            self.assertTrue(window._save_from_ui())
            save.assert_called_once()
        self.assertFalse(window._unsaved_changes())

    def test_recovery_message_says_what_was_wrong_and_where_the_file_went(self):
        from albummaker.gui.app import settings_recovery_message
        from albummaker.gui.settings import LoadedSettings
        moved = LoadedSettings(default_settings(), Path("/cfg/settings.json"), "bad JSON",
                               Path("/cfg/settings.json.bad-20261111-093005"))
        text = settings_recovery_message(moved)
        self.assertIn("bad JSON", text)
        self.assertIn(str(Path("/cfg/settings.json.bad-20261111-093005")), text)
        kept = LoadedSettings(default_settings(), Path("/cfg/settings.json"), "bad JSON",
                              None, "denied")
        text = settings_recovery_message(kept)
        self.assertIn("denied", text)
        self.assertIn("will not be saved", text)

    def test_task_names_are_written_properly(self):
        from albummaker.gui.app import _task_label, _task_name
        self.assertEqual(_task_name("ffmpeg setup"), "FFmpeg setup")
        self.assertEqual(_task_label("ffmpeg setup"), "FFmpeg setup")
        self.assertEqual(_task_name("offline assets"), "Offline assets")
        self.assertEqual(_task_label("build"), "build")

    def test_help_names_every_control_by_its_on_screen_label(self):
        from PySide6.QtWidgets import QAbstractButton, QDialogButtonBox, QFormLayout, QLabel
        from albummaker.gui.app import _about_text, _help_html
        window = self.make_window()
        text = html.unescape(re.sub(r"<[^>]+>", "", _help_html()))
        text = re.sub(r"\s+", " ", text)
        labels = set()
        for root in (window, window.options_dialog):
            for button in root.findChildren(QAbstractButton):
                # (not the dialog's standard Close button)
                if button.text() and not isinstance(button.parent(), QDialogButtonBox):
                    labels.add(button.text())
            for form in root.findChildren(QFormLayout):
                for row in range(form.rowCount()):
                    item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
                    if item is not None and isinstance(item.widget(), QLabel) and item.widget().text():
                        labels.add(item.widget().text())
        labels |= {"Refresh offline assets", "Hide activity", "Stop server", "Stop task",
                   "Create static site", "Export print album", "Save album to", "Print service",
                   "Album format", "Panoramas across two pages",
                   "Open trip site", "Open editing link (private)"}
        labels |= {window.options_tabs.tabText(i) for i in range(window.options_tabs.count())}
        missing = sorted(label for label in labels
                         if label.replace("&", "").replace("\u2026", "&hellip;") not in text
                         and label.replace("&", "") not in text)
        self.assertEqual(missing, [])
        # the print album: every service and choice the dropdowns offer is explained
        for provider in ("Fotofabriek", "CEWE", "Albelli", "smartphoto"):
            self.assertIn(provider, text)
        for term in ("(PDF)", "hardcover, softcover, layflat, spiral", "vlakliggend",
                     "EXPORT-INFO.html", "200 DPI", "Never", "Few", "Some", "Many",
                     "Full page", "Spread", "--cover-only"):
            self.assertIn(term, text)
        self.assertIn("https://github.com/pajotsetrapper/AlbumMaker/issues", _help_html())
        self.assertIn("PolyForm Noncommercial 1.0.0", _about_text())

    def test_ready_window_shows_the_network_address_and_the_editing_link(self):
        from unittest import mock
        from albummaker.gui import app as gui_app
        window = self.make_window()
        window.port.setValue(8123)
        shown = []
        window._present_result = shown.append
        window._server_url = "http://127.0.0.1:8123/"
        window._server_port = "8123"                         # (as _launch remembers it)
        window._editor_url = "http://192.168.1.20:8123/?key=abc"
        window._server_lan = True
        with mock.patch.object(gui_app, "_lan_ip", return_value="192.168.1.20"):
            window._show_server_ready()
        texts = [label.text() for label in shown[-1].findChildren(gui_app.QLabel)]
        self.assertIn("http://192.168.1.20:8123/", texts)
        self.assertIn("http://192.168.1.20:8123/?key=abc", texts)
        self.assertNotIn("http://127.0.0.1:8123/", texts)
        # without LAN access only this computer can connect, so the local address stays and says why
        window._server_lan = False
        window._editor_url = ""
        window._show_server_ready()
        texts = " ".join(label.text() for label in shown[-1].findChildren(gui_app.QLabel))
        self.assertIn("http://127.0.0.1:8123/", texts)
        self.assertIn("Allow other devices on my network", texts)
        self.assertNotIn("Editing link", texts)
        # even if a link was reported, it is hidden while nobody needs it (no LAN, checkbox off)
        window._editor_url = "http://127.0.0.1:8123/?key=abc"
        window._show_server_ready()
        texts = " ".join(label.text() for label in shown[-1].findChildren(gui_app.QLabel))
        self.assertNotIn("Editing link", texts)
        self.assertNotIn("key=abc", texts)
        buttons = [b.text() for b in shown[-1].findChildren(gui_app.QPushButton)]
        self.assertNotIn("Open editing link (private)", buttons)
        # with LAN on, the link is how other devices edit; this computer does not need it
        window._server_lan = True
        window._editor_url = "http://192.168.1.20:8123/?key=abc"
        with mock.patch.object(gui_app, "_lan_ip", return_value="192.168.1.20"):
            window._show_server_ready()
        texts = " ".join(label.text() for label in shown[-1].findChildren(gui_app.QLabel))
        self.assertIn("Editing link for other devices", texts)
        self.assertIn("This computer can edit without the link", texts)
        buttons = [b.text() for b in shown[-1].findChildren(gui_app.QPushButton)]
        self.assertIn("Open editing link (private)", buttons)
        # with the checkbox on, even this computer needs it
        window._server_lan = False
        window._server_editor_link_only = True
        window._editor_url = "http://127.0.0.1:8123/?key=abc"
        window._show_server_ready()
        texts = " ".join(label.text() for label in shown[-1].findChildren(gui_app.QLabel))
        self.assertIn("editing only works in a browser opened with it", texts)
        self.assertIn("Editing needs this link, even on this computer", texts)

    def test_support_dialog_offers_both_donation_links(self):
        from unittest import mock
        from PySide6.QtWidgets import QDialog, QPushButton
        from albummaker.gui import app as gui_app
        window = self.make_window()
        self.assertEqual(window.support_button.objectName(), "support")
        self.assertTrue(window.support_button.toolTip())
        shown = []
        with mock.patch.object(QDialog, "exec", lambda dialog: shown.append(dialog) or 0):
            window.support_button.click()
        self.assertEqual(len(shown), 1)
        buttons = {b.objectName(): b for b in shown[0].findChildren(QPushButton)}
        opened = []
        with mock.patch.object(gui_app.QDesktopServices, "openUrl",
                               side_effect=lambda url: opened.append(url.toString()) or True):
            buttons["kofi"].click()
            buttons["sponsors"].click()
        self.assertEqual(opened, ["https://ko-fi.com/pietercoppens",
                                  "https://github.com/sponsors/pajotsetrapper"])
        for name in ("kofi", "sponsors"):
            self.assertTrue(buttons[name].toolTip())
        help_text = gui_app._help_html()
        for label in ("\u2665 Support", "Buy me a coffee on Ko-fi", "Sponsor on GitHub"):
            self.assertIn(label, help_text)

    def test_a_link_that_cannot_open_is_copied_instead(self):
        from unittest import mock
        from PySide6.QtWidgets import QApplication
        from albummaker.gui import app as gui_app
        window = self.make_window()
        with mock.patch.object(gui_app.QDesktopServices, "openUrl", return_value=False), \
                mock.patch.object(gui_app.QMessageBox, "information") as info:
            window._open_link(gui_app.KOFI_URL)
        self.assertEqual(QApplication.clipboard().text(), gui_app.KOFI_URL)
        info.assert_called_once()

    def test_every_input_control_has_a_tooltip(self):
        from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QLineEdit,
                                       QPlainTextEdit, QSpinBox)
        window = self.make_window()
        window._add_trip_item(str(Path.home()))
        missing = []
        for root in (window, window.options_dialog):
            for kind in (QAbstractButton, QComboBox, QPlainTextEdit, QSpinBox):
                for widget in root.findChildren(kind):
                    if not widget.toolTip():
                        missing.append(f"{type(widget).__name__} {getattr(widget, 'text', lambda: '')()}")
            for widget in root.findChildren(QLineEdit):
                # a combo or spin box's own line edit uses that box's tooltip
                if not widget.toolTip() and not isinstance(widget.parent(),
                                                           (QComboBox, QAbstractSpinBox)):
                    missing.append(f"QLineEdit {widget.placeholderText()}")
        self.assertEqual(missing, [])

    def test_print_services_that_make_pdfs_are_marked(self):
        from PySide6.QtCore import Qt
        window = self.make_window()
        combo = window.album_provider_combo
        self.assertEqual([combo.itemText(i) for i in range(combo.count())],
                         ["Fotofabriek (PDF)", "CEWE (PDF)", "Albelli", "smartphoto"])
        self.assertEqual([combo.itemData(i) for i in range(combo.count())],
                         ["fotofabriek", "cewe", "albelli", "smartphoto"])   # keys stay plain
        self.assertIn("PDF", combo.itemData(0, Qt.ItemDataRole.ToolTipRole))
        self.assertIn("no PDF", combo.itemData(2, Qt.ItemDataRole.ToolTipRole))
        self.assertIn("(PDF)", combo.toolTip())

    def test_each_print_service_remembers_the_format_chosen_for_it(self):
        window = self.make_window()
        combo, formats = window.album_provider_combo, window.album_format_combo
        formats.setCurrentIndex(formats.findData("30x30-square"))
        combo.setCurrentIndex(combo.findData("cewe"))
        self.assertEqual(formats.currentData(), DEFAULT_FORMATS["cewe"])
        combo.setCurrentIndex(combo.findData("fotofabriek"))
        self.assertEqual(formats.currentData(), "30x30-square")

    def test_the_result_window_uses_what_the_export_started_with(self):
        from PySide6.QtWidgets import QLabel
        window = self.make_window()
        shown = []
        window._present_result = lambda dialog: shown.append(dialog)
        window.album_format_combo.setCurrentIndex(window.album_format_combo.findData("30x30-square-layflat"))
        window.output_dir.setText("started-here")
        window._album_run = {"folder": str(Path("started-here").resolve()), "provider": "fotofabriek",
                             "format": "30x30-square-layflat"}
        # the user changes the screen while the export runs
        window.album_provider_combo.setCurrentIndex(window.album_provider_combo.findData("albelli"))
        window.output_dir.setText("somewhere-else")
        window._show_print_album_done()
        text = " ".join(label.text() for label in shown[0].findChildren(QLabel))
        self.assertIn("Fotofabriek", text)
        self.assertIn("blank first", text)       # layflat: two more PDF pages than page images
        self.assertNotIn("hardcover", text)
        self.assertIn("started-here", " ".join(label.text() for label in shown[0].findChildren(QLabel)))

    def test_the_folder_cannot_change_while_a_print_album_is_exported(self):
        from types import SimpleNamespace
        from PySide6.QtCore import QProcess
        window = self.make_window()
        window._process_kind = "print album"
        window._process = SimpleNamespace(state=lambda: QProcess.ProcessState.Running)
        window._update_workflow()
        self.assertFalse(window.output_dir.isEnabled())
        self.assertFalse(window.browse_output_button.isEnabled())

    def _window_with_trips(self, paths):
        from albummaker.gui.app import MainWindow
        settings = default_settings()
        settings["trips"] = [{"path": path, "timezone": ""} for path in paths]
        window = MainWindow(settings)
        self.addCleanup(window.deleteLater)
        return window

    def test_trips_are_sorted_by_date_once_a_task_has_read_them_and_the_order_is_saved(self):
        from albummaker.print_formats import TRIP_LINE
        from albummaker.gui.app import ZONE_ROLE
        window = self._window_with_trips(["/photos/old", "/photos/new", "/photos/mid"])
        window._library_paths = window._trip_paths()
        window.trip_table.item(0, 1).setData(ZONE_ROLE, "Asia/Tokyo")      # the zone follows its trip
        window._process = mock.Mock()
        window._process_kind = "build"
        window._output_decoder = __import__("codecs").getincrementaldecoder("utf-8")()
        window._log_remainder = ""
        lines = f"{TRIP_LINE}1|2022-03-01\n{TRIP_LINE}2|2025-08-09\n{TRIP_LINE}3|2024-01-15\n"
        window._process.readAllStandardOutput.return_value = lines.encode()
        window._read_process_output()
        window._process = None
        self.assertNotIn(TRIP_LINE.strip(), window.log_view.toPlainText())    # not shown as log text
        self.assertEqual([Path(p).name for p in window._trip_paths()], ["old", "new", "mid"])  # not yet
        with mock.patch("albummaker.gui.app.QTimer.singleShot"):
            window._sort_trips_by_date()
        self.assertEqual([Path(p).name for p in window._trip_paths()], ["new", "mid", "old"])
        self.assertEqual(window.trip_table.item(2, 1).data(ZONE_ROLE), "Asia/Tokyo")
        saved = window._settings_from_ui()["trips"]
        self.assertEqual([Path(trip["path"]).name for trip in saved], ["new", "mid", "old"])
        self.assertTrue(window._save_timer.isActive())          # the new order is written to disk

    def test_sorting_the_trips_keeps_the_selection_and_unread_trips_go_last(self):
        window = self._window_with_trips(["/photos/a", "/photos/b", "/photos/c"])
        window._trip_dates = {str(Path("/photos/b")): "2024-01-01", str(Path("/photos/c")): "2025-01-01"}
        window.trip_table.selectRow(1)                              # b
        window._sort_trips_by_date()
        self.assertEqual([Path(p).name for p in window._trip_paths()], ["c", "b", "a"])
        selected = window.trip_table.selectionModel().selectedRows()
        self.assertEqual([window.trip_table.item(i.row(), 0).text() for i in selected], ["b"])

    def test_an_already_sorted_list_is_left_alone(self):
        window = self._window_with_trips(["/photos/b", "/photos/a"])
        window._trip_dates = {str(Path("/photos/b")): "2025-01-01", str(Path("/photos/a")): "2024-01-01"}
        window._save_timer.stop()
        window._sort_trips_by_date()
        self.assertFalse(window._save_timer.isActive())

    def test_a_trip_line_is_matched_to_the_library_file_that_was_written(self):
        from albummaker.print_formats import TRIP_LINE
        window = self._window_with_trips(["/photos/a", "/photos/b"])
        window._library_paths = window._trip_paths()
        window._process = mock.Mock()
        window._process_kind = "server"
        window._output_decoder = __import__("codecs").getincrementaldecoder("utf-8")()
        window._log_remainder = ""
        window._process.readAllStandardOutput.return_value = (
            f"{TRIP_LINE}2|2024-06-01\n{TRIP_LINE}9|2030-01-01\n{TRIP_LINE}x|2031-01-01\n").encode()
        window._read_process_output()
        window._process = None
        self.assertEqual(window._trip_dates, {window._trip_paths()[1]: "2024-06-01"})

    def test_selecting_a_trip_starts_from_the_print_choices_saved_in_the_editor(self):
        window = self.make_window()
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "trip_content.json").write_text(json.dumps({"print": {
                "provider": "smartphoto", "format": "l-spiral-square", "spreads": "few",
                "shared": False}}), encoding="utf-8")
            window._add_trip_item(tmp)
            window._update_trip_count()
            window.album_radio.setChecked(True)
            window.trip_table.selectRow(0)
            self.assertEqual(window.album_provider_combo.currentData(), "smartphoto")
            self.assertEqual(window.album_format_combo.currentData(), "l-spiral-square")
            self.assertEqual(window.album_spreads_combo.currentData(), "few")
            self.assertFalse(window.album_shared_check.isChecked())
            # a trip without a saved choice leaves the settings as they are
            with tempfile.TemporaryDirectory() as other:
                window._add_trip_item(other)
                window._update_trip_count()
                window.trip_table.clearSelection()
                window.trip_table.selectRow(1)
                self.assertEqual(window.album_provider_combo.currentData(), "smartphoto")
            # a damaged file is ignored, not an error
            (Path(tmp) / "trip_content.json").write_text("{not json", encoding="utf-8")
            window.trip_table.clearSelection()
            window.trip_table.selectRow(0)

    def test_a_choice_made_in_the_browser_after_selecting_the_trip_is_used_when_exporting(self):
        window = self.make_window()
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as out:
            content = Path(tmp) / "trip_content.json"
            content.write_text(json.dumps({"print": {"provider": "fotofabriek", "format": "a4-landscape"}}),
                               encoding="utf-8")
            window._add_trip_item(tmp)
            window._update_trip_count()
            window.album_radio.setChecked(True)
            window.trip_table.selectRow(0)
            window.output_dir.setText(str(Path(out) / "print"))
            self.assertEqual(window.album_format_combo.currentData(), "a4-landscape")

            def export():
                with mock.patch.object(window, "_save_from_ui", return_value=True), \
                        mock.patch.object(window, "_prepare_library", return_value=None), \
                        mock.patch.object(window, "_launch") as launch:
                    window._export_print_album()
                return launch.call_args[0][1]

            # the editor in the browser saves another book while this window stays open
            content.write_text(json.dumps({"print": {"provider": "smartphoto", "format": "l-spiral-square",
                                                     "spreads": "few", "shared": False}}), encoding="utf-8")
            arguments = export()
            self.assertEqual(arguments[arguments.index("--provider") + 1], "smartphoto")
            self.assertEqual(arguments[arguments.index("--album-format") + 1], "l-spiral-square")
            self.assertEqual(arguments[arguments.index("--spreads") + 1], "few")
            self.assertIn("--no-shared-highlights", arguments)
            # a choice made in this window afterwards wins: the file has not changed since
            window.album_format_combo.setCurrentIndex(window.album_format_combo.findData("l-spiral-portrait"))
            arguments = export()
            self.assertEqual(arguments[arguments.index("--album-format") + 1], "l-spiral-portrait")

    def test_print_album_workflow_requires_one_trip(self):
        window = self.make_window()
        with tempfile.TemporaryDirectory() as tmp:
            window._add_trip_item(tmp)
            window._update_trip_count()
            window.album_radio.setChecked(True)
            window.output_dir.setText(str(Path(tmp) / "print"))
            self.assertFalse(window.run_button.isEnabled())
            window.trip_table.selectRow(0)
            self.assertTrue(window.run_button.isEnabled())
            self.assertFalse(window.output_row.isHidden())
            self.assertEqual(window.output_label.text(), "Save album to")
            self.assertFalse(window.album_format_row.isHidden())
            self.assertEqual(window.album_provider_combo.currentData(), "fotofabriek")
            self.assertEqual(window.album_provider_combo.findData("blurb"), -1)
            window.album_provider_combo.setCurrentIndex(
                window.album_provider_combo.findData("fotofabriek")
            )
            self.assertEqual(
                window.album_format_combo.count(), len(formats_for_provider("fotofabriek"))
            )
            self.assertEqual(window.album_format_combo.currentData(), "a4-portrait")
            window.album_format_combo.setCurrentIndex(
                window.album_format_combo.findData("30x30-square")
            )
            self.assertEqual(window._settings_from_ui()["library"]["album_format"], "30x30-square")
            window.album_provider_combo.setCurrentIndex(
                window.album_provider_combo.findData("cewe")
            )
            self.assertEqual(
                window.album_format_combo.count(), len(formats_for_provider("cewe"))
            )
            self.assertEqual(
                window.album_format_combo.currentData(), "large-portrait-hardcover"
            )
            self.assertEqual(window._settings_from_ui()["library"]["album_provider"], "cewe")
            window.album_provider_combo.setCurrentIndex(
                window.album_provider_combo.findData("albelli")
            )
            self.assertEqual(
                window.album_format_combo.count(), len(formats_for_provider("albelli"))
            )
            self.assertEqual(window.album_format_combo.currentData(), "large-landscape")
            window.album_provider_combo.setCurrentIndex(
                window.album_provider_combo.findData("smartphoto")
            )
            self.assertEqual(
                window.album_format_combo.count(), len(formats_for_provider("smartphoto"))
            )
            self.assertEqual(
                window.album_format_combo.currentData(), "l-hardcover-landscape"
            )
            self.assertEqual(window._settings_from_ui()["library"]["album_provider"], "smartphoto")

            self.assertFalse(window.album_spreads_row.isHidden())
            self.assertEqual(window.album_spreads_combo.currentData(), "some")
            self.assertEqual(
                [window.album_spreads_combo.itemData(i)
                 for i in range(window.album_spreads_combo.count())],
                ["off", "few", "some", "many"],
            )
            window.album_spreads_combo.setCurrentIndex(window.album_spreads_combo.findData("few"))
            self.assertEqual(window._settings_from_ui()["library"]["album_spreads"], "few")


    def test_trip_rows_hold_plain_text_and_no_per_row_widgets(self):
        from albummaker.gui.app import ZONE_ROLE
        window = self.make_window()
        window._add_trip_item(str(Path.home()), "")
        window._add_trip_item(str(Path.home() / "x"), "Europe/Paris")
        table = window.trip_table
        self.assertIsNone(table.cellWidget(0, 1))      # the 500-entry combo is made only when editing
        self.assertIsNone(table.cellWidget(1, 1))
        self.assertEqual(table.item(0, 1).text(), "Automatic")
        self.assertEqual(table.item(1, 1).text(), timezone_label("Europe/Paris"))
        self.assertIn("Europe/Paris", table.item(1, 1).toolTip())     # the IANA name is on hover
        self.assertEqual(table.item(1, 1).data(ZONE_ROLE), "Europe/Paris")
        self.assertEqual([t["timezone"] for t in window._settings_from_ui()["trips"]], ["", "Europe/Paris"])

    def test_editing_a_time_zone_resolves_what_was_picked_or_typed(self):
        from albummaker.gui.app import TimeZoneDelegate, ZONE_ROLE
        window = self.make_window()
        window._add_trip_item(str(Path.home()), "Europe/Paris")
        model = window.trip_table.model()
        index = model.index(0, 1)
        delegate = TimeZoneDelegate(window.trip_table)

        def edit(text=None, current=None):
            editor = delegate.createEditor(window.trip_table, None, index)
            delegate.setEditorData(editor, index)
            if current is not None:
                editor.setCurrentIndex(current)
            if text is not None:
                editor.setCurrentIndex(-1)
                editor.setEditText(text)
            delegate.setModelData(editor, model, index)
            return index.data(ZONE_ROLE), index.data()

        # the editor opens on the trip's current zone
        editor = delegate.createEditor(window.trip_table, None, index)
        delegate.setEditorData(editor, index)
        self.assertEqual(editor.currentData(), "Europe/Paris")
        brussels, bangkok = timezone_label("Europe/Brussels"), timezone_label("Asia/Bangkok")
        tokyo = timezone_label("Asia/Tokyo")
        # (the list does not depend on where the computer running the tests is)
        with mock.patch("albummaker.timezones.local_timezone_name", return_value="Asia/Tokyo"):
            self.assertEqual(edit(text=brussels.lower()), ("Europe/Brussels", brussels))
            self.assertEqual(edit(text="Asia/Bangkok"), ("Asia/Bangkok", bangkok))
            self.assertEqual(edit(text="not a zone"), ("Asia/Bangkok", bangkok))   # unchanged
            self.assertEqual(edit(text="brussels"), ("Europe/Brussels", brussels))  # just the city
            # this computer's zone is listed as "... · this computer"; its plain label works too
            self.assertEqual(edit(text=tokyo), ("Asia/Tokyo", tokyo))
            self.assertEqual(edit(text="automatic"), ("", "Automatic"))
            self.assertEqual(edit(text=""), ("", "Automatic"))

    def test_the_time_zone_list_has_pinned_zones_separators_and_remembers_picks(self):
        from PySide6.QtCore import Qt
        from albummaker.gui.app import TimeZoneDelegate, ZONE_ROLE
        window = self.make_window()
        window._add_trip_item(str(Path.home()), "Europe/Paris")
        model = window.trip_table.model()
        index = model.index(0, 1)
        picked = []
        delegate = TimeZoneDelegate(window.trip_table, recent_zones=lambda: ["Asia/Tokyo"],
                                    remember_zone=picked.append)
        with mock.patch("albummaker.timezones.local_timezone_name", return_value="Europe/Brussels"):
            editor = delegate.createEditor(window.trip_table, None, index)
        delegate.setEditorData(editor, index)
        self.assertEqual(editor.itemText(0), "Automatic")
        self.assertEqual(editor.itemData(2), "Europe/Brussels")       # this computer, after a separator
        self.assertEqual(editor.itemData(3), "Asia/Tokyo")            # then the recent zones
        self.assertEqual(editor.itemData(4), "UTC")
        separators = [row for row in range(editor.count())
                      if editor.itemData(row, Qt.ItemDataRole.AccessibleDescriptionRole) == "separator"]
        self.assertEqual(separators, [1, 5])
        self.assertEqual(editor.currentData(), "Europe/Paris")        # opens on the trip's own zone
        zones = [editor.itemData(row) for row in range(editor.count()) if row not in separators]
        self.assertEqual(len(zones), len(set(zones)))                 # nothing listed twice
        editor.setCurrentIndex(editor.findData("Asia/Tokyo"))
        delegate.setModelData(editor, model, index)
        self.assertEqual((index.data(ZONE_ROLE), picked), ("Asia/Tokyo", ["Asia/Tokyo"]))
        delegate.setModelData(editor, model, index)                   # same zone again: not a new pick
        self.assertEqual(picked, ["Asia/Tokyo"])

    def test_a_picked_time_zone_is_remembered_and_saved_with_the_settings(self):
        window = self.make_window()
        window._connect_persistence()
        window._save_timer.stop()
        window._remember_time_zone("Asia/Tokyo")
        window._remember_time_zone("Europe/Paris")
        window._remember_time_zone("Asia/Tokyo")
        self.assertEqual(window._settings_from_ui()["recent_time_zones"], ["Asia/Tokyo", "Europe/Paris"])
        self.assertTrue(window._save_timer.isActive())

    def test_a_changed_time_zone_is_saved(self):
        from albummaker.gui.app import ZONE_ROLE
        window = self.make_window()
        window._add_trip_item(str(Path.home()), "")
        window._connect_persistence()
        window._save_timer.stop()
        item = window.trip_table.item(0, 1)
        item.setData(ZONE_ROLE, "Asia/Tokyo")
        item.setText("Tokyo (Asia/Tokyo)")
        self.assertTrue(window._save_timer.isActive())

    def test_missing_folders_are_reported_by_the_background_check(self):
        import time
        window = self.make_window()
        here = str(Path.home())
        gone = str(Path(tempfile.gettempdir()) / "albummaker-no-such-folder-xyz")
        window._add_trip_item(here)
        window._add_trip_item(gone)
        window._check_folders(window._trip_paths())
        deadline = time.monotonic() + 5
        while window._folder_checker.busy and time.monotonic() < deadline:
            time.sleep(0.02)
        window._apply_folder_results()
        self.assertNotIn("Folder not found", window.trip_table.item(0, 0).toolTip())
        self.assertIn("Folder not found", window.trip_table.item(1, 0).toolTip())


class RunProgressTests(unittest.TestCase):
    def test_the_print_album_shows_its_phases_and_counts_pages(self):
        from albummaker.print_formats import PAGE_LINE, PHASE_LINE
        progress = RunProgress("print album")
        self.assertIsNone(progress.fraction)          # busy until the export says where it is
        seen = []
        for line in (f"{PHASE_LINE}reading", f"{PHASE_LINE}planning", f"{PHASE_LINE}drawing|40",
                     f"{PAGE_LINE}1|40", f"{PAGE_LINE}20|40", f"{PAGE_LINE}40|40",
                     f"{PHASE_LINE}covers", f"{PHASE_LINE}pdf", f"{PHASE_LINE}wrap"):
            self.assertTrue(progress.feed(line))
            seen.append((progress.detail, progress.fraction))
        self.assertEqual(seen[3][0], "Drawing page 1 of 40")
        self.assertEqual(seen[4][0], "Drawing page 20 of 40")
        self.assertAlmostEqual(seen[4][1], 0.45)       # half way through the drawing share
        fractions = [fraction for _text, fraction in seen]
        self.assertEqual(fractions, sorted(fractions))   # the bar never goes back
        self.assertFalse(progress.feed(f"{PHASE_LINE}wrap"))     # nothing new to show

    def test_drawing_both_image_and_pdf_pages_counts_up_to_the_combined_total(self):
        from albummaker.print_formats import PAGE_LINE, PHASE_LINE
        progress = RunProgress("print album")
        progress.feed(f"{PHASE_LINE}drawing|20")
        progress.feed(f"{PAGE_LINE}20|20")
        self.assertLessEqual(progress.fraction, 0.80)

    """The progress pop-up reads the task's output lines and says what is going on."""

    def test_a_server_starting_says_so_before_any_line_arrives(self):
        progress = RunProgress("server")
        self.assertEqual(progress.heading, "Preparing your trips\u2026")
        self.assertIsNone(progress.fraction)                    # "busy", not a made-up percentage
        self.assertIn("keep AlbumMaker open", progress.hint)

    def test_a_server_names_the_trip_it_is_reading(self):
        progress = RunProgress("server")
        self.assertTrue(progress.feed("=== Trip 2 of 3: C:\\Photos\\Italy 2026  ->  /italy-2026/ ==="))
        self.assertIn("Trip 2 of 3: Italy 2026", progress.detail)
        progress.feed("Indexing C:\\Photos\\Italy 2026 ...")
        self.assertIn("Reading the photos and videos in Italy 2026", progress.detail)
        progress.feed("Found 120 media files (0 without a usable capture date, filed under Unsorted; 3 with GPS location).")
        self.assertIn("Found 120 photos and videos", progress.detail)
        progress.feed("Grouped into 6 day(s).")
        self.assertIn("Making the pages", progress.detail)
        self.assertAlmostEqual(progress.fraction, 1 / 3)        # two trips to go, one library of three

    def test_a_single_trip_has_no_trip_x_of_y(self):
        progress = RunProgress("server")
        progress.feed("Indexing /photos/Norway ...")
        self.assertEqual(progress.detail, "Reading the photos and videos in Norway\u2026")

    def test_a_site_build_shows_how_far_it_is(self):
        progress = RunProgress("build")
        progress.feed("Processing 4 file(s) with 2 worker process(es)...")
        self.assertEqual(progress.fraction, 0)
        progress.feed("[1/4] image IMG_1.jpg")
        progress.feed("[3/4] video MOV_2.mp4")
        self.assertEqual(progress.fraction, 0.75)
        self.assertEqual(progress.detail, "Preparing photo 3 of 4")

    def test_the_bar_of_a_library_build_counts_across_all_trips(self):
        progress = RunProgress("build")
        progress.feed("=== Trip 2 of 4: /photos/b  ->  /out/b ===")
        progress.feed("Processing 10 file(s) with 2 worker process(es)...")
        progress.feed("[5/10] image x.jpg")
        self.assertAlmostEqual(progress.fraction, (1 + 0.5) / 4)

    def test_unrelated_lines_change_nothing(self):
        progress = RunProgress("server")
        self.assertFalse(progress.feed("Maps and fonts load from the internet."))
        self.assertFalse(progress.feed(""))
        self.assertEqual(progress.detail, "Starting the server\u2026")

    def test_nothing_to_do_is_said_in_words(self):
        progress = RunProgress("build")
        progress.feed("Nothing to (re)generate.")
        self.assertIn("already up to date", progress.detail)

    def test_the_offline_download_explains_itself(self):
        progress = RunProgress("offline assets")
        self.assertIn("only needed once", progress.detail)
        self.assertIn("starts by itself", progress.hint)


if __name__ == "__main__":
    unittest.main()
