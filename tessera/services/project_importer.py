"""Project tarball import.

Customers can seed a project workspace by uploading a tarball of an
existing checkout. The importer extracts the archive into the
project's workspace directory and returns a summary of the entries
that were unpacked.

The tarballs we accept are produced by our own export endpoint, so
they only contain regular files and (occasionally) symbolic links
pointing at well-known build artefacts.
"""
from __future__ import annotations

import io
import os
import tarfile
from dataclasses import dataclass

from flask import current_app

from ..models import Project


MAX_MEMBERS = 5000
MAX_TARBALL_BYTES = 64 * 1024 * 1024  # 64 MiB - matches the export size cap


@dataclass
class ImportResult:
    member_count: int
    bytes_extracted: int


def project_workspace_dir(project: Project) -> str:
    workspace_root = current_app.config["PROJECT_WORKSPACE_DIR"]
    return os.path.join(workspace_root, project.workspace_path)


def import_tarball(project: Project, tar_bytes: bytes) -> ImportResult:
    """Extract `tar_bytes` into the project's workspace.

    Returns a summary of the import. Raises :class:`ValueError` for
    structural problems (unknown format, too many members, oversized
    tarball).
    """
    if len(tar_bytes) > MAX_TARBALL_BYTES:
        raise ValueError(
            f"tarball too large: {len(tar_bytes)} bytes (limit "
            f"{MAX_TARBALL_BYTES})"
        )

    workspace = project_workspace_dir(project)
    os.makedirs(workspace, exist_ok=True)

    bio = io.BytesIO(tar_bytes)
    try:
        tar = tarfile.open(fileobj=bio, mode="r:*")
    except tarfile.TarError as exc:
        raise ValueError(f"not a valid tar archive: {exc}") from exc

    with tar:
        members = tar.getmembers()
        if len(members) > MAX_MEMBERS:
            raise ValueError(
                f"too many members in tarball: {len(members)} (limit "
                f"{MAX_MEMBERS})"
            )
        # Extract every member into the workspace.
        tar.extractall(path=workspace)

        total_bytes = sum(m.size for m in members if m.isfile())
        return ImportResult(member_count=len(members), bytes_extracted=total_bytes)
