"""Helpers for SQL LIKE-clause wildcard escaping.

LIKE clauses use `%` and `_` as wildcards. When the user provides a substring
search term we want literal matching for those characters, so we escape them
with a backslash. The corresponding query uses `ESCAPE '\\'`.
"""
from __future__ import annotations


def escape_like(term: str) -> str:
    """Escape LIKE wildcards in `term` so they match literally.

    Only the wildcard characters are escaped. Callers are responsible for
    placing the resulting fragment inside a SQL string literal.
    """
    return (
        term.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
