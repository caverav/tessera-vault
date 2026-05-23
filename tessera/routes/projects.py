from __future__ import annotations

import os
import secrets

from flask import Blueprint, abort, jsonify, request, send_file, current_app

from ..auth import current_user, require_auth
from ..db import db
from ..models import Project
from ..services.archive import (
    SUPPORTED_FORMATS,
    create_archive,
    quick_archive_name_for,
)
from ..services.project_importer import (
    MAX_TARBALL_BYTES,
    import_tarball,
)
from ..utils.validators import (
    is_valid_archive_name,
    is_valid_display_name,
    is_valid_project_slug,
)

projects_bp = Blueprint("projects", __name__, url_prefix="/api/projects")


def _serialize(project: Project) -> dict:
    return {
        "id": project.id,
        "tenant_id": project.tenant_id,
        "slug": project.slug,
        "display_name": project.display_name,
    }


def _get_project_for_user(project_id: int) -> Project:
    user = current_user()
    project = Project.query.filter_by(id=project_id, tenant_id=user.tenant_id).first()
    if not project:
        abort(404, description="project not found")
    return project


@projects_bp.post("")
@require_auth
def create_project():
    user = current_user()
    data = request.get_json(force=True, silent=True) or {}
    slug = (data.get("slug") or "").strip().lower()
    display_name = (data.get("display_name") or "").strip()
    if not is_valid_project_slug(slug):
        abort(400, description="invalid slug")
    if not is_valid_display_name(display_name):
        abort(400, description="invalid display name")

    workspace_path = f"{user.tenant_id}/{slug}-{secrets.token_hex(4)}"
    abs_workspace = os.path.join(
        current_app.config["PROJECT_WORKSPACE_DIR"], workspace_path
    )
    os.makedirs(abs_workspace, exist_ok=True)
    with open(os.path.join(abs_workspace, "README.txt"), "w") as f:
        f.write(f"workspace for {slug}\n")

    project = Project(
        tenant_id=user.tenant_id,
        slug=slug,
        display_name=display_name,
        workspace_path=workspace_path,
    )
    db.session.add(project)
    db.session.commit()
    return jsonify(_serialize(project)), 201


@projects_bp.patch("/<int:project_id>")
@require_auth
def update_project(project_id: int):
    project = _get_project_for_user(project_id)
    data = request.get_json(force=True, silent=True) or {}
    if "display_name" in data:
        display_name = (data.get("display_name") or "").strip()
        if not is_valid_display_name(display_name):
            abort(400, description="invalid display name")
        project.display_name = display_name
    db.session.commit()
    return jsonify(_serialize(project))


@projects_bp.get("/<int:project_id>")
@require_auth
def get_project(project_id: int):
    project = _get_project_for_user(project_id)
    return jsonify(_serialize(project))


@projects_bp.post("/<int:project_id>/archive")
@require_auth
def archive_project(project_id: int):
    project = _get_project_for_user(project_id)
    data = request.get_json(force=True, silent=True) or {}
    archive_name = (data.get("archive_name") or "").strip()
    fmt = (data.get("format") or "tar.gz").strip()
    if not is_valid_archive_name(archive_name):
        abort(400, description="invalid archive name")
    if fmt not in SUPPORTED_FORMATS:
        abort(400, description="unsupported format")
    result = create_archive(project, archive_name, fmt)
    return jsonify(
        {
            "archive_name": result.archive_name,
            "format": result.format,
            "size_bytes": result.size_bytes,
        }
    )


@projects_bp.post("/<int:project_id>/import")
@require_auth
def import_project(project_id: int):
    """Import the contents of an uploaded tarball into the project workspace."""
    project = _get_project_for_user(project_id)
    body = request.get_data() or b""
    if not body:
        abort(400, description="empty request body")
    if len(body) > MAX_TARBALL_BYTES:
        abort(413, description="tarball too large")
    try:
        result = import_tarball(project, body)
    except ValueError as exc:
        abort(400, description=str(exc))
    return jsonify(
        {
            "member_count": result.member_count,
            "bytes_extracted": result.bytes_extracted,
        }
    )


@projects_bp.get("/<int:project_id>/quick-archive")
@require_auth
def quick_archive(project_id: int):
    """Download an archive whose filename is auto-derived from the project name."""
    project = _get_project_for_user(project_id)
    fmt = request.args.get("format", default="tar.gz", type=str)
    if fmt not in SUPPORTED_FORMATS:
        abort(400, description="unsupported format")
    archive_name = quick_archive_name_for(project)
    result = create_archive(project, archive_name, fmt)
    download_filename = f"{archive_name}.{fmt}"
    return send_file(
        result.output_path,
        as_attachment=True,
        download_name=download_filename,
        mimetype="application/octet-stream",
    )
