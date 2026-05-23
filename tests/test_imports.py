from __future__ import annotations

import io
import os
import tarfile


def _build_tar(entries):
    """Build a tar.gz in-memory from a list of (name, content_bytes) pairs."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, content in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    return buf.getvalue()


def _create_project(client, token, slug, display_name):
    return client.post(
        "/api/projects",
        json={"slug": slug, "display_name": display_name},
        headers={"X-Api-Token": token},
    )


def test_import_tarball_extracts_files(client, tenant_factory, user_factory, app):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project = _create_project(client, user["token"], "alpha", "Alpha").get_json()
    payload = _build_tar(
        [
            ("hello.txt", b"hello\n"),
            ("subdir/world.txt", b"world\n"),
        ]
    )
    resp = client.post(
        f"/api/projects/{project['id']}/import",
        data=payload,
        content_type="application/x-tar",
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["member_count"] == 2

    # The files should land inside the project workspace.
    workspace_root = app.config["PROJECT_WORKSPACE_DIR"]
    # discover the workspace dir for this project via the API
    proj_resp = client.get(
        f"/api/projects/{project['id']}",
        headers={"X-Api-Token": user["token"]},
    )
    # Workspace path is internal — derive from the file appearing on disk.
    found = []
    for root, _, files in os.walk(workspace_root):
        for f in files:
            if f in {"hello.txt", "world.txt"}:
                found.append(f)
    assert "hello.txt" in found and "world.txt" in found


def test_import_rejects_oversized_tarball(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project = _create_project(client, user["token"], "beta", "Beta").get_json()
    # 65 MiB body to exceed the cap
    resp = client.post(
        f"/api/projects/{project['id']}/import",
        data=b"x" * (65 * 1024 * 1024),
        content_type="application/x-tar",
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 413


def test_import_rejects_garbage_body(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project = _create_project(client, user["token"], "gamma", "Gamma").get_json()
    resp = client.post(
        f"/api/projects/{project['id']}/import",
        data=b"this is not a tarball",
        content_type="application/x-tar",
        headers={"X-Api-Token": user["token"]},
    )
    assert resp.status_code == 400


def test_import_requires_auth(client, tenant_factory, user_factory):
    tenant_id, _ = tenant_factory()
    user = user_factory(tenant_id)
    project = _create_project(client, user["token"], "delta", "Delta").get_json()
    payload = _build_tar([("x.txt", b"x")])
    resp = client.post(
        f"/api/projects/{project['id']}/import",
        data=payload,
        content_type="application/x-tar",
    )
    assert resp.status_code == 401
