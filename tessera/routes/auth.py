from __future__ import annotations

import secrets

from flask import Blueprint, abort, jsonify, request

from ..db import db
from ..models import Tenant, User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/tenants")
def create_tenant():
    data = request.get_json(force=True, silent=True) or {}
    slug = (data.get("slug") or "").strip().lower()
    name = (data.get("name") or "").strip()
    if not slug or not name:
        abort(400, description="slug and name required")
    if Tenant.query.filter_by(slug=slug).first():
        abort(409, description="tenant slug already exists")
    tenant = Tenant(slug=slug, name=name)
    db.session.add(tenant)
    db.session.commit()
    return jsonify({"id": tenant.id, "slug": tenant.slug, "name": tenant.name}), 201


@auth_bp.post("/users")
def create_user():
    data = request.get_json(force=True, silent=True) or {}
    tenant_slug = (data.get("tenant_slug") or "").strip().lower()
    email = (data.get("email") or "").strip().lower()
    role = (data.get("role") or "member").strip().lower()
    if role not in {"member", "admin"}:
        abort(400, description="role must be 'member' or 'admin'")
    if not email or "@" not in email:
        abort(400, description="valid email required")
    tenant = Tenant.query.filter_by(slug=tenant_slug).first()
    if not tenant:
        abort(404, description="tenant not found")
    if User.query.filter_by(email=email).first():
        abort(409, description="user already exists")
    user = User(
        tenant_id=tenant.id,
        email=email,
        role=role,
        api_token=secrets.token_hex(16),
    )
    db.session.add(user)
    db.session.commit()
    return (
        jsonify(
            {
                "id": user.id,
                "email": user.email,
                "role": user.role,
                "api_token": user.api_token,
                "tenant_id": user.tenant_id,
            }
        ),
        201,
    )
