import tempfile, unittest
from pathlib import Path
from unittest import mock

from albummaker import gpx

GPX = ('<gpx><trk><trkseg>'
       '<trkpt lat="50.1" lon="4.1"><ele>12.5</ele><time>2026-05-01T10:00:00Z</time></trkpt>'
       '<trkpt lat="50.2" lon="4.2"><time>2026-05-01T10:01:00Z</time></trkpt>'
       '</trkseg></trk></gpx>')


class GpxCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "a.gpx"
        self.file.write_text(GPX)
        self.cache_file = Path(tmp.name) / "trip.gpx.bin"

    def load(self):
        cache = gpx.GpxCache(self.cache_file)
        got = cache.read(self.file)
        cache.save()
        return got

    def test_cached_points_equal_parsed_ones(self):
        parsed = gpx.read_gpx(self.file, elevations=True)
        self.assertEqual(self.load(), parsed)
        with mock.patch.object(gpx, "read_gpx") as read:
            self.assertEqual(self.load(), parsed)
        read.assert_not_called()

    def test_changed_file_is_read_again(self):
        self.load()
        self.file.write_text(GPX.replace("50.2", "50.25"))
        self.assertEqual(self.load()[0][1][1], 50.25)

    def test_damaged_cache_is_ignored(self):
        self.load()
        whole = self.cache_file.read_bytes()
        # (cut short by whole points too: array.fromfile then raises EOFError)
        for damaged in (whole[:-5], whole[:-8], whole[:-32], b"nonsense", b""):
            self.cache_file.write_bytes(damaged)
            self.assertEqual(self.load(), gpx.read_gpx(self.file, elevations=True))
