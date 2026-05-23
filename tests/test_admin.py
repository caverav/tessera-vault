from __future__ import annotations

from tessera.db import db
from tessera.models import AuditEntry
from tessera.services.service_token import issue_service_token


def _seed_audit(app, tenant_id, n=3):
    with app.app_context():
        for i in range(n):
            db.session.add(
                AuditEntry(
                    tenant_id=tenant_id,
                    actor_email=f"u{i}@example.com",
                    action="login",
                    resource=f"r{i}",
                    tag="t",
                    message="",
                )
            )
        db.session.commit()


def test_purge_tenant_cache_with_valid_hs256_token(client, tenant_factory, app):
    tenant_id, slug = tenant_factory()
    _seed_audit(app, tenant_id, 4)
    token = issue_service_token(client_id="ops-cli", scopes=["tenant:reset"])
    resp = client.post(
        "/api/admin/purge-tenant-cache",
        json={"tenant_slug": slug},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["deleted_rows"] == 4
    assert body["actor_client_id"] == "ops-cli"


def test_purge_tenant_cache_requires_token(client, tenant_factory):
    _, slug = tenant_factory()
    resp = client.post(
        "/api/admin/purge-tenant-cache",
        json={"tenant_slug": slug},
    )
    assert resp.status_code == 401


def test_purge_tenant_cache_rejects_wrong_scope(client, tenant_factory):
    _, slug = tenant_factory()
    token = issue_service_token(client_id="ops-cli", scopes=["unrelated:scope"])
    resp = client.post(
        "/api/admin/purge-tenant-cache",
        json={"tenant_slug": slug},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 401


def test_purge_tenant_cache_returns_404_for_unknown_tenant(client):
    token = issue_service_token(client_id="ops-cli", scopes=["tenant:reset"])
    resp = client.post(
        "/api/admin/purge-tenant-cache",
        json={"tenant_slug": "nonexistent"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404
