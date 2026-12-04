import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from file_mtime_cluster_grouper_tools import group_by_mtime


class FakeMtimes:
    """Deterministic mtime provider. No wall-clock time is ever consulted."""

    def __init__(self, mapping):
        self.mapping = mapping

    def __call__(self, path):
        return self.mapping[path]


class GroupByMtimeTests(unittest.TestCase):
    def test_daily_groups_two_days(self):
        # 2024-01-01 00:00:00 UTC and 2024-01-02 00:00:00 UTC, expressed as
        # epoch seconds. We pass explicit numbers so the test is stable on
        # any machine and any timezone the container happens to use.
        mtimes = {
            "a.txt": 1704067200.0,  # 2024-01-01 00:00:00 UTC
            "b.txt": 1704070800.0,  # 2024-01-01 01:00:00 UTC
            "c.txt": 1704153600.0,  # 2024-01-02 00:00:00 UTC
        }
        got = group_by_mtime(mtimes.keys(), "daily", get_mtime=FakeMtimes(mtimes))
        # Keys are local-time strings; to stay deterministic we only assert
        # structure and membership, and that the two January days differ.
        keys = list(got.keys())
        self.assertEqual(len(keys), 2)
        self.assertEqual(got[keys[0]], ["a.txt", "b.txt"])
        self.assertEqual(got[keys[1]], ["c.txt"])

    def test_hourly_separates_hours(self):
        mtimes = {
            "a.txt": 1704067200.0,  # 2024-01-01 00:00:00 UTC
            "b.txt": 1704070800.0,  # 2024-01-01 01:00:00 UTC
            "c.txt": 1704074400.0,  # 2024-01-01 02:00:00 UTC
        }
        got = group_by_mtime(mtimes.keys(), "hourly", get_mtime=FakeMtimes(mtimes))
        self.assertEqual(len(got), 3)
        for bucket in got.values():
            self.assertEqual(len(bucket), 1)

    def test_boundary_belongs_to_starting_bucket(self):
        # A file exactly on the hour boundary goes into the bucket that
        # starts at that boundary, not the previous one.
        mtimes = {
            "before.txt": 1704070799.0,  # one second before 01:00
            "on.txt": 1704070800.0,      # exactly 01:00
        }
        got = group_by_mtime(mtimes.keys(), "hourly", get_mtime=FakeMtimes(mtimes))
        keys = list(got.keys())
        self.assertEqual(len(keys), 2)
        self.assertEqual(got[keys[0]], ["before.txt"])
        self.assertEqual(got[keys[1]], ["on.txt"])

    def test_preserves_order_within_bucket(self):
        mtimes = {
            "z.txt": 1704067200.0,
            "a.txt": 1704067300.0,
            "m.txt": 1704067400.0,
        }
        got = group_by_mtime(mtimes.keys(), "daily", get_mtime=FakeMtimes(mtimes))
        (bucket,) = got.values()
        self.assertEqual(bucket, ["z.txt", "a.txt", "m.txt"])

    def test_empty_input_returns_empty_mapping(self):
        got = group_by_mtime([], "daily", get_mtime=FakeMtimes({}))
        self.assertEqual(len(got), 0)

    def test_unsupported_granularity_raises(self):
        mtimes = {"a.txt": 1704067200.0}
        with self.assertRaises(ValueError):
            group_by_mtime(mtimes.keys(), "weekly", get_mtime=FakeMtimes(mtimes))

    def test_bad_path_raises_oserror(self):
        def boom(path):
            raise OSError("no such file")

        with self.assertRaises(OSError):
            group_by_mtime(["missing.txt"], "daily", get_mtime=boom)

    def test_default_uses_os_path_getmtime(self):
        # We do not assert on the current time; we only assert that the
        # default reader is wired up by checking a real file exists and
        # produces exactly one bucket.
        import tempfile

        with tempfile.NamedTemporaryFile() as fh:
            got = group_by_mtime([fh.name], "daily")
        self.assertEqual(len(got), 1)
        (bucket,) = got.values()
        self.assertEqual(bucket, [fh.name])

    def test_accepts_any_iterable(self):
        # A generator must work too, not just lists/dicts.
        mtimes = {"a.txt": 1704067200.0, "b.txt": 1704153600.0}
        gen = (p for p in mtimes)
        got = group_by_mtime(gen, "daily", get_mtime=FakeMtimes(mtimes))
        self.assertEqual(len(got), 2)

    def test_exact_boundary_to_next_day(self):
        # Midnight on the next day starts a new daily bucket.
        mtimes = {
            "late.txt": 1704153599.0,  # 2024-01-01 23:59:59 UTC
            "midnight.txt": 1704153600.0,  # 2024-01-02 00:00:00 UTC
        }
        got = group_by_mtime(mtimes.keys(), "daily", get_mtime=FakeMtimes(mtimes))
        keys = list(got.keys())
        self.assertEqual(len(keys), 2)
        self.assertEqual(got[keys[0]], ["late.txt"])
        self.assertEqual(got[keys[1]], ["midnight.txt"])

    def test_negative_mtime_before_epoch(self):
        # Negative epoch seconds (pre-1970) must not crash.
        mtimes = {"old.txt": -86400.0}  # 1969-12-31 00:00:00 UTC
        got = group_by_mtime(mtimes.keys(), "daily", get_mtime=FakeMtimes(mtimes))
        self.assertEqual(len(got), 1)
        (bucket,) = got.values()
        self.assertEqual(bucket, ["old.txt"])


if __name__ == "__main__":
    unittest.main()
