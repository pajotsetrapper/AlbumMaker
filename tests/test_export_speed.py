# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""The speed-ups of the print export must not change what it produces."""
from __future__ import annotations

import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
