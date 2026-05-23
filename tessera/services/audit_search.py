"""Audit log search service.

Audit entries are filtered by tenant in the ORM layer. The optional `tag`
filter performs a case-insensitive substring match. We escape LIKE wildcards
on the supplied term so callers can search for `_` or `%` literally without
the database treating them as wildcards.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import text

from ..db import db
from ..models import AuditEntry
from ..utils.like_escape import escape_like


SORTABLE_FIELDS = {"created_at", "action", "actor_email"}


def search_entries(
    tenant_id: int,
    tag: str | None = None,
    action: str | None = None,
    actor_email: str | None = None,
    sort: str = "created_at",
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Return audit entries matching the supplied filters.

    Results are always scoped to `tenant_id` via the ORM filter. Additional
    optional filters narrow the result set further.
    """
    query = db.session.query(AuditEntry).filter(AuditEntry.tenant_id == tenant_id)

    if action:
        query = query.filter(AuditEntry.action == action)
    if actor_email:
        query = query.filter(AuditEntry.actor_email == actor_email)

    if tag:
        # Substring match against the entry's tag. We escape the LIKE
        # wildcards so they match literally; the surrounding `%...%` is
        # added below to perform a contains-style search.
        like_term = escape_like(tag)
        query = query.filter(
            text(f"tag LIKE '%{like_term}%' ESCAPE '\\'")
        )

    sort_field = sort if sort in SORTABLE_FIELDS else "created_at"
    query = query.order_by(text(f"{sort_field} DESC"))

    rows = query.limit(min(limit, 200)).offset(max(offset, 0)).all()
    return [_serialize(row) for row in rows]


def _serialize(entry: AuditEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "tenant_id": entry.tenant_id,
        "actor_email": entry.actor_email,
        "action": entry.action,
        "resource": entry.resource,
        "tag": entry.tag,
        "message": entry.message,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }
