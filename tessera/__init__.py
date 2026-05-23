"""Tessera artifact-registry application factory."""
from __future__ import annotations

import os
from flask import Flask

from .db import db, init_db
from .routes.admin import admin_bp
from .routes.auth import auth_bp
from .routes.audit import audit_bp
from .routes.projects import projects_bp


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "TESSERA_DATABASE_URI", "sqlite:///tessera.db"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        ARCHIVE_OUTPUT_DIR=os.environ.get(
            "TESSERA_ARCHIVE_DIR", "/tmp/tessera-archives"
        ),
        PROJECT_WORKSPACE_DIR=os.environ.get(
            "TESSERA_WORKSPACE_DIR", "/tmp/tessera-workspaces"
        ),
    )
    if config:
        app.config.update(config)

    db.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        init_db()

    os.makedirs(app.config["ARCHIVE_OUTPUT_DIR"], exist_ok=True)
    os.makedirs(app.config["PROJECT_WORKSPACE_DIR"], exist_ok=True)

    return app
