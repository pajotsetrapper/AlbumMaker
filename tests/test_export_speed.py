# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""The speed-ups of the print export must not change what it produces."""
from __future__ import annotations

import io
import threading
import time
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from PIL import Image

from tests.helpers import TempDirMixin, make_jpeg, write_json

from albummaker import print_album as P


class ExportSpeedTests(TempDirMixin, unittest.TestCase):
    def _export(self, root, name, workers):
        args = P.build_parser().parse_args([
            "-i", str(root / "trip"), "-o", str(root / name), "--template", "classic",
            "--no-date-check", "--no-gpx", "--no-places", "--dpi", "100", "--spreads", "many",
            "--provider", "fotofabriek", "--album-format", "a4-landscape"])
        with patch.object(P, "_RENDER_WORKERS", workers), patch.object(P, "VersaTilesRenderer"):
            P.export_album(args)
        return {path.name: path.read_bytes() for path in (root / name / "pages").glob("*.jpg")}

    def test_parallel_rendering_writes_the_same_pages(self):
        root = self.make_tmp()
        photos = {}
        for index in range(20):
            name = f"{index:02d}.jpg"
            size = (900, 300) if index % 5 == 0 else (400, 300) if index % 2 else (300, 400)
            make_jpeg(root / "trip" / name, f"2026:05:01 09:{index:02d}:00", size=size,
                      color=(index * 12, 90, 200 - index * 8))
            photos[name] = {"favorite": True, "caption": "A short note." if index % 3 == 0 else ""}
        write_json(root / "trip" / "trip_content.json", {"photos": photos})
        one = self._export(root, "one", 1)
        four = self._export(root, "four", 4)
        self.assertTrue(one)
        self.assertEqual(one, four)

    def test_searching_books_on_several_cores_gives_the_same_answer(self):
        root = self.make_tmp()
        photos = {}
        for index in range(80):      # a page each: too long for the smallest CEWE book
            name = f"{index:02d}.jpg"
            make_jpeg(root / "trip" / name, f"2026:05:01 09:{index // 60:02d}:{index % 60:02d}",
                      size=(40, 30), color=(index * 3, 90, 100))
            photos[name] = {"favorite": True, "layout": "full"}
        write_json(root / "trip" / "trip_content.json", {"photos": photos})

        def message(cores):
            args = P.build_parser().parse_args([
                "-i", str(root / "trip"), "-o", str(root / f"out{cores}"), "--no-date-check",
                "--no-gpx", "--no-places", "--provider", "cewe",
                "--album-format", "compact-landscape-hardcover"])
            output = io.StringIO()
            with patch.object(P, "_machine_cores", return_value=cores), \
                    patch.object(P, "VersaTilesRenderer"), redirect_stdout(output), \
                    self.assertRaises(ValueError) as raised:
                P.export_album(args)
            return str(raised.exception), output.getvalue()

        alone, _ = message(1)
        together, log = message(4)
        self.assertIn("These were checked with your photos and fit", alone)
        self.assertEqual(alone, together)
        self.assertIn("Using 4 processor cores.", log)
        self.assertNotIn("A worker process stopped", log)

    def test_drawing_threads_ask_for_one_map_at_a_time(self):
        busy = threading.Lock()
        overlaps = []

        class Renderer:
            def render(self):
                if not busy.acquire(blocking=False):
                    overlaps.append(True)
                    return Image.new("RGB", (1, 1))
                time.sleep(0.01)
                busy.release()
                return Image.new("RGB", (1, 1))

        shared = P._OneMapAtATime(Renderer())
        threads = [threading.Thread(target=shared.render) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(overlaps, [])


if __name__ == "__main__":
    unittest.main()
