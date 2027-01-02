"""Fail-closed HTTP Bearer authentication (P0 security criteria 1 and 4).

Rules under test — McpAuthMiddleware on the HTTP transport:
  * Any PRESENTED Authorization credential that is not the configured Bearer token → 401.
  * When GEOX_SECRET_TOKEN is unset, NO presented credential can succeed — including
    the empty credential "Bearer " and the retired "stdio-bypass" sentinel.
  * A non-ASCII header value is a 401, never a 500 (constant-time compare on bytes).
  * A request with NO Authorization header is 401 exactly like a wrong credential —
    there is no anonymous pass-through and no session is minted for it; a 401 never
    carries session/identity material.
  * The import-time stdio heuristic is gone: with the token unset and stdin not a tty
    (the exact systemd condition that used to mint "stdio-bypass"), the token stays "".
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

import geox_mcp.server as server

TOKEN = "unit-test-secret-token"
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
}
BASE_HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


@pytest.fixture(scope="module")
def client():
    # raise_server_exceptions=False → a crash inside the middleware surfaces as 500,
    # so "401 not 500" assertions below cannot be masked by an exception.
    with TestClient(server.create_app(), raise_server_exceptions=False) as c:
        yield c


def _post_payload(client, payload, extra_headers):
    headers = dict(BASE_HEADERS)
    headers.update(extra_headers)
    return client.post("/mcp", json=payload, headers=headers)


def _post(client, extra_headers):
    return _post_payload(client, INIT, extra_headers)


def _assert_401(resp):
    assert resp.status_code == 401, resp.text
    body = resp.json()
    assert body["error"] == "Unauthorized"
    # Criterion 4: an authentication failure is never convertible into trusted evidence.
    lowered = resp.text.lower()
    assert "session" not in lowered and "actor" not in lowered
    assert "mcp-session-id" not in resp.headers
    # The 401 came from McpAuthMiddleware, not from a transport guard reframing the
    # credential as a session id (Bearer→sid fallback removed, 2026-12-28).
    assert "x-mcp-session-guard" not in resp.headers


# ── token configured ──────────────────────────────────────────────────────────────


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(server, "GEOX_SECRET_TOKEN", TOKEN)


def test_valid_bearer_is_not_rejected(client, configured):
    # initialize is session-less, so a valid credential must clear every transport
    # layer: neither a 401 from McpAuth nor a guard 400 passing as "not rejected".
    resp = _post(client, {"Authorization": f"Bearer {TOKEN}"})
    assert resp.status_code != 401
    assert resp.status_code != 400, resp.text
    assert "Unauthorized" not in resp.text
    assert "x-mcp-session-guard" not in resp.headers


@pytest.mark.parametrize(
    "presented",
    [
        "Bearer wrong-token",
        "Bearer {token}x",  # prefix of the real token
        "Bearer  {token}",  # double space
        "bearer {token}",  # scheme is matched exactly (unchanged behaviour)
        "Bearer",  # no credential
        "",  # empty header value is still a presented credential
        "Basic dXNlcjpwYXNz",  # other scheme
        "Bearer stdio-bypass",  # retired sentinel is not a credential
    ],
)
def test_any_other_presented_credential_is_401(client, configured, presented):
    resp = _post(client, {"Authorization": presented.replace("{token}", TOKEN)})
    _assert_401(resp)


def test_non_ascii_credential_is_401_not_500(client, configured):
    # Starlette decodes header bytes as latin-1; str compare_digest would raise TypeError.
    resp = _post(client, {"Authorization": "Bearer é-ẞ".encode()})
    _assert_401(resp)


# ── token UNSET: nothing can authenticate ─────────────────────────────────────────


# ── a session-id-shaped value is a credential, never a session id ────────────────
# Before the P0 fix both the transport guard and the lifecycle middleware read a
# Bearer value as a fallback session id, so any well-shaped value (32-hex, UUID,
# ANON-*) bypassed McpAuth entirely (fail-open; deployed behaviour was `auto-anon`).

SID_SHAPED = ["a" * 32, "123e4567-e89b-12d3-a456-426614174000", "ANON-abcDEF_0123456789"]
SESSION_REQUIRED = {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "geox://x"}}
WELL_SHAPED_SID = "b" * 32


@pytest.mark.parametrize("sid_shaped", SID_SHAPED)
def test_session_id_shaped_bearer_is_401_on_initialize(client, configured, sid_shaped):
    resp = _post(client, {"Authorization": f"Bearer {sid_shaped}"})
    _assert_401(resp)


@pytest.mark.parametrize("sid_shaped", SID_SHAPED)
def test_session_id_shaped_bearer_is_401_even_with_session_header(client, configured, sid_shaped):
    # A well-shaped session header clears the outermost transport guard, so this
    # request reaches McpAuth at its ORIGINAL stack position and is answered there.
    resp = _post_payload(
        client,
        SESSION_REQUIRED,
        {"Authorization": f"Bearer {sid_shaped}", "Mcp-Session-Id": WELL_SHAPED_SID},
    )
    _assert_401(resp)


# ── as-is middleware order: the transport guard stays outermost ──────────────────
# The P0 change did NOT re-order the stack. A session-required request without a
# session header is answered by the guard (400) before McpAuth sees it. That boundary
# is recorded here rather than hidden; no identity is established on that path.


def test_invalid_bearer_without_session_header_on_session_required_method_is_guard_400(client, configured):
    resp = _post_payload(client, SESSION_REQUIRED, {"Authorization": "Bearer wrong-token"})
    assert resp.status_code == 400, resp.text
    assert resp.headers["x-mcp-session-guard"] == "complete-400"
    # Criteria 2 and 4: nothing is minted, no actor is named, no session is echoed.
    assert "mcp-session-id" not in resp.headers
    lowered = resp.text.lower()
    assert "auto-anon" not in lowered and "actor" not in lowered and "unauthorized" not in lowered


def test_valid_bearer_without_session_header_on_session_required_method_is_guard_400(client, configured):
    # A valid credential does not manufacture a session: the header is still required.
    resp = _post_payload(client, SESSION_REQUIRED, {"Authorization": f"Bearer {TOKEN}"})
    assert resp.status_code == 400, resp.text
    assert resp.headers["x-mcp-session-guard"] == "complete-400"
    assert "Unauthorized" not in resp.text


def test_valid_bearer_with_session_header_is_not_401(client, configured):
    resp = _post_payload(
        client,
        SESSION_REQUIRED,
        {"Authorization": f"Bearer {TOKEN}", "Mcp-Session-Id": WELL_SHAPED_SID},
    )
    assert resp.status_code != 401, resp.text
    assert "x-mcp-session-guard" not in resp.headers


@pytest.fixture
def unset(monkeypatch):
    monkeypatch.setattr(server, "GEOX_SECRET_TOKEN", "")


@pytest.mark.parametrize("presented", ["Bearer ", "Bearer anything", "Bearer stdio-bypass", ""])
def test_unset_token_rejects_every_presented_credential(client, unset, presented):
    resp = _post(client, {"Authorization": presented})
    _assert_401(resp)


# ── no credential presented → 401 like a wrong credential (strict fail-closed) ─────


@pytest.mark.parametrize("token_value", [TOKEN, ""])
def test_absent_authorization_is_401(client, monkeypatch, token_value):
    monkeypatch.setattr(server, "GEOX_SECRET_TOKEN", token_value)
    resp = _post(client, {})
    _assert_401(resp)


# ── bypasses preserved ────────────────────────────────────────────────────────────


def test_non_mcp_path_is_not_authenticated(client, configured):
    resp = client.get("/health", headers={"Authorization": "Bearer wrong"})
    assert resp.status_code != 401


def test_cors_preflight_is_not_authenticated(client, configured):
    resp = client.options("/mcp", headers={"Authorization": "Bearer wrong", "Origin": "http://test"})
    assert resp.status_code != 401


# ── the stdio heuristic is gone at the source and at import time ──────────────────


def test_stdio_bypass_sentinel_absent_from_source():
    src = Path(server.__file__).read_text(encoding="utf-8")
    assert "stdio-bypass" not in src
    assert "_is_stdio" not in src


def test_import_with_token_unset_and_non_tty_stdin_does_not_mint_sentinel(tmp_path):
    # stdin not a tty + argv without --host/--port/http/808 is precisely the condition
    # under which the retired heuristic minted "stdio-bypass" on the systemd service.
    env = dict(os.environ)
    env.update({"GEOX_SECRET_TOKEN": "", "FASTMCP_INSPECT_TOKEN": "", "PYTHONDONTWRITEBYTECODE": "1"})
    code = "import geox_mcp.server as s; print(repr(s.GEOX_SECRET_TOKEN))"
    proc = subprocess.run(
        [sys.executable, "-c", code],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=env,
        cwd=tmp_path,
        text=True,
        timeout=180,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    assert proc.stdout.strip().splitlines()[-1] == "''"
