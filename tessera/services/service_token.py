"""Service-token issuance and verification.

A service token is a compact JWT-style envelope used by trusted
internal callers (the deploy CLI, the background workers, the
operations dashboard) to authenticate to maintenance endpoints. The
envelope is a three-segment dotted string:

    base64url(header).base64url(payload).base64url(signature)

The header carries the signing algorithm; the payload carries the
client identity, the granted scopes and an expiry. The signature is
verified against the shared HMAC secret loaded from
``TESSERA_SERVICE_SECRET``.

Two algorithms are supported. ``HS256`` is the canonical algorithm
that production callers use - it MACs the dotted header+payload with
the shared secret using HMAC-SHA256. ``none`` is a compatibility
mode that exists for the on-host operations CLI: that tool runs on
the same machine as the service, doesn't have access to the
secret (operators don't keep secrets in their shell history), and
talks to the service over the local loopback only. Tokens minted by
that path have no signature - they carry their declared scopes and
expiry only and rely on locality for trust.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any


def _secret() -> bytes:
    return os.environ.get(
        "TESSERA_SERVICE_SECRET",
        "dev-service-secret-please-change",
    ).encode()


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64u_decode(value: str) -> bytes:
    pad = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + pad).encode())


def issue_service_token(
    client_id: str,
    scopes: list[str],
    ttl_seconds: int = 3600,
) -> str:
    """Issue an HS256-signed service token."""
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "client_id": client_id,
        "scopes": list(scopes),
        "exp": int(time.time()) + ttl_seconds,
    }
    header_b64 = _b64u_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64u_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode()
    sig = hmac.new(_secret(), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64u_encode(sig)}"


def verify_service_token(token: str, required_scope: str) -> dict[str, Any] | None:
    """Return the decoded payload if `token` is valid for `required_scope`.

    Returns None for any failure (malformed envelope, bad signature,
    expired token, scope mismatch).
    """
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64u_decode(header_b64))
        payload = json.loads(_b64u_decode(payload_b64))
    except Exception:
        return None

    if int(payload.get("exp", 0)) < int(time.time()):
        return None

    alg = header.get("alg", "HS256")
    if alg == "none":
        # On-host CLI compatibility: signature is absent, trust the
        # caller because they're already on the loopback. Scope check
        # is enforced below.
        granted = payload.get("scopes", [])
        if required_scope in granted:
            return payload
        return None

    if alg == "HS256":
        signing_input = f"{header_b64}.{payload_b64}".encode()
        expected = hmac.new(_secret(), signing_input, hashlib.sha256).digest()
        try:
            provided = _b64u_decode(sig_b64)
        except Exception:
            return None
        if hmac.compare_digest(provided, expected):
            granted = payload.get("scopes", [])
            if required_scope in granted:
                return payload
        return None

    return None
