#!/usr/bin/env python3
"""deploy_execution_smoke.py — post-restart EXECUTION gate for GEOX (step 4b).

    Importable ≠ registered ≠ callable ≠ semantically working.

2026-12-03: commit 35bc5f88 passed import smoke, static liveness, tools/list=29
and /health, then served `geox_model.mode=physics_section` as
"Renderer script not found" for nine minutes — a package relocation had
invalidated an asset path, and nothing that ran before the mode itself could
see it. This gate makes each public tool FAMILY do one small, deterministic,
LOCAL piece of real work: no network, no writes outside tmp, bounded time.

Every case was calibrated to PASS on the known-good tree (a461ec73) and the
asset case FAILS on the pre-fix tree (35bc5f88) — the negative control that
proves the gate fires on the exact failure class it exists for.

Scope notes (so a FAIL is never misread):
- This runs against the systemd-managed service, whose EnvironmentFile admits
  geox_well_ingest (mutate-class) for the auto-anon session. A bare boot without
  that env blocks it at AUTH_GATE (403 INSUFFICIENT_AUTHORITY) by design — expect
  7/8 there, not a regression.
- geox_claim is gated to OPERATOR on every surface; its body is witnessed
  in-process by the deploy script's import smoke (claims._get_memory_store()).

Usage:
    python scripts/deploy_execution_smoke.py [--host 127.0.0.1] [--port 8081] [--timeout 90]
Exit 0 iff every case PASSes. Anything else is a deploy failure → rollback.
Auth (2026-12-29): sends `Authorization: Bearer $GEOX_SECRET_TOKEN` when that env
var is set; sends no Authorization header when it is unset. The value is never printed.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time

import httpx

# ── fixtures ───────────────────────────────────────────────────────────────────
_MINIMAL_LAS = """~VERSION INFORMATION
VERS. 2.0 : CWLS LOG ASCII STANDARD -VERSION 2.0
WRAP. NO : ONE LINE PER DEPTH STEP
~WELL INFORMATION BLOCK
#MNEM. UNIT : VALUE : DESCRIPTION
STRT.M : 100.0 : START DEPTH
STOP.M : 102.0 : STOP DEPTH
STEP.M : 1.0 : STEP
NULL. : -999.25 : NULL VALUE
WELL. : SMOKE-1 : WELL NAME
~CURVE INFORMATION BLOCK
#MNEM. UNIT : DESCRIPTION
DEPT.M : DEPTH
GR.USAPI : GAMMA RAY
~ASCII
100.0 80.0
101.0 82.0
102.0 79.0
"""

# ── predicates ─────────────────────────────────────────────────────────────────
_BAD_STATUS = {"ERROR", "INVALID", "HOLD", "UNAVAILABLE"}


def _base(payload: dict) -> str | None:
    """Envelope rule shared by every case: the call executed and did not error."""
    if payload.get("isError"):
        return "isError=true"
    if payload.get("status") in _BAD_STATUS:
        return f"status={payload.get('status')}"
    err = payload.get("error")
    if isinstance(err, str) and err.strip():
        return f"error={err[:120]!r}"
    if "ok" in payload and not payload["ok"]:
        return "ok=false"
    return None


def _require_ok(payload: dict) -> str | None:
    return _base(payload)


def _require_status_ok(payload: dict) -> str | None:
    return _base(payload) or (None if payload.get("status") == "OK" else f"status={payload.get('status')!r}")


def _require_registry_pass(payload: dict) -> str | None:
    v = payload.get("verdict")
    return _base(payload) or (None if v == "REGISTRY_PASS" else f"verdict={v!r}")


def _require_artifacts(payload: dict) -> str | None:
    fail = _base(payload) or _require_status_ok(payload)
    if fail:
        return fail
    arts = payload.get("artifacts")
    return None if arts else "no artifacts rendered"


# ── cases: (tool, arguments, family, predicate) ────────────────────────────────
CASES: list[tuple[str, dict, str, object]] = [
    (
        "geox_model",
        {"mode": "physics_section", "transect": "sabah_nw_se", "theme": "dark"},
        "model/asset-loading (subprocess + renderer script + spine yaml)",
        _require_artifacts,
    ),
    ("geox_model", {"mode": "flexure", "te_km": [10, 20]}, "model/pure-physics compute", _require_ok),
    (
        "geox_seismic_compute",
        {"mode": "attribute", "attribute": "rms", "amplitude_grid": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]},
        "seismic/attribute numpy",
        _require_status_ok,
    ),
    (
        "geox_geomechanics",
        {"mode": "derive_moduli", "depth_m": 2000, "avg_density_kg_m3": 2300},
        "geomechanics/physics",
        _require_ok,
    ),
    ("geox_source", {"mode": "source_rock", "toc_wt_pct": 5, "tmax_c": 450}, "source-rock/physics", _require_ok),
    (
        "geox_well_ingest",
        {
            "mode": "auto",
            "filename": "smoke.las",
            "well_id": "SMOKE-1",
            "overwrite": True,  # idempotent: same fixed id every deploy, never accumulates
            "content_base64": base64.b64encode(_MINIMAL_LAS.encode()).decode(),
        },
        "well/ingest (data.py seal path, inline LAS)",
        _require_ok,
    ),
    ("geox_spatial", {"mode": "h3_index", "lat": 4.5, "lng": 114.0, "resolution": 7}, "spatial/h3", _require_ok),
    # geox_claim is AUTHORITY_GATE-gated (requires OPERATOR) — unreachable from a
    # sessionless smoke by design. Its body is witnessed in-process by the deploy
    # script's import smoke instead (claims._get_memory_store()), which is the exact
    # line that raised NameError 'os' for 20 days.
    ("geox_surface_status", {"mode": "registry"}, "meta/registry + in-process smoke", _require_registry_pass),
]


# ── minimal MCP streamable-HTTP client (stdlib + httpx) ────────────────────────
class Mcp:
    def __init__(self, host: str, port: int, timeout: float):
        self.url = f"http://{host}:{port}/mcp"
        self.timeout = timeout
        self.session: str | None = None
        self._id = 0
        self._http = httpx.Client(timeout=timeout)
        # 2026-12-29: McpAuthMiddleware answers 401 to every /mcp request without
        # `Authorization: Bearer $GEOX_SECRET_TOKEN` once that token is configured.
        # This smoke is such a client. The value is read from the process
        # environment (deploy_geox_service.sh resolves env → unit EnvironmentFile),
        # is sent only as that header, and is never printed.
        self.token = os.environ.get("GEOX_SECRET_TOKEN") or ""

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.session:
            h["Mcp-Session-Id"] = self.session
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _parse(self, resp: httpx.Response, want_id: int) -> dict:
        ctype = resp.headers.get("content-type", "")
        if "text/event-stream" in ctype:
            for line in resp.text.splitlines():
                if line.startswith("data:"):
                    try:
                        obj = json.loads(line[5:].strip())
                    except Exception:
                        continue
                    if obj.get("id") == want_id:
                        return obj
            return {"error": {"message": f"no SSE data for id={want_id}"}}
        resp.raise_for_status()
        return resp.json()

    def _rpc(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        body = {"jsonrpc": "2.0", "id": self._id, "method": method}
        if params is not None:
            body["params"] = params
        resp = self._http.post(self.url, headers=self._headers(), json=body)
        sid = resp.headers.get("mcp-session-id")
        if sid:
            self.session = sid
        return self._parse(resp, self._id)

    def handshake(self) -> None:
        """initialize → notifications/initialized. Tolerated if the server is stateless."""
        try:
            self._rpc(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "geox-deploy-execution-smoke", "version": "1"},
                },
            )
            self._http.post(
                self.url,
                headers=self._headers(),
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            )
        except Exception:
            self.session = None

    def call(self, tool: str, arguments: dict) -> dict:
        r = self._rpc("tools/call", {"name": tool, "arguments": arguments})
        if "error" in r and r["error"]:
            return {"isError": True, "error": f"jsonrpc: {r['error']}"}
        result = r.get("result", {})
        # Unwrap the GEOX text envelope when it is JSON; keep structuredContent as-is.
        text = ""
        for c in result.get("content", []) or []:
            if c.get("type") == "text":
                text += c.get("text", "")
        payload: dict = {}
        try:
            payload = json.loads(text) if text else {}
        except Exception:
            payload = {"error": f"non-JSON text envelope: {text[:120]!r}"}
        if not isinstance(payload, dict):
            payload = {"error": f"non-dict envelope: {type(payload).__name__}"}
        if result.get("isError"):
            payload["isError"] = True
        if result.get("structuredContent") and isinstance(result["structuredContent"], dict):
            sc = result["structuredContent"]
            payload = {**payload, **{k: v for k, v in sc.items() if k not in payload}}
        return payload


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8081)
    ap.add_argument("--timeout", type=float, default=90.0)
    a = ap.parse_args()

    mcp = Mcp(a.host, a.port, a.timeout)
    print(
        f"[smoke] auth: {'Bearer token present' if mcp.token else 'NO token (GEOX_SECRET_TOKEN unset) — a fail-closed service answers 401'}"
    )
    mcp.handshake()
    failures = 0
    for tool, args, family, pred in CASES:
        t0 = time.perf_counter()
        try:
            payload = mcp.call(tool, args)
        except Exception as exc:  # transport-level failure is still a failure
            payload = {"isError": True, "error": f"{type(exc).__name__}: {exc}"}
        dt = (time.perf_counter() - t0) * 1000
        verdict = pred(payload)
        if verdict:
            failures += 1
            print(f"[smoke] FAIL  {tool:<22} {dt:6.0f}ms  {family}  → {verdict}")
        else:
            print(f"[smoke] PASS  {tool:<22} {dt:6.0f}ms  {family}")
    print(f"[smoke] {len(CASES) - failures}/{len(CASES)} execution cases passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
