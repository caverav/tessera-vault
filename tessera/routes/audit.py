from __future__ import annotations

import json

from flask import Blueprint, abort, jsonify, request

from ..auth import current_user, require_auth
from ..db import db
from ..models import AuditEntry, SavedSearch
from ..services.audit_search import search_entries
from ..services.saved_search_runner import normalise_clauses, run_saved_search
from ..utils.validators import is_valid_action

audit_bp = Blueprint("audit", __name__, url_prefix="/api/audit")


@audit_bp.post("/entries")
@require_auth
def create_entry():
    user = current_user()
    data = request.get_json(force=True, silent=True) or {}
    action = (data.get("action") or "").strip()
    resource = (data.get("resource") or "").strip()
    tag = (data.get("tag") or "").strip()
    message = (data.get("message") or "").strip()
    if not is_valid_action(action) or not resource:
        abort(400, description="invalid action or resource")
    entry = AuditEntry(
        tenant_id=user.tenant_id,
        actor_email=user.email,
        action=action,
        resource=resource,
        tag=tag,
        message=message,
    )
    db.session.add(entry)
    db.session.commit()
    return jsonify({"id": entry.id}), 201


@audit_bp.get("/search")
@require_auth
def search():
    user = current_user()
    tag = request.args.get("tag", type=str)
    action = request.args.get("action", type=str)
    actor_email = request.args.get("actor_email", type=str)
    sort = request.args.get("sort", default="created_at", type=str)
    limit = request.args.get("limit", default=50, type=int)
    offset = request.args.get("offset", default=0, type=int)

    entries = search_entries(
        tenant_id=user.tenant_id,
        tag=tag,
        action=action,
        actor_email=actor_email,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return jsonify({"entries": entries, "count": len(entries)})


@audit_bp.post("/saved-searches")
@require_auth
def create_saved_search():
    user = current_user()
    data = request.get_json(force=True, silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name or len(name) > 128:
        abort(400, description="invalid saved-search name")
    raw_clauses = data.get("filter_clauses", [])
    try:
        clauses = normalise_clauses(raw_clauses)
    except ValueError as exc:
        abort(400, description=str(exc))

    saved = SavedSearch(
        tenant_id=user.tenant_id,
        owner_id=user.id,
        name=name,
        filter_clauses=json.dumps(clauses),
    )
    db.session.add(saved)
    db.session.commit()
    return jsonify({"id": saved.id, "name": saved.name}), 201


@audit_bp.post("/saved-searches/<int:saved_id>/run")
@require_auth
def run_saved_search_route(saved_id: int):
    user = current_user()
    saved = SavedSearch.query.filter_by(id=saved_id, tenant_id=user.tenant_id).first()
    if not saved:
        abort(404, description="saved search not found")
    entries = run_saved_search(saved, tenant_id=user.tenant_id)
    return jsonify({"entries": entries, "count": len(entries)})
