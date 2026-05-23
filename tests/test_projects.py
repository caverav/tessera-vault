from __future__ import annotations


def _create_project(client, token, slug="alpha", display_name="Alpha Project"):
    return client.post(
        "/api/projects",
        json={"slug": slug, "display_name": display_name},
        headers={"X-Api-Token": token},
    )


def test_create_project_returns_serialized_payload(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    resp = _create_project(client, user["token"])
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["slug"] == "alpha"
    assert body["display_name"] == "Alpha Project"
    assert body["tenant_id"] == tenant_id


def test_create_project_rejects_invalid_slug(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    resp = _create_project(client, user["token"], slug="BAD SLUG!")
    assert resp.status_code == 400


def test_get_project_scoped_to_tenant(client, tenant_factory, user_factory):
    t1, _ = tenant_factory()
    t2, _ = tenant_factory()
    user1 = user_factory(t1)
    user2 = user_factory(t2)
    create_resp = _create_project(client, user1["token"])
    project_id = create_resp.get_json()["id"]
    resp = client.get(
        f"/api/projects/{project_id}",
        headers={"X-Api-Token": user2["token"]},
    )
    assert resp.status_code == 404


def test_update_project_display_name(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    create_resp = _create_project(client, user["token"])
    project_id = create_resp.get_json()["id"]
    resp = client.patch(
        f"/api/projects/{project_id}",
        json={"display_name": "Renamed"},
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 200
    assert resp.get_json()["display_name"] == "Renamed"
