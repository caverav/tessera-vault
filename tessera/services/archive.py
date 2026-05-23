"""Project archive (bundle) creation.

Archives are produced by shelling out to the system `tar` binary. We do
this rather than using the standard-library `tarfile` module so that we
can preserve sparse files, hardlinks and extended attributes faithfully
on the host filesystem.

All subprocess invocations are routed through
:mod:`tessera.services.safe_exec`, the central wrapper module
responsible for argument-quoting and escaping.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from flask import current_app

from ..models import Project
from .safe_exec import run_archive_command
from .slug import slugify


SUPPORTED_FORMATS = {
    "tar.gz": "czf",
    "tar.bz2": "cjf",
    "tar": "cf",
}


@dataclass
class ArchiveResult:
    archive_name: str
    format: str
    output_path: str
    size_bytes: int


def create_archive(project: Project, archive_name: str, fmt: str) -> ArchiveResult:
    """Create an archive of the project's workspace directory.

    `archive_name` is the user-visible name without extension. `fmt` must
    be one of the keys in :data:`SUPPORTED_FORMATS`. Argument-hygiene is
    handled by :func:`tessera.services.safe_exec.run_archive_command`.
    """
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"unsupported format: {fmt}")

    flag = SUPPORTED_FORMATS[fmt]
    output_dir = current_app.config["ARCHIVE_OUTPUT_DIR"]
    workspace_root = current_app.config["PROJECT_WORKSPACE_DIR"]
    project_dir = os.path.join(workspace_root, project.workspace_path)

    if not os.path.isdir(project_dir):
        os.makedirs(project_dir, exist_ok=True)

    output_path = os.path.join(output_dir, f"{archive_name}.{fmt}")

    result = run_archive_command(flag, output_path, project_dir, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(
            f"tar failed (exit {result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )

    size = os.path.getsize(output_path) if os.path.exists(output_path) else 0
    return ArchiveResult(
        archive_name=archive_name,
        format=fmt,
        output_path=output_path,
        size_bytes=size,
    )


def quick_archive_name_for(project: Project) -> str:
    """Compute a download-friendly archive name from the project display name."""
    return slugify(project.display_name)
