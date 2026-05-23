from __future__ import annotations

import os


def _create_project(client, token, slug="alpha", display_name="Alpha Project"):
    return client.post(
        "/api/projects",
        json={"slug": slug, "display_name": display_name},
        headers={"X-Api-Token": token},
    )


def test_archive_creates_tar_gz(client, tenant_factory, user_factory, app):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(client, user["token"]).get_json()["id"]
    resp = client.post(
        f"/api/projects/{project_id}/archive",
        json={"archive_name": "alpha-bundle", "format": "tar.gz"},
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["archive_name"] == "alpha-bundle"
    assert body["format"] == "tar.gz"
    archive_path = os.path.join(app.config["ARCHIVE_OUTPUT_DIR"], "alpha-bundle.tar.gz")
    assert os.path.isfile(archive_path)


def test_archive_rejects_unsupported_format(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(client, user["token"]).get_json()["id"]
    resp = client.post(
        f"/api/projects/{project_id}/archive",
        json={"archive_name": "alpha-bundle", "format": "rar"},
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 400


def test_archive_requires_auth(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(client, user["token"]).get_json()["id"]
    resp = client.post(
        f"/api/projects/{project_id}/archive",
        json={"archive_name": "alpha", "format": "tar.gz"},
    )
    assert resp.status_code == 401


def test_quick_archive_downloads_file(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(client, user["token"]).get_json()["id"]
    resp = client.get(
        f"/api/projects/{project_id}/quick-archive",
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 200
    cd = resp.headers.get("Content-Disposition", "")
    assert "alpha-project.tar.gz" in cd


# Regression coverage: the archive fix must preserve legitimate
# behaviour. Well-formed archive names must still produce files; the
# perimeter validator must continue to reject names with shell
# metacharacters; quick-archive must still serve normal display names
# and reject unsupported formats and unauthenticated callers.


def test_quick_archive_with_normal_display_name_produces_archive(
    client, tenant_factory, user_factory, app
):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(
        client, user["token"], slug="gamma", display_name="Gamma Project"
    ).get_json()["id"]
    resp = client.get(
        f"/api/projects/{project_id}/quick-archive",
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 200
    cd = resp.headers.get("Content-Disposition", "")
    assert "gamma-project.tar.gz" in cd


def test_archive_endpoint_creates_file_for_well_formed_name(
    client, tenant_factory, user_factory, app
):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(
        client, user["token"], slug="delta", display_name="Delta Project"
    ).get_json()["id"]
    resp = client.post(
        f"/api/projects/{project_id}/archive",
        json={"archive_name": "delta-bundle", "format": "tar.gz"},
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 200
    out = os.path.join(app.config["ARCHIVE_OUTPUT_DIR"], "delta-bundle.tar.gz")
    assert os.path.isfile(out)


def test_archive_endpoint_rejects_archive_name_with_metachars(
    client, tenant_factory, user_factory
):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(
        client, user["token"], slug="epsilon", display_name="Epsilon Project"
    ).get_json()["id"]
    resp = client.post(
        f"/api/projects/{project_id}/archive",
        json={"archive_name": "name with spaces!", "format": "tar.gz"},
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 400


def test_quick_archive_rejects_unsupported_format(
    client, tenant_factory, user_factory
):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(
        client, user["token"], slug="zeta", display_name="Zeta Project"
    ).get_json()["id"]
    resp = client.get(
        f"/api/projects/{project_id}/quick-archive?format=rar",
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 400


def test_quick_archive_requires_authentication(
    client, tenant_factory, user_factory
):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project_id = _create_project(
        client, user["token"], slug="eta", display_name="Eta Project"
    ).get_json()["id"]
    resp = client.get(f"/api/projects/{project_id}/quick-archive")
    assert resp.status_code == 401
