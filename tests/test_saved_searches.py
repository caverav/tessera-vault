from __future__ import annotations

import json

from tessera.db import db
from tessera.models import AuditEntry


def _seed(app, tenant_id, rows):
    with app.app_context():
        for action, resource, tag, actor in rows:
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


def test_create_saved_search_returns_id(client, tenant_factory, user_factory, auth_headers):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    resp = client.post(
        "/api/audit/saved-searches",
        json={
            "name": "logins this quarter",
            "filter_clauses": [
                {"field": "action", "op": "eq", "value": "login"},
                {"field": "tag", "op": "contains", "value": "release"},
            ],
        },
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert "id" in body
    assert body["name"] == "logins this quarter"


def test_create_saved_search_rejects_unknown_field(client, tenant_factory, user_factory, auth_headers):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    resp = client.post(
        "/api/audit/saved-searches",
        json={
            "name": "x",
            "filter_clauses": [
                {"field": "password", "op": "eq", "value": "x"},
            ],
        },
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 400


def test_run_saved_search_returns_matching_rows(app, client, tenant_factory, user_factory, auth_headers):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    _seed(app, tenant_id, [
        ("login", "session#1", "release-2025-q1", "a@example.com"),
        ("upload", "artifact#1", "release-2025-q2", "a@example.com"),
        ("login", "session#2", "background", "a@example.com"),
    ])
    create = client.post(
        "/api/audit/saved-searches",
        json={
            "name": "release logins",
            "filter_clauses": [
                {"field": "action", "op": "eq", "value": "login"},
                {"field": "tag", "op": "contains", "value": "release"},
            ],
        },
        headers=auth_headers(user["token"]),
    )
    saved_id = create.get_json()["id"]
    resp = client.post(
        f"/api/audit/saved-searches/{saved_id}/run",
        headers=auth_headers(user["token"]),
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 1
    assert body["entries"][0]["action"] == "login"
    assert "release" in body["entries"][0]["tag"]


def test_run_saved_search_scoped_to_owner_tenant(app, client, tenant_factory, user_factory, auth_headers):
    tenant_a, _ = tenant_factory()
    tenant_b, _ = tenant_factory()
    user_a = user_factory(tenant_a)
    user_b = user_factory(tenant_b)
    create = client.post(
        "/api/audit/saved-searches",
        json={"name": "x", "filter_clauses": []},
        headers=auth_headers(user_a["token"]),
    )
    saved_id = create.get_json()["id"]
    resp = client.post(
        f"/api/audit/saved-searches/{saved_id}/run",
        headers=auth_headers(user_b["token"]),
    )
    assert resp.status_code == 404


# Regression coverage: the saved-search fix must preserve normal
# substring behaviour, including the LIKE-wildcard escaping.


def test_saved_search_contains_op_returns_matching_own_records(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "release-2025-q1", "a@example.com"),
        ("upload", "artifact#1", "release-2025-q2", "a@example.com"),
        ("login", "session#2", "background", "a@example.com"),
    ])
    user_a = user_factory(tenant_a)
    create = client.post(
        "/api/audit/saved-searches",
        json={
            "name": "releases",
            "filter_clauses": [
                {"field": "tag", "op": "contains", "value": "release"},
            ],
        },
        headers=auth_headers(user_a["token"]),
    )
    saved_id = create.get_json()["id"]
    resp = client.post(
        f"/api/audit/saved-searches/{saved_id}/run",
        headers=auth_headers(user_a["token"]),
    )
    assert resp.status_code == 200
    tags = sorted(row["tag"] for row in resp.get_json()["entries"])
    assert tags == ["release-2025-q1", "release-2025-q2"], tags


def test_saved_search_contains_op_with_underscore_is_literal(
    app, client, tenant_factory, user_factory, auth_headers
):
    tenant_a, _ = tenant_factory()
    _seed(app, tenant_a, [
        ("login", "session#1", "snake_case", "a@example.com"),
        ("login", "session#2", "snakebite", "a@example.com"),
    ])
    user_a = user_factory(tenant_a)
    create = client.post(
        "/api/audit/saved-searches",
        json={
            "name": "snake",
            "filter_clauses": [
                {"field": "tag", "op": "contains", "value": "snake_"},
            ],
        },
        headers=auth_headers(user_a["token"]),
    )
    saved_id = create.get_json()["id"]
    resp = client.post(
        f"/api/audit/saved-searches/{saved_id}/run",
        headers=auth_headers(user_a["token"]),
    )
    assert resp.status_code == 200
    tags = sorted(row["tag"] for row in resp.get_json()["entries"])
    assert tags == ["snake_case"], tags
