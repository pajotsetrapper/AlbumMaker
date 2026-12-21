import os, tempfile, unittest
from pathlib import Path
from unittest import mock

from albummaker import scan
from albummaker.metadata import MetadataCache


class DedupeCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache_file = self.root / "idx.json"
        for name, data in (("a.jpg", b"x" * 100), ("b.jpg", b"x" * 100), ("c.jpg", b"y" * 7)):
            (self.root / name).write_bytes(data)

    def run_dedupe(self, deduped=True):
        cache = MetadataCache(self.cache_file, None)
        groups = scan.dedupe_groups(scan.collect_candidates(self.root), cache,
                                    scan.relative_namer(self.root)) if deduped else []
        cache.save(set(), deduped=deduped)
        return [p.name for p, _, _ in groups]

    def test_unique_sizes_are_not_read(self):
        with mock.patch.object(scan, "fast_fingerprint", wraps=scan.fast_fingerprint) as fp:
            self.run_dedupe()
        self.assertEqual(sorted(c.args[0].name for c in fp.call_args_list), ["a.jpg", "b.jpg"])

    def test_match_is_remembered_until_a_file_changes(self):
        self.assertEqual(self.run_dedupe(), ["a.jpg", "c.jpg"])
        with mock.patch.object(scan, "same_file_content") as compare:
            self.assertEqual(self.run_dedupe(), ["a.jpg", "c.jpg"])
            self.run_dedupe(deduped=False)      # --no-dedupe keeps what is known
            self.run_dedupe()
        compare.assert_not_called()
        st = (self.root / "b.jpg").stat()
        os.utime(self.root / "b.jpg", ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
        with mock.patch.object(scan, "same_file_content", return_value=True) as compare:
            self.run_dedupe()
        compare.assert_called_once()

    def test_flush_saves_partial_index(self):
        cache = MetadataCache(self.cache_file, None)
        cache.put("a.jpg", self.root / "a.jpg", {})
        cache.flush_if_due(0)
        self.assertIn("a.jpg", MetadataCache(self.cache_file, None).entries)
