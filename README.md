# file_mtime_cluster_grouper_tools

Groups files into buckets by modification time (mtime) so that archive and
rotation workflows can process one time slice at a time.

```python
import tempfile
from file_mtime_cluster_grouper_tools import group_by_mtime

# Uses os.path.getmtime by default; pass real paths that exist on disk.
with tempfile.NamedTemporaryFile(suffix=".log") as fh:
    buckets = group_by_mtime([fh.name], granularity="daily")

for day, paths in buckets.items():
    print(day, paths)
```

## Why this exists

Log rotation and archive jobs usually care about *when* a file was last
written, not what it is called. The common approach is to sort by mtime and
then slice, which is fine until you need a stable key per slice. This library
returns an `OrderedDict` keyed by a calendar string (`YYYY-MM-DD` for
`daily`, `YYYY-MM-DD HH` for `hourly`) so the caller can name an archive
file after the bucket without recomputing boundaries.

The trade-off: we use the *local* calendar, not UTC. Archive schedules are
almost always expressed in local time, and forcing UTC would surprise users
whose cron runs at local midnight. The cost is that DST transitions produce
a 23- or 25-hour "day"; we accept that and document it rather than trying to
normalise it away.

## API

### `group_by_mtime(paths, granularity="daily", *, get_mtime=None)`

- `paths`: any iterable of paths (list, tuple, generator).
- `granularity`: `"hourly"` or `"daily"`. Any other value raises
  `ValueError`.
- `get_mtime`: optional callable `path -> float` used to read mtimes.
  Defaults to `os.path.getmtime`. Tests inject a deterministic fake here;
  production callers can leave it out.

Returns an `OrderedDict[str, list[str]]`. Buckets appear in the order their
first member was seen, and paths keep their input order within a bucket.

## The awkward edge

A file whose mtime lands exactly on a bucket boundary belongs to the bucket
that *starts* at that boundary. So a file stamped exactly `2024-01-01 01:00`
goes into the `01` hourly bucket, not the `00` bucket. This matches how a
human reads a clock, and it means `[start, end)` intervals throughout.

If a path cannot be stat'ed, `os.path.getmtime` raises `OSError` and we let
it propagate. The caller knows their filesystem; we do not try to guess
whether a missing file should be skipped.
