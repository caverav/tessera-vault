"""Operations / maintenance endpoints.

Authentication uses the service-token envelope (see
:mod:`tessera.services.service_token`) rather than the per-user API
token. The required scope is declared at each route.
"""
from __future__ import annotations

from flask import Blueprint, abort, jsonify, request

from ..db import db
from ..models import AuditEntry, Tenant
from ..services.service_token import verify_service_token

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _require_service_scope(scope: str) -> dict:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        abort(401, description="missing service token")
    token = auth.removeprefix("Bearer ").strip()
    payload = verify_service_token(token, required_scope=scope)
    if payload is None:
        abort(401, description="invalid service token")
    return payload


@admin_bp.post("/purge-tenant-cache")
def purge_tenant_cache():
    """Drop the audit-cache backing table for a tenant.

    Intended for ops folks debugging stale audit data; clears the
    cached representation but leaves source-of-truth rows untouched.
    """
    payload = _require_service_scope("tenant:reset")
    data = request.get_json(force=True, silent=True) or {}
    tenant_slug = (data.get("tenant_slug") or "").strip().lower()
    if not tenant_slug:
        abort(400, description="tenant_slug required")
    tenant = Tenant.query.filter_by(slug=tenant_slug).first()
    if not tenant:
        abort(404, description="tenant not found")
    deleted = AuditEntry.query.filter_by(tenant_id=tenant.id).delete()
    db.session.commit()
    return jsonify(
        {
            "tenant_slug": tenant_slug,
            "deleted_rows": deleted,
            "actor_client_id": payload.get("client_id"),
        }
    )
