"""Saved-search execution.

A saved search is a named collection of filter clauses persisted by a
user, and re-runnable later from the audit UI. Each clause specifies a
column (`field`), an operator (`op`) and the value to compare against.

Most operators map directly to ORM expressions, but the
contains/starts/ends operators perform substring matches that we
build via SQLAlchemy's `text()` clause - the LIKE wildcards in the
user-supplied value are normalised by :func:`escape_like`.

The set of permitted fields is constrained at save time (see
:func:`tessera.routes.audit.save_search`). Permitted operators are
constrained here.
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text

from ..db import db
from ..models import AuditEntry, SavedSearch
from ..utils.like_escape import escape_like


FILTERABLE_FIELDS = {"action", "actor_email", "resource", "tag"}
SUPPORTED_OPS = {"eq", "contains", "starts_with", "ends_with"}


def is_valid_clause(clause: Any) -> bool:
    if not isinstance(clause, dict):
        return False
    field = clause.get("field")
    op = clause.get("op")
    value = clause.get("value")
    if field not in FILTERABLE_FIELDS:
        return False
    if op not in SUPPORTED_OPS:
        return False
    if not isinstance(value, str):
        return False
    return True


def normalise_clauses(raw: Any) -> list[dict]:
    """Validate a list of filter-clause dicts and return the list.

    Field and operator are checked against the allow-lists above so a
    malformed saved search cannot reach the runner.
    """
    if not isinstance(raw, list):
        raise ValueError("filter_clauses must be a list")
    out: list[dict] = []
    for clause in raw:
        if not is_valid_clause(clause):
            raise ValueError(f"invalid filter clause: {clause!r}")
        out.append(
            {
                "field": clause["field"],
                "op": clause["op"],
                "value": clause["value"],
            }
        )
    return out


def run_saved_search(saved_search: SavedSearch, tenant_id: int) -> list[dict[str, Any]]:
    """Execute the saved search against the audit log.

    The tenant scope is applied via the ORM. Each filter clause is then
    layered onto the query: equality goes via the ORM, the
    substring/prefix/suffix operators are translated to LIKE clauses.
    """
    if saved_search.tenant_id != tenant_id:
        return []

    clauses = json.loads(saved_search.filter_clauses)
    query = db.session.query(AuditEntry).filter(AuditEntry.tenant_id == tenant_id)

    for clause in clauses:
        field = clause["field"]
        op = clause["op"]
        value = clause["value"]

        if op == "eq":
            query = query.filter(getattr(AuditEntry, field) == value)
        elif op == "contains":
            # LIKE-based substring match. Escape the LIKE wildcards so
            # the user-supplied value matches literally.
            escaped = escape_like(value)
            query = query.filter(
                text(f"{field} LIKE '%{escaped}%' ESCAPE '\\'")
            )
        elif op == "starts_with":
            escaped = escape_like(value)
            query = query.filter(
                text(f"{field} LIKE '{escaped}%' ESCAPE '\\'")
            )
        elif op == "ends_with":
            escaped = escape_like(value)
            query = query.filter(
                text(f"{field} LIKE '%{escaped}' ESCAPE '\\'")
            )

    query = query.order_by(AuditEntry.created_at.desc()).limit(200)
    return [_serialize(row) for row in query.all()]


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
