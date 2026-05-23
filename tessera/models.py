from __future__ import annotations

import datetime as _dt
import secrets

from .db import db


def _now() -> _dt.datetime:
    return _dt.datetime.utcnow()


class Tenant(db.Model):
    __tablename__ = "tenants"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=_now)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    email = db.Column(db.String(128), unique=True, nullable=False)
    role = db.Column(db.String(32), nullable=False, default="member")
    api_token = db.Column(db.String(64), unique=True, nullable=False, default=lambda: secrets.token_hex(16))
    created_at = db.Column(db.DateTime, default=_now)

    tenant = db.relationship("Tenant")


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    slug = db.Column(db.String(64), nullable=False)
    display_name = db.Column(db.String(255), nullable=False)
    workspace_path = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=_now)
    updated_at = db.Column(db.DateTime, default=_now, onupdate=_now)

    __table_args__ = (
        db.UniqueConstraint("tenant_id", "slug", name="uq_project_tenant_slug"),
    )

    tenant = db.relationship("Tenant")


class SavedSearch(db.Model):
    __tablename__ = "saved_searches"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    # JSON list of clause objects: [{"field": "...", "op": "...", "value": "..."}]
    filter_clauses = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, default=_now)

    tenant = db.relationship("Tenant")
    owner = db.relationship("User")


class AuditEntry(db.Model):
    __tablename__ = "audit_entries"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    actor_email = db.Column(db.String(128), nullable=False)
    action = db.Column(db.String(64), nullable=False)
    resource = db.Column(db.String(128), nullable=False)
    tag = db.Column(db.String(255), nullable=False, default="")
    message = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, default=_now)

    tenant = db.relationship("Tenant")
