#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════════
# GEOX production deploy — SINGLE OWNER for the LIVE model.
#
# Live model (verified 2026-11-24): systemd unit `geox-mcp.service`,
# WorkingDirectory=/opt/geox, editable venv at /opt/geox/.venv, public :8081.
# The retired Docker/GHCR deploy scripts (deploy-vps.sh, deploy-vps-local.sh)
# described a model that is NOT what runs; they were orphaned and are gone from
# the active tree (content remains in git history).
#
# Usage:
#   scripts/deploy_geox_service.sh --check    # verify target/tree/import only, no restart
#   scripts/deploy_geox_service.sh            # deploy: checkout -> smoke -> restart -> probe
#
# Guarantees: refuses on incomplete tree, refuses on failed import, rolls back to the
# last live commit if the restart or post-check fails. Never leaves a half state.
# DITEMPA BUKAN DIBERI
# ═══════════════════════════════════════════════════════════════════════════════
set -euo pipefail

REPO=${GEOX_REPO:-/root/GEOX}
PROD=${GEOX_PROD:-/opt/geox}
SERVICE=${GEOX_SERVICE:-geox-mcp.service}
VENV=${GEOX_VENV:-$PROD/.venv}
PORT=${GEOX_PORT:-8081}
PUBLIC=${GEOX_PUBLIC:-https://geox.arif-fazil.com/mcp}
MODE=${1:-deploy}

die() { echo "STOP: $*" >&2; exit 1; }
say() { echo "[deploy] $*"; }

# ── 0. Bearer token for the deploy's own post-restart probes (2026-12-29) ──────
# McpAuthMiddleware (server.py) rejects every /mcp request without
# `Authorization: Bearer $GEOX_SECRET_TOKEN` once that token is configured. The
# deploy's tools/list + public probes and the execution smoke are /mcp clients
# and must authenticate like any other client. Precedence: the invoking
# environment, else the unit's EnvironmentFile — the file the service itself
# reads, so the probe uses the token the service validates against.
# The value is never echoed, never logged, never placed on a command line:
# curl receives its header through stdin (`--config -`, auth_cfg below).
GEOX_SECRET_TOKEN=${GEOX_SECRET_TOKEN:-}
ENVFILE=${GEOX_ENV_FILE:-/etc/geox/geox.env}
if [ -z "$GEOX_SECRET_TOKEN" ] && [ -r "$ENVFILE" ]; then
  GEOX_SECRET_TOKEN=$(sed -n 's/^GEOX_SECRET_TOKEN=//p' "$ENVFILE" | head -n 1 | tr -d '\r' \
    | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'\$//")
fi
auth_cfg() {
  # curl config on stdin. A token containing a double quote is not representable
  # here; curl then fails → counts=0 → rollback (fails closed, never open).
  if [ -n "$GEOX_SECRET_TOKEN" ]; then printf 'header = "Authorization: Bearer %s"\n' "$GEOX_SECRET_TOKEN"; fi
}
if [ -n "$GEOX_SECRET_TOKEN" ]; then
  say "auth: Bearer token loaded (${#GEOX_SECRET_TOKEN} chars) — probes authenticate"
else
  say "auth: no GEOX_SECRET_TOKEN in env or $ENVFILE — probes send no Authorization"
  say "auth: (a fail-closed service answers 401 → counts=0 → rollback, by design)"
fi

[ -d "$PROD/.git" ] || die "no git repo at $PROD"
PREV=$(git -C "$PROD" rev-parse HEAD 2>/dev/null || true)

# Target = GitHub main as fetched into the production clone (the filtered publication
# commit). The raw repo's local main has different SHAs (filter-repo rewrite) and must
# NOT be used as a deploy target.
git -C "$PROD" fetch origin main -q
TARGET=$(git -C "$PROD" rev-parse origin/main)
say "target (origin/main): ${TARGET:0:9}   previous (live): ${PREV:0:9}"

# ── 1. checkout target in the production clone ────────────────────────────────
git -C "$PROD" fetch origin main -q
git -C "$PROD" checkout --detach "$TARGET" >/dev/null
[ "$(git -C "$PROD" rev-parse HEAD)" = "$TARGET" ] || die "prod HEAD != target"

# ── 2. completeness (projection gate is not enough) ───────────────────────────
# 2026-12-03: root geox/ was the legacy twin archived by forge/lifecycle-obs
# (it shadowed src/geox on sys.path[0]). The live package is src/geox_mcp; the
# Phase B observability package tools_wiring imports unconditionally is src/geox.
for p in src/geox src/geox_mcp src/geox_mcp/static_liveness.py tools.json pyproject.toml src/geox_mcp/server.py; do
  [ -e "$PROD/$p" ] || die "incomplete tree: missing $p"
done

# ── 3. import smoke BEFORE any restart ────────────────────────────────────────
( cd "$PROD" && "$VENV/bin/python" - <<'PY'
import geox_mcp.server  # noqa: F401
from geox_mcp.registry import public_tool_names
n = len(public_tool_names())
assert n > 0, "no public tools"
# In-process execution witness for the authority-gated body import smoke cannot see:
# geox_claim raised NameError 'os' for 20 days while this import stayed green.
# _get_memory_store() is fail-closed: without the service env it raises a deliberate
# RuntimeError AFTER the os.environ line — which is the proof that line executed.
# A NameError here is the exact bug class and must propagate.
from geox_mcp.tools.claims import _get_memory_store as _gms
try:
    _gms(); _witness = "store opened"
except RuntimeError as _e:
    if "GEOX_EARTH_MEMORY_DB" not in str(_e):
        raise
    _witness = "fail-closed (env unset) — os line executed"
print(f"[deploy] import OK — public tools {n}; claims._get_memory_store(): {_witness}")
PY
) || { [ -n "$PREV" ] && git -C "$PROD" checkout --detach "$PREV" >/dev/null 2>&1; die "import smoke failed"; }

# ── 3b. static liveness — undefined names a real call would execute ──────────
# 2026-12-01: geox_claim raised NameError for 20 days (`os` never imported) while
# import smoke stayed green — importing a module never executes a function body.
# This probe keeps only F821 errors in reachable code (no annotations, no dead
# tails). Deploy refuses rather than shipping a body that cannot run.
( cd "$PROD" && "$VENV/bin/python" -m geox_mcp.static_liveness >/dev/null ) || {
  [ -n "$PREV" ] && git -C "$PROD" checkout --detach "$PREV" >/dev/null 2>&1
  die "static liveness failed (undefined name in reachable code)"
}
say "static liveness OK (no executable undefined names)"

if [ "$MODE" = "--check" ]; then say "--check OK (no restart)"; exit 0; fi

# ── 4. restart + post-deploy proof, with rollback ─────────────────────────────
rollback() {
  say "ROLLBACK to ${PREV:0:9}"
  git -C "$PROD" checkout --detach "$PREV" >/dev/null 2>&1 || die "rollback checkout failed"
  systemctl restart "$SERVICE"
  sleep 6
  systemctl is-active --quiet "$SERVICE" || die "rollback restart failed — MANUAL INTERVENTION"
  say "rollback live; service active"
  exit 1
}

systemctl restart "$SERVICE"
sleep 6
systemctl is-active --quiet "$SERVICE" || rollback

# 2026-12-29: the Authorization header (when a token is configured) is fed from
# stdin. Also `{ grep || true; }`: under `set -euo pipefail` a 401 body has no
# "name" match, which made this assignment fail and the script EXIT silently —
# no "live tools" line, NO rollback, TARGET left live. Now it reaches rollback.
counts=$(auth_cfg | curl -s -m 15 --config - -X POST "http://127.0.0.1:${PORT}/mcp" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' \
  | { grep -o '"name":"geox_[a-z_0-9]*"' || true; } | sort -u | wc -l)
say "live tools: $counts"
[ "${counts:-0}" -gt 0 ] || rollback

# ── 4b. EXECUTION smoke — importable ≠ registered ≠ callable ≠ working ────────
# 2026-12-03: 35bc5f88 passed import, static liveness, tools/list=29 and /health,
# then served geox_model.physics_section as "Renderer script not found" for nine
# minutes. Each public tool family now does one small deterministic LOCAL piece of
# real work (asset loading included). Calibrated PASS on a461ec73; FAILs on 35bc5f88.
( export GEOX_SECRET_TOKEN; "$VENV/bin/python" "$PROD/scripts/deploy_execution_smoke.py" --port "$PORT" ) || rollback

# Public probe retries. Measured 2026-12-03: 2 of 3 deploys got HTTP 429 from the
# edge at t+6s (right after restart) and 200 by t+25s — the box's own federation
# probes share the egress IP, so the first post-restart seconds sit in a shared
# rate-limit bucket. A single-shot probe measures one packet, not reachability.
# Exhausted retries is still a real outage → rollback (unchanged).
pub=000; _pub_try=0
while [ "$_pub_try" -lt 6 ]; do
  _pub_try=$((_pub_try + 1))
  pub=$(curl -s -m 15 -o /dev/null -w '%{http_code}' "$PUBLIC" || echo 000)
  [ "$pub" = "200" ] && break
  sleep 4
done
say "public MCP: $pub (attempt $_pub_try/6)"
[ "$pub" = "200" ] || rollback

say "DEPLOYED ${TARGET:0:9} — service active, ${counts} tools, public ${pub}"
say "verify strict surface: python3 scripts/deploy_gate.py (if configured)"
