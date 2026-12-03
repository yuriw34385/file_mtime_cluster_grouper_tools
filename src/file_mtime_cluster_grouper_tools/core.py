"""Core grouping logic for file_mtime_cluster_grouper_tools.

The library deliberately avoids touching the filesystem: callers pass an
iterable of paths, and we call ``os.path.getmtime`` on each. This keeps the
function pure and testable (tests can pass fake paths and a fake clock).

Bucketing rule (the one clear decision we made): timestamps are grouped by
the *local* calendar boundary of the requested granularity. For ``hourly``
that means the bucket key is the ``YYYY-MM-DD HH`` string; for ``daily`` it
is ``YYYY-MM-DD``. Files whose mtime is exactly on a boundary belong to the
bucket that starts at that boundary.
"""

from __future__ import annotations

import os
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional

__all__ = ["group_by_mtime"]

# Granularity -> (strftime format, number of seconds in one bucket used only
# for documentation/validation; the actual bucketing uses strftime so DST and
# month lengths are handled by the platform's localtime).
_GRANULARITIES: Dict[str, str] = {
    "hourly": "%Y-%m-%d %H",
    "daily": "%Y-%m-%d",
}


def group_by_mtime(
    paths: Iterable[str],
    granularity: str = "daily",
    *,
    get_mtime: Optional[Callable[[str], float]] = None,
) -> "OrderedDict[str, List[str]]":
    """Group *paths* into buckets by modification time.

    Parameters
    ----------
    paths:
        Iterable of filesystem paths. Order within each bucket follows the
        iteration order of *paths*.
    granularity:
        ``"hourly"`` or ``"daily"``. Anything else raises ``ValueError``.
    get_mtime:
        Optional callable used to read a path's mtime. Defaults to
        ``os.path.getmtime``. Tests inject a deterministic fake here so that
        no wall-clock time is ever consulted.

    Returns
    -------
    OrderedDict mapping bucket key (a string) to the list of paths in that
    bucket. Buckets appear in the order their first member was seen.

    Raises
    ------
    ValueError
        If *granularity* is not one of the supported values.
    TypeError
        If *paths* is not iterable.
    OSError
        Propagated from ``os.path.getmtime`` when a path cannot be stat'ed.
    """
    if granularity not in _GRANULARITIES:
        raise ValueError(
            "unsupported granularity %r; expected one of %s"
            % (granularity, sorted(_GRANULARITIES))
        )

    fmt = _GRANULARITIES[granularity]
    reader = get_mtime if get_mtime is not None else os.path.getmtime

    buckets: "OrderedDict[str, List[str]]" = OrderedDict()
    for path in paths:
        mtime = reader(path)
        # datetime.fromtimestamp with no tz uses local time, which is what
        # archive workflows usually want. We never compare timestamps with
        # ==, so sub-second precision is irrelevant here.
        key = datetime.fromtimestamp(mtime).strftime(fmt)
        buckets.setdefault(key, []).append(path)
    return buckets
