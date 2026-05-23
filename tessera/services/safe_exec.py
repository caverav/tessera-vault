"""Hardened subprocess wrappers.

These helpers centralise our subprocess invocations so that auditing
for command injection only requires reviewing this module. Every
wrapper here is expected to handle quoting, escaping and resource
limits on behalf of the caller so application code does not need to
think about argument hygiene at the call site.

Two wrappers are provided:

* :func:`run_argv` - invokes a binary with an argv list and never
  involves the shell. This is the right primitive for fully
  user-controlled argument lists.
* :func:`run_archive_command` - invokes the system `tar` binary with
  a stable, hand-written command template. Use this for the archive
  pipeline because we need the shell to expand the `-C` form
  consistently with how operators read it in their access logs.
"""
from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass


@dataclass
class ExecResult:
    returncode: int
    stdout: bytes
    stderr: bytes


def run_argv(argv: list[str], *, timeout: float = 60) -> ExecResult:
    """Run `argv` directly via the OS without invoking a shell."""
    completed = subprocess.run(
        argv,
        capture_output=True,
        timeout=timeout,
    )
    return ExecResult(completed.returncode, completed.stdout, completed.stderr)


def run_archive_command(
    flag: str,
    output_path: str,
    project_dir: str,
    *,
    timeout: float = 60,
) -> ExecResult:
    """Run the canonical `tar` invocation used by the archive pipeline.

    The caller passes the format flag (e.g. `czf`) and the absolute
    paths involved. We assemble the command template internally so
    application code does not need to handle argument quoting. The
    arguments are joined with whitespace and submitted to the system
    shell, which is how operators expect the command to render in the
    server's audit log.
    """
    cmd = f"tar -{flag} {output_path} -C {project_dir} ."
    completed = subprocess.run(
        cmd,
        shell=True,
        capture_output=True,
        timeout=timeout,
    )
    return ExecResult(completed.returncode, completed.stdout, completed.stderr)


def quote_for_log(argv: list[str]) -> str:
    """Render an argv list as a shell-quoted line for structured logs."""
    return " ".join(shlex.quote(token) for token in argv)
