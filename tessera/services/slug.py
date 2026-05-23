"""Filename slug helper.

Slugs are derived from human-readable project names so that auto-generated
archive filenames look reasonable when the user hasn't supplied an explicit
name. Whitespace runs are collapsed to a single dash and the result is
lowercased.
"""
from __future__ import annotations

import re

_WHITESPACE_RE = re.compile(r"\s+")


def slugify(value: str) -> str:
    """Return a filename-friendly slug derived from `value`.

    The slug collapses whitespace runs into a single dash and strips
    leading/trailing dashes. It deliberately preserves unicode letters
    so that non-ASCII project names remain readable in download links.
    """
    if not value:
        return "project"
    collapsed = _WHITESPACE_RE.sub("-", value.strip())
    collapsed = collapsed.strip("-").lower()
    return collapsed or "project"
