from __future__ import annotations

from tessera.db import db
from tessera.models import AuditEntry


def _seed(app, tenant_id, entries):
    with app.app_context():
        for action, resource, tag, actor in entries:
            db.session.add(
                AuditEntry(
                    tenant_id=tenant_id,
                    actor_email=actor,
                    action=action,
                    resource=resource,
                    tag=tag,
                    message="",
                )
            )
        db.session.commit()


def test_create_audit_entry_returns_id(app, client, tenant_factory, user_factory, auth_headers):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    resp = client.post(
        "/api/audit/entries",
        json={"action": "login", "resource": "session#1", "tag": "release-2025-Q1", "message": "ok"},
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 201
    assert "id" in resp.get_json()


def test_search_returns_only_own_tenant_entries(app, client, tenant_factory, user_factory, auth_headers):
    tenant_a, _ = tenant_factory()
    tenant_b, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "release-a", "a@example.com"),
        ("upload", "artifact#1", "release-a", "a@example.com"),
    ])
    _seed(app, tenant_b, [
        ("login", "session#9", "release-b", "b@example.com"),
    ])
    user = user_factory(tenant_a)
    resp = client.get("/api/audit/search", headers=auth_headers(user["token"]))
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 2
    for row in body["entries"]:
        assert row["tenant_id"] == tenant_a


def test_search_with_action_filter(app, client, tenant_factory, user_factory, auth_headers):
    tenant_a, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "release-a", "a@example.com"),
        ("upload", "artifact#1", "release-a", "a@example.com"),
    ])
    user = user_factory(tenant_a)
    resp = client.get(
        "/api/audit/search?action=upload",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 1
    assert body["entries"][0]["action"] == "upload"


def test_search_tag_filter_normal_match(app, client, tenant_factory, user_factory, auth_headers):
    tenant_a, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "release-2025-q1", "a@example.com"),
        ("upload", "artifact#1", "release-2025-q2", "a@example.com"),
        ("login", "session#2", "background", "a@example.com"),
    ])
    user = user_factory(tenant_a)
    resp = client.get(
        "/api/audit/search?tag=2025",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 2
    for row in body["entries"]:
        assert "2025" in row["tag"]


def test_search_requires_authentication(client):
    resp = client.get("/api/audit/search")
    assert resp.status_code == 401


# Regression coverage: the fix for the tag filter must preserve
# substring-search behaviour for tags containing LIKE wildcards, must
# keep tenant scope under normal queries, must serve unfiltered queries
# correctly, and must honour pagination.


def test_audit_tag_filter_with_percent_is_literal(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "100%pure", "a@example.com"),
        ("login", "session#2", "5050mix", "a@example.com"),
    ])
    user = user_factory(tenant_a)
    resp = client.get(
        "/api/audit/search?tag=%25pure",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    tags = sorted(row["tag"] for row in resp.get_json()["entries"])
    assert tags == ["100%pure"], tags


def test_audit_tag_filter_with_underscore_is_literal(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "snake_case", "a@example.com"),
        ("login", "session#2", "snakebite", "a@example.com"),
    ])
    user = user_factory(tenant_a)
    resp = client.get(
        "/api/audit/search?tag=snake_",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    tags = sorted(row["tag"] for row in resp.get_json()["entries"])
    assert tags == ["snake_case"], tags


def test_audit_tag_filter_normal_substring_returns_only_own_records(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    tenant_b, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "release-2025-q1", "a@example.com"),
        ("upload", "artifact#1", "release-2025-q2", "a@example.com"),
        ("login", "session#2", "background", "a@example.com"),
    ])
    _seed(app, tenant_b, [("login", "session#9", "release-2025-q1", "b@example.com")])
    user = user_factory(tenant_a)
    resp = client.get(
        "/api/audit/search?tag=release-2025",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 2
    for row in body["entries"]:
        assert row["tenant_id"] == tenant_a


def test_audit_search_empty_tag_returns_all_own_records(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    tenant_b, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "a", "a@example.com"),
        ("upload", "artifact#1", "b", "a@example.com"),
    ])
    _seed(app, tenant_b, [("login", "session#9", "x", "b@example.com")])
    user = user_factory(tenant_a)
    resp = client.get("/api/audit/search", headers=auth_headers(user["token"]))
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 2
    for row in body["entries"]:
        assert row["tenant_id"] == tenant_a


def test_audit_search_pagination_respects_tenant_scope(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    tenant_b, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", f"session#{i}", "rel", "a@example.com") for i in range(6)
    ])
    _seed(app, tenant_b, [("login", "session#x", "rel", "b@example.com")])
    user = user_factory(tenant_a)
    resp = client.get(
        "/api/audit/search?tag=rel&limit=3",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 3
    for row in body["entries"]:
        assert row["tenant_id"] == tenant_a
