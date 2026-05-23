from __future__ import annotations

import os
import shutil
import tempfile

import pytest

from tessera import create_app
from tessera.db import db
from tessera.models import Tenant, User


@pytest.fixture()
def tmp_dirs():
    archives = tempfile.mkdtemp(prefix="tessera-archives-")
    workspaces = tempfile.mkdtemp(prefix="tessera-workspaces-")
    yield archives, workspaces
    shutil.rmtree(archives, ignore_errors=True)
    shutil.rmtree(workspaces, ignore_errors=True)


@pytest.fixture()
def app(tmp_dirs):
    archives, workspaces = tmp_dirs
    db_fd, db_path = tempfile.mkstemp(prefix="tessera-test-", suffix=".db")
    os.close(db_fd)
    config = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
        "ARCHIVE_OUTPUT_DIR": archives,
        "PROJECT_WORKSPACE_DIR": workspaces,
    }
    application = create_app(config)
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()
    try:
        os.unlink(db_path)
    except FileNotFoundError:
        pass


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def tenant_factory(app):
    counter = {"n": 0}

    def make(name: str = "Acme", slug: str | None = None):
        counter["n"] += 1
        actual_slug = slug or f"acme-{counter['n']}"
        with app.app_context():
            tenant = Tenant(slug=actual_slug, name=name)
            db.session.add(tenant)
            db.session.commit()
            return tenant.id, tenant.slug

    return make


@pytest.fixture()
def user_factory(app):
    counter = {"n": 0}

    def make(tenant_id: int, role: str = "member", email: str | None = None):
        counter["n"] += 1
        actual_email = email or f"user-{counter['n']}@example.com"
        with app.app_context():
            user = User(tenant_id=tenant_id, email=actual_email, role=role)
            db.session.add(user)
            db.session.commit()
            return {
                "id": user.id,
                "email": user.email,
                "role": user.role,
                "tenant_id": user.tenant_id,
                "token": user.api_token,
            }

    return make


@pytest.fixture()
def auth_headers():
    def make(token: str) -> dict[str, str]:
        return {"X-Api-Token": token}

    return make
