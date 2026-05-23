from __future__ import annotations

import re

PROJECT_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
ARCHIVE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
ACTION_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")


def is_valid_project_slug(slug: str) -> bool:
    return bool(PROJECT_SLUG_RE.match(slug))


def is_valid_archive_name(name: str) -> bool:
    return bool(ARCHIVE_NAME_RE.match(name))


def is_valid_action(action: str) -> bool:
    return bool(ACTION_RE.match(action))


def is_valid_display_name(name: str) -> bool:
    """Display names are user-facing labels; the only constraints are
    that they be non-empty and not absurdly long."""
    if not isinstance(name, str):
        return False
    stripped = name.strip()
    return 1 <= len(stripped) <= 255
