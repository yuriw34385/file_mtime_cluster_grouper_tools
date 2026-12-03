"""Public API for file_mtime_cluster_grouper_tools.

This package groups files by modification time (mtime) into buckets
(hourly, daily, etc.) for archive or rotation workflows. The only
public entry point is :func:`group_by_mtime`.
"""

from .core import group_by_mtime

__all__ = ["group_by_mtime"]
