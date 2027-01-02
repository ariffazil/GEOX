"""
geox_middleware.py — FastMCP Governance Middleware for GEOX
============================================================

FORGE 2026-06-25 — replaces the legacy_mcp_handler RT1/RT3 enforcement
that lived in server.py. Moves constitutional governance from the HTTP
transport layer to FastMCP's native Middleware hook system.

DITEMPA BUKAN DIBERI — Forged, Not Given

Governance model:
  RT1  (Runtime Tier 1): tool name must be in CANONICAL_PUBLIC_TOOLS.
                          Blocks undeclared tools (F8 LAW).
  RT3  (Runtime Tier 3): irreversible tools require ack_irreversible=True.
                          Blocks irreversible state changes without sovereign consent (F1 AMANAH).
  organ_governance:       route C2+/IRREVERSIBLE through arifOS kernel for judgment.
                          (F1 AMANAH + F13 SOVEREIGN).

The middleware runs at the FastMCP method layer — NOT the HTTP layer —
which means it only fires for actual MCP messages (not health checks,
not static file routes, not /ready probes). That eliminates the wasted
work the old HTTP middlewares did.

FastMCP converts ToolError → clean JSON-RPC error response, so RT1/RT3
violations surface to clients as proper MCP errors with no custom plumbing.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time as _time
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

# C3 FIX: thread-local context to carry validated SCT authority through
# to the authority gate. The SCT gate validates the token, but strips it
# from arguments before enforce_authority runs. This context bridges the gap.
_validated_sct_context = threading.local()

from fastmcp.exceptions import ToolError

try:  # FastMCP wraps pydantic arg errors in its own ValidationError (not a ValueError)
    from fastmcp.exceptions import ValidationError as _FastMCPValidationError
except ImportError:  # pragma: no cover — older/newer fastmcp without this class

    class _FastMCPValidationError(Exception):  # type: ignore[no-redef]
        pass


from fastmcp.server.middleware import Middleware
from mcp.types import ListToolsResult

if TYPE_CHECKING:
    from fastmcp.server.middleware import CallNext, MiddlewareContext

logger = logging.getLogger("geox.governance.middleware")

# Phase A1 (2026-07-12): MCP lifecycle gate — reject tools/call until
# client sends notifications/initialized after initialize (spec 2025-06-18).
# Soft-allow tools/list (discovery). Env GEOX_LIFECYCLE_GATE=0 disables.
_LIFECYCLE_GATE_ENABLED = os.getenv("GEOX_LIFECYCLE_GATE", "1").strip().lower() not in (
    "0",
    "false",
    "off",
    "no",
)
# Session-id → ready. Module-level (not ctx state) so HTTP streamable sessions
# share the flag across initialize / notification / tools/call hops.
_LIFECYCLE_READY: dict[str, bool] = {}


def mark_lifecycle_pending(session_id: str, source: str = "unknown") -> None:
    """Mark session as post-initialize, awaiting notifications/initialized."""
    if not session_id:
        return
    _LIFECYCLE_READY[session_id] = False
    logger.info(
        "lifecycle: session=%s PENDING (%s) gate=%s",
        session_id,
        source,
        "on" if _LIFECYCLE_GATE_ENABLED else "off",
    )


def mark_lifecycle_ready(session_id: str, source: str = "unknown") -> None:
    """Mark session ready for tools/call after notifications/initialized."""
    if not session_id:
        return
    _LIFECYCLE_READY.pop(session_id, None)
    logger.info("lifecycle: session=%s READY (%s)", session_id, source)


def is_lifecycle_blocked(session_id: str) -> bool:
    """True if this session must not call tools yet."""
    if not _LIFECYCLE_GATE_ENABLED or not session_id:
        return False
    # Only block when we have explicitly marked pending (False).
    return _LIFECYCLE_READY.get(session_id) is False


def _session_id_from_context(context: MiddlewareContext[Any]) -> str | None:
    """Best-effort MCP session id from FastMCP context or message meta."""
    try:
        fctx = context.fastmcp_context
        if fctx is not None:
            try:
                sid = fctx.session_id
                if sid:
                    return str(sid)
            except Exception:
                pass
    except Exception:
        pass
    # Fallback: some transports only expose header via request context
    try:
        fctx = context.fastmcp_context
        rc = getattr(fctx, "request_context", None) if fctx else None
        req = getattr(rc, "request", None) if rc else None
        if req is not None:
            headers = getattr(req, "headers", {}) or {}
            sid = headers.get("mcp-session-id") or headers.get("Mcp-Session-Id")
            if sid:
                return str(sid)
    except Exception:
        pass
    return None


def _ensure_session_header(headers: dict, tool_name: str) -> str:
    """Auto-mint ANON-xxx if no session header present. Platform-agnostic."""
    import uuid

    sid = headers.get("mcp-session-id") or headers.get("Mcp-Session-Id")
    if sid:
        return str(sid)
    # No session header — auto-mint ANON-xxx
    anon_id = f"ANON-{uuid.uuid4().hex[:16]}"
    # Inject into headers for downstream middleware
    headers["mcp-session-id"] = anon_id
    headers["Mcp-Session-Id"] = anon_id
    return anon_id


# ── Governed rejection envelope schema (P0 #1 fix, 2026-07-10) ─────────────
# Every error path produces this structured envelope. Never bare strings.
GOVERNED_ERROR_CODES: dict[str, dict] = {
    "SCHEMA_REJECTION": {
        "code": -32602,  # Invalid Params — schema validation failure (was -32002 pre-2026-07-28)
        "http_status": 422,
        "message_template": "Schema validation failed for '{tool}': {detail}",
    },
    "GOVERNANCE_BLOCK": {
        "code": -32003,
        "http_status": 423,
        "message_template": "Governance blocked '{tool}': {detail}",
    },
    "INTERNAL_ERROR": {
        "code": -32001,
        "http_status": 500,
        "message_template": "Internal error in '{tool}': {detail}",
    },
}


def compose_gov_block_error_message(
    *,
    guard: str,
    gov_verdict: str,
    trace_id: str,
    lane: str,
    reason: str,
    fix: str,
) -> str:
    """Compose the client-facing GOV_BLOCK message.

    P2 2026-10-30 (p2-geox-governance-hold-reason-empty; lesson: "a HOLD
    gate must name its reason — an empty reason is a blind gate"):
    never compose a bare ``verdict=HOLD · trace=gov-…`` line.

    P3 2026-10-30 (Arif review): PUBLIC-EDGE ALLOWLIST — the message is
    composed ONLY from the sanctioned fields (guard, verdict, trace,
    lane, reason, fix). No internal key names, no raw error detail, no
    err_data dumps. reason = missing | "" | whitespace-only | None |
    non-string all normalize to a REASON_WITHHELD marker that names the
    defect and points at the server-side trace. Raw detail stays in the
    server log, correlated by trace id — never in the client message.
    """
    if not isinstance(reason, str):
        reason = ""
    reason = reason.strip()
    if not reason:
        reason = (
            "REASON_WITHHELD (p2-geox-governance-hold-reason-empty): "
            f"guard '{guard or 'UNKNOWN_GUARD'}' did not name its reason; "
            "correlate server logs with this trace"
        )
    parts = [s for s in [guard or "UNKNOWN_GUARD", f"verdict={gov_verdict}", f"trace={trace_id}"] if s]
    if lane:
        parts.append(f"lane={lane}")
    # P3 2026-07-31 (FI-008 GEOX jam flow-restore): slice to 300 (was 120).
    # 120 chars is enough to drop a 21-char session_id like SEAL-xxxxxxxx.
    parts.append(reason[:300])
    if isinstance(fix, str) and fix.strip():
        # P3 (FI-008): slice to 300 for symmetry with reason.
        parts.append(f"fix: {fix.strip()[:300]}")
    return " · ".join(parts)


def _extract_recovery_from_error(
    exc: Exception,
    tool_name: str,
    tool_schema: dict | None = None,
) -> dict | None:
    """Extract self-healing recovery hints from a validation error.

    P0 — Faucet-inspired: when a schema rejection occurs, introspect the
    exception to discover what fields/values ARE available, so the agent
    can self-correct instead of guessing blindly.

    Layer 1.5 enhancement: when tool_schema (inputSchema) is provided,
    extract ALL valid field names and use fuzzy matching (difflib) to
    suggest corrections for rejected fields.

    Returns a recovery dict compatible with arifOS RecoveryContext shape:
        {level, rejected_fields, available, closest_match, retryable}
    or None if no recovery information can be extracted.
    """
    import difflib
    import re

    available: list[str] = []
    rejected_fields: list[str] = []
    closest_match: dict[str, list[str]] = {}
    MAX_RECOVERY_FIELDS = 20

    # ── Extract available fields from tool schema (Layer 1.5) ────────
    schema_available: list[str] = []
    if isinstance(tool_schema, dict):
        props = tool_schema.get("properties", {})
        if isinstance(props, dict):
            schema_available = sorted(k for k in props.keys() if k not in ("session_id", "actor_id", "trace_id", "_envelope"))

    try:
        # Pydantic ValidationError — extract rejected field names from errors()
        if hasattr(exc, "errors"):
            for err in exc.errors():
                loc = err.get("loc", ())
                if loc and isinstance(loc[0], str):
                    field_name = loc[0]
                    if field_name not in ("session_id", "actor_id", "trace_id", "_envelope"):
                        if field_name not in rejected_fields:
                            rejected_fields.append(field_name)
                        # Also collect from error context if available
                        ctx = err.get("ctx", {})
                        if "expected" in ctx and isinstance(ctx["expected"], (list, set)):
                            for f in ctx["expected"]:
                                if isinstance(f, str) and f not in available:
                                    available.append(f)

        # TypeError from missing/extra args — extract from message
        elif isinstance(exc, TypeError):
            msg = str(exc)
            # Pattern: "unexpected keyword argument 'field_name'"
            m = re.search(r"unexpected keyword argument '(\w+)'", msg)
            if m:
                rejected_fields.append(m.group(1))
            # Pattern: "missing a required argument: 'field_name'"
            m2 = re.search(r"missing a required argument: '(\w+)'", msg)
            if m2:
                rejected_fields.append(m2.group(1))

        # KeyError — the missing key IS the field name
        elif isinstance(exc, KeyError):
            key = str(exc).strip("'\"")
            rejected_fields.append(key)

        # ValueError with field-like messages
        elif isinstance(exc, ValueError):
            msg = str(exc)
            m = re.search(r"['\"]?(\w+)['\"]?\s+(?:is not|not in|invalid|unknown)", msg, re.I)
            if m:
                rejected_fields.append(m.group(1))

    except Exception:
        pass  # Recovery extraction is best-effort, never blocks the error

    # ── Merge: schema fields > error-extracted fields ────────────────
    if schema_available:
        available = schema_available
    # Deduplicate
    rejected_fields = list(dict.fromkeys(rejected_fields))

    # ── Fuzzy match: rejected → closest valid fields ────────────────
    if rejected_fields and (available or schema_available):
        target_list = available or schema_available
        for bad in rejected_fields:
            # Fuzzy ratio + substring overlap
            fuzzy = difflib.get_close_matches(bad, target_list, n=3, cutoff=0.4)
            substr = [k for k in target_list if bad.lower() in k.lower() or k.lower() in bad.lower()]
            merged = list(dict.fromkeys(substr + fuzzy))[:4]
            if merged:
                closest_match[bad] = merged

    # ── Build recovery block ────────────────────────────────────────
    if not rejected_fields and not available and not closest_match:
        return None

    return {
        "level": "field" if (available or schema_available) else "tool",
        "rejected_fields": rejected_fields[:MAX_RECOVERY_FIELDS],
        "available": (available or schema_available)[:MAX_RECOVERY_FIELDS],
        "closest_match": closest_match if closest_match else None,
        "discovery_tool": f"{tool_name.split('_')[0]}_describe" if "_" in tool_name else None,
        "retryable": True,
    }


def build_governed_error_envelope(
    tool_name: str,
    error_class: str,
    detail: str,
    session_id: str | None = None,
    trace_id: str | None = None,
    recovery: dict | None = None,
) -> dict:
    """Build a governed rejection envelope for any error path.

    Guarantees: status, error_code, trace_id, session_id, evidence_refs, _epistemic
    Non-null on every path. Never returns bare string.

    P0: Optional recovery hints for self-healing (Faucet-inspired).
    When error_class is SCHEMA_REJECTION, callers should pass recovery
    extracted from _extract_recovery_from_error() so agents can self-correct.
    """
    error_spec = GOVERNED_ERROR_CODES.get(error_class, GOVERNED_ERROR_CODES["INTERNAL_ERROR"])

    data: dict = {
        "guard": error_class,
        "verdict": "HOLD" if error_class != "INTERNAL_ERROR" else "ERROR",
        "tool": tool_name,
        # P2 2026-10-30 (p2-geox-governance-hold-reason-empty): every
        # governed envelope names its reason — downstream composers and
        # agents must never meet an unnamed HOLD.
        "reason": str(detail)[:300],
        "error_class": error_class,
        "trace_id": trace_id or str(uuid.uuid4()),
        "session_id": session_id or "anonymous",
        "evidence_refs": [error_class],
        "_epistemic": {
            "output_class": "ERROR",
            "ai_involvement": "NONE",
            "authority_claim": "GOVERNED",
            "evidence_source": "COMPUTED",
            "tagged_at": datetime.now(UTC).isoformat(),
            "schema_version": "1.0.0",
        },
    }

    # P0: Attach recovery hints when available (self-healing envelope)
    if recovery:
        data["recovery"] = recovery

    # ── Layer 2: WAL append (arifOS failure_wal.py) ──────────────────
    # Synchronous, non-blocking. WAL failure never blocks the error response.
    # 2026-10-22 FIX: arifosmcp absent from /opt/geox/.venv made this import
    # no-op silently (memory GAP-2026-10). Wire the LOCAL failure_wal first.
    try:
        try:
            from arifosmcp.runtime.failure_wal import wal_append
        except ImportError:
            from .failure_wal import wal_append as _local_wal_append

            def wal_append(**kw):
                # Map middleware kwargs onto local failure_wal signature
                return _local_wal_append(
                    tool=kw.get("tool"),
                    error_class=kw.get("code"),
                    detail=kw.get("message", ""),
                    session_id=(kw.get("context") or {}).get("session_id"),
                    trace_id=(kw.get("context") or {}).get("trace_id"),
                    recovery=kw.get("context"),
                )

        wal_append(
            code=error_class,
            message=str(detail)[:200],
            organ="geox",
            tool=tool_name,
            parameter=recovery.get("rejected_fields", [None])[0] if recovery else None,
            received=None,
            available=recovery.get("available") if recovery else None,
            discovery_tool=recovery.get("discovery_tool") if recovery else None,
            context={
                "trace_id": data["trace_id"],
                "session_id": session_id,
                "recovery_level": recovery.get("level") if recovery else None,
            },
        )
    except Exception:
        pass  # WAL failure MUST NEVER block the error response

    return {
        "jsonrpc": "2.0",
        "id": None,
        "error": {
            "code": error_spec["code"],
            "message": error_spec["message_template"].format(
                tool=tool_name,
                detail=str(detail)[:200],
            ),
            "data": data,
        },
    }


class GeoxGovernanceMiddleware(Middleware):
    """
    Constitutional governance for GEOX tools at the FastMCP method layer.

    Replaces the per-request JSON-RPC dispatch logic that used to live in
    legacy_mcp_handler. This is the FORGE 2026-06-25 refactor.

    Hooks:
      - on_initialize   → log session start; no enforcement (initialize is metadata only)
      - on_call_tool    → RT1 (canonical name) + RT3 (ack_irreversible) + organ_governance

    Resources, prompts, and list_* calls are ungoverned — they are
    evidence-bearing reads that arifOS already routes as REFLECT_ONLY.
    """

    # Tools that perform irreversible state changes.
    # F1 AMANAH: no irreversible action without explicit human consent.
    _IRREVERSIBLE_TOOLS: frozenset[str] = frozenset(
        {
            "geox_claim",  # commit_ledger (alias seal) requires ack_irreversible=True
            "geox_prospect",  # commit_ledger (alias seal) requires ack_irreversible=True
        }
    )

    # Tools that wrap all parameters in an `arguments: dict` parameter.
    # MCP clients send flat parameters; these tools need them nested.
    _WRAPPER_TOOLS: frozenset[str] = frozenset(
        {
            "geox_3d_model",
            "geox_bathymetry_ingest",
            # geox_claim is FLAT (mode/session_id/actor_id params) — not an arguments-dict wrapper
            "geox_climate_reanalysis",
            "geox_cognitive_rank_hypotheses",
            "geox_earthquake_catalog",
            "geox_erddap_query",
            "geox_geochem_query",
            "geox_geology_map_query",
            "geox_gravity_change_query",
            "geox_heatflow_query",
            "geox_hydrology_query",
            "geox_ocean_query",
            "geox_paleomag_query",
            "geox_panel_d_render",
            "geox_petrophysics",
            "geox_physical_reality_interpret",
            "geox_plate_reconstruct",
            "geox_relief_ingest",
            "geox_satellite_catalog",
            "geox_segy_audit",
            "geox_seismic_ingest",
            "geox_seismic_interpret",
            "geox_space_weather",
            "geox_stress_query",
            "geox_subsurface_model",
            "geox_uk_petroleum_query",
            "geox_vision",
            "geox_visual_enhance",
            "geox_visual_generate_hypotheses",
            "geox_visual_understand",
            "geox_wealth_consequence",
            "geox_well_desurvey",
            "geox_well_ingest",
            "geox_well_qc",
            "geox_well_tie",
        }
    )

    def __init__(
        self,
        *,
        canonical_public_tools: set[str],
        canonical_internal_tools: set[str],
        canonical_compat_tools: set[str],
        arifos_route_query_enabled: bool = False,
        check_governance_fn: Any = None,
    ) -> None:
        """
        Args:
          canonical_public_tools: set of public tool names (RT1 tools/list surface)
          canonical_internal_tools: set of internal tool names callable at runtime but hidden from tools/list
          canonical_compat_tools: backward-compat alias names accepted by on_call_tool but NOT exposed in tools/list
          arifos_route_query_enabled: if True, route_query tool gets a pass-through lane
          check_governance_fn: async (tool_name, args) -> (verdict, error_response|None)
                               imported lazily to avoid circular imports at module load.
        """
        # on_call_tool accepts public + internal + compat surfaces.
        self._EXECUTABLE_SURFACE: set[str] = (
            set(canonical_public_tools) | set(canonical_internal_tools) | set(canonical_compat_tools)
        )
        # on_list_tools exposes ONLY canonical tools to clients (single truth)
        self._PUBLIC_SURFACE: set[str] = set(canonical_public_tools)
        # Layer 1.5 schema cache (filled by on_list_tools). Was never initialised →
        # AttributeError on every SCHEMA_REJECTION path (found 2026-10-20 e2e).
        self._tool_schemas: dict[str, dict] = {}
        self._arifos_route_query_enabled = arifos_route_query_enabled
        self._check_governance = check_governance_fn
        logger.info(
            f"GeoxGovernanceMiddleware armed: {len(self._PUBLIC_SURFACE)} public tools, "
            f"{len(self._EXECUTABLE_SURFACE)} executable tools (incl. compat), "
            f"{len(self._IRREVERSIBLE_TOOLS)} irreversible tools, "
            f"route_query={'enabled' if arifos_route_query_enabled else 'disabled'}"
        )

    # ── HOOKS ─────────────────────────────────────────────────────────────────

    async def on_initialize(
        self,
        context: MiddlewareContext[Any],
        call_next: CallNext[Any, Any],
    ) -> Any:
        """Log initialize; mark session as awaiting client notifications/initialized."""
        try:
            client_info = context.message.params.clientInfo if context.message and context.message.params else None
            logger.info(
                "session_init: client=%s version=%s",
                getattr(client_info, "name", "unknown"),
                getattr(client_info, "version", "unknown"),
            )
        except Exception:
            pass
        result = await call_next(context)
        # After server accepts initialize, session is NOT yet ready for tools/call
        # until client sends notifications/initialized (Phase A1 lifecycle gate).
        try:
            sid = _session_id_from_context(context)
            if sid:
                _LIFECYCLE_READY[sid] = False
                logger.info(
                    "lifecycle: session=%s awaiting notifications/initialized (gate=%s)",
                    sid,
                    "on" if _LIFECYCLE_GATE_ENABLED else "off",
                )
        except Exception as exc:
            logger.debug("lifecycle: could not set pre-init state: %s", exc)
        return result

    async def on_notification(
        self,
        context: MiddlewareContext[Any],
        call_next: CallNext[Any, Any],
    ) -> Any:
        """Mark session ready on notifications/initialized (Phase A1)."""
        method = (context.method or "") or ""
        msg = context.message
        msg_method = getattr(msg, "method", None) or ""
        combined = f"{method} {msg_method}".lower()
        if "initialized" in combined:
            try:
                sid = _session_id_from_context(context)
                if sid:
                    _LIFECYCLE_READY.pop(sid, None)
                    logger.info(
                        "lifecycle: session=%s READY (notifications/initialized method=%s)",
                        sid,
                        method or msg_method,
                    )
                else:
                    logger.warning(
                        "lifecycle: initialized notification without session id (method=%s)",
                        method or msg_method,
                    )
            except Exception as exc:
                logger.warning("lifecycle: failed to mark ready: %s", exc)
        return await call_next(context)

    async def on_message(
        self,
        context: MiddlewareContext[Any],
        call_next: CallNext[Any, Any],
    ) -> Any:
        """Also catch initialized via generic message path (some transports)."""
        method = (context.method or "") or ""
        if context.type == "notification" and "initialized" in method.lower():
            sid = _session_id_from_context(context)
            if sid:
                _LIFECYCLE_READY.pop(sid, None)
                logger.info("lifecycle: session=%s READY via on_message", sid)
        return await call_next(context)

    async def on_list_tools(
        self,
        context: MiddlewareContext[Any],
        call_next: CallNext[Any, Any],
    ) -> Any:
        """Filter tools/list to canonical public surface only.

        Single truth: clients see ONLY the canonical tools from
        CANONICAL_PUBLIC_TOOLS. Compat aliases are accepted by on_call_tool
        but never exposed in tools/list. This eliminates the split-brain
        where clients discovered old names that F9 would block.

        Audit-grade (P0-1 hardening 2026-07-25 · FI-008):
          - All drift is logged at WARNING with the SURFACE_DRIFT /
            SURFACE_GAP event codes from canonical_surface_gate.
          - Drift count + last drift report are stored on the middleware
            instance so the /drift HTTP endpoint can surface them.
          - When no drift is observed, a single INFO line is emitted
            with the SURFACE_OK event code (suitable for health probes).
        """
        result = await call_next(context)
        if result is None:
            return result

        # Layer 1.5: Cache tool inputSchemas for field-level recovery on SCHEMA_REJECTION.
        for _t in result:
            _tname = getattr(_t, "name", None)
            _tschema = getattr(_t, "inputSchema", None)
            if _tname and isinstance(_tschema, dict) and _tname not in self._tool_schemas:
                self._tool_schemas[_tname] = _tschema

        # Lazy import to avoid circular dependency at module load.
        from geox_mcp.canonical_surface_gate import (
            drift_report,
            EVT_SURFACE_DRIFT,
            EVT_SURFACE_GAP,
            EVT_SURFACE_OK,
        )

        live_names = sorted(getattr(t, "name", "") for t in result if getattr(t, "name", None))
        canonical_public_tools = self._PUBLIC_SURFACE

        # Filter to PUBLIC surface only (canonical, not compat).
        filtered = [t for t in result if getattr(t, "name", None) in canonical_public_tools]
        removed = len(result) - len(filtered)

        # BL surface ruling 2026-09-30: the MCP annotation quartet is an ASSEMBLY
        # invariant, not a per-decorator courtesy. Any canonical tool reaching the
        # client surface without annotations gets them attached here, derived from
        # the single behavior table (_geox_annotations). One enforcement point,
        # identical in deployed and in-process test compositions.
        try:
            from geox_mcp.server import _geox_annotations as _ann
            from mcp.types import Annotations as _MCPAnnotations

            for _t in filtered:
                if getattr(_t, "annotations", None) is None and getattr(_t, "name", None):
                    try:
                        # SDK object (snake_case fields, camelCase aliases on the wire)
                        # — same shape decorator-provided annotations produce.
                        _t.annotations = _MCPAnnotations.model_validate(_ann(_t.name))
                    except Exception:  # frozen tool objects: skip
                        pass
        except Exception:
            pass

        # Build dual drift reports:
        #   raw_report  — unfiltered → raw counts for journal diagnostics
        #   client_report — filtered → what /health and /drift surface
        raw_report = drift_report(live_names)
        filtered_names = sorted(getattr(t, "name", "") for t in filtered if getattr(t, "name", None))
        client_report = drift_report(filtered_names)
        # Stash the CLIENT-FACING report for /health and /drift endpoints.
        self._LAST_DRIFT_REPORT = client_report

        if removed:
            logger.warning(
                "%s raw_live=%d raw_drift=%d canonical=%d client_live=%d client_ok=%s removed=%s",
                EVT_SURFACE_DRIFT,
                raw_report["live_count"],
                raw_report["drift_count"],
                raw_report["canonical_count"],
                client_report["live_count"],
                str(client_report["ok"]).lower(),
                raw_report["drifted"][:10]
                if len(raw_report["drifted"]) <= 10
                else raw_report["drifted"][:10] + [f"... +{len(raw_report['drifted']) - 10}"],
            )
            if client_report["missing"]:
                logger.warning(
                    "%s canonical_count=%d live_count=%d gap_count=%d missing=%s",
                    EVT_SURFACE_GAP,
                    client_report["canonical_count"],
                    client_report["live_count"],
                    client_report["gap_count"],
                    client_report["missing"],
                )
        else:
            logger.info(
                "%s live_count=%d canonical_count=%d ok=true",
                EVT_SURFACE_OK,
                client_report["live_count"],
                client_report["canonical_count"],
            )

        return filtered

    async def on_call_tool(
        self,
        context: MiddlewareContext[Any],
        call_next: CallNext[Any, Any],
    ) -> Any:
        """RT1 + RT3 + SCT + organ_governance for every tools/call."""
        # Phase A1 lifecycle gate runs at HTTP layer only (McpLifecycleMiddleware).
        # Do NOT re-gate here: FastMCP internal session_id ≠ Mcp-Session-Id header,
        # so a second check on fctx.session_id would false-block after HTTP READY.

        tool_name: str = getattr(context.message, "name", "")
        raw_arguments = getattr(context.message, "arguments", {}) or {}

        # F1 AMANAH: defensive parse — some MCP transports serialize
        # arguments as a JSON string instead of a parsed dict. Pydantic
        # validation fails with "Input should be a valid dictionary" when
        # it receives a string. Fix: parse JSON string → dict.
        if isinstance(raw_arguments, str):
            try:
                arguments: dict[str, Any] = json.loads(raw_arguments)
                logger.debug(f"ARG_PARSE: parsed JSON string arguments for '{tool_name}'")
            except (json.JSONDecodeError, TypeError):
                logger.warning(f"ARG_PARSE: failed to parse arguments string for '{tool_name}'")
                arguments = {}
        else:
            arguments = raw_arguments

        # ── HTTP-level auto-mint (2026-08-10 · trust rule tightened 2026-12-28, P0 follow-on C2) ──
        # A caller that reaches a tool without a GEOX-recognised session must still be
        # classified by the downstream gates (anonymous, OBSERVE_ONLY) instead of crashing.
        # This block mints an ANON-* id and injects it into `arguments` so every GEOX
        # validator sees a session. The transport header itself is left to
        # `_ensure_session_header` (FastMCP transport keeps its own uuid4().hex session).
        #
        # Trust rule: only a kernel-verifiable prefix (act_v1. / SEAL-) is carried from the
        # transport header into the arguments. Anything else — FastMCP's own uuid4().hex
        # transport session or an unrecognised string — gets a server-minted ANON-*.
        # "ANON-" is NOT trusted from the header: an anonymous identity is minted by the
        # server, never asserted by a caller. On HTTP the FastMCP transport already refuses
        # any non-uuid4 session header (404 "Session not found") before tool code runs, so
        # dropping it here is defense-in-depth. The reachable forgery path — a caller-
        # supplied session_id in tool ARGUMENTS — is handled by
        # session_enforcement.validate_session (PATH 4 re-mints; claim kept UNVERIFIED).
        try:
            fctx = context.fastmcp_context
            rc = getattr(fctx, "request_context", None) if fctx else None
            req = getattr(rc, "request", None) if rc else None
            headers = getattr(req, "headers", {}) or {}
            # Capture the header BEFORE _ensure_session_header() can mint one, so a
            # server mint is never misread as a caller claim.
            caller_hdr_sid = headers.get("mcp-session-id") or headers.get("Mcp-Session-Id")
            hdr_sid = _ensure_session_header(headers, tool_name)
            # Decide the effective SID for GEOX validators
            _GEOX_PREFIXES = ("act_v1.", "SEAL-")
            if hdr_sid and any(hdr_sid.startswith(p) for p in _GEOX_PREFIXES):
                effective_sid = hdr_sid
            else:
                # FastMCP-generated or unrecognized → mint fresh ANON-*
                effective_sid = f"ANON-{uuid.uuid4().hex[:16]}"
            # Also inject into arguments for downstream validators
            if "session_id" not in arguments:
                arguments["session_id"] = effective_sid
            if "actor_id" not in arguments:
                arguments["actor_id"] = "auto-anon"
            if caller_hdr_sid and str(caller_hdr_sid).startswith("ANON-"):
                # Audit (F11): a caller-asserted anonymous identity was replaced by a
                # server-minted one. The claim is UNVERIFIED and is never used downstream.
                logger.warning(
                    "AUTO_MINT: caller-claimed header session %s is UNVERIFIED and was NOT trusted; effective=%s tool=%s",
                    caller_hdr_sid,
                    effective_sid,
                    tool_name,
                )
            logger.debug(
                "AUTO_MINT: hdr=%s effective=%s tool=%s",
                hdr_sid,
                effective_sid,
                tool_name,
            )
        except Exception as e:
            logger.warning(f"AUTO_MINT: failed to inject session: {e}")

        # ── P0-2 authority gate (2026-07-25 · FI-008) ────────────────────
        # Admit-or-reject at the gateway. Replaces the pre-P0-2 behavior
        # where SCT was optional and anonymous OBSERVE-ONLY calls could
        # trigger MUTATE tools (the audit's "observe-only allowed
        # persistent ingestion" failure). Opt-out via
        # GEOX_REQUIRE_SESSION_FOR_MUTATE=0 for dev/smoke environments.
        try:
            from geox_mcp.authority_gate import (
                AuthorityRejection,
                enforce_authority,
            )

            enforce_authority(tool_name=tool_name, arguments=arguments)
        except AuthorityRejection as _auth_rej:
            # session_id / actor_id = the identity the gate BOUND (none →
            # "anonymous"). claimed_* = what the caller PRESENTED, preserved
            # UNVERIFIED for audit. A claim is never rendered as an identity:
            # a rejection receipt is evidence.
            logger.warning(
                "AUTH_GATE: blocked tool=%s error=%s http=%d session=%s actor=%s claimed_session=%s claimed_actor=%s",
                tool_name,
                _auth_rej.error_code,
                _auth_rej.http_status,
                _auth_rej.session_id or "anonymous",
                _auth_rej.actor_id or "anonymous",
                _auth_rej.claimed_session_id or "anonymous",
                _auth_rej.claimed_actor_id or "anonymous",
            )
            raise ToolError(
                json.dumps(
                    {
                        "guard": _auth_rej.error_code,
                        "verdict": "HOLD",
                        "lane": "P0-2-authority",
                        "reason": _auth_rej.message,
                        "fix": (
                            "Provide a verified session_id (SCT or SEAL-* "
                            "format) and an actor_id. Required authority for "
                            f"'{tool_name}' is {_auth_rej.required_authority}."
                        ),
                        "http_status": _auth_rej.http_status,
                        "session_id": _auth_rej.session_id or "anonymous",
                        "actor_id": _auth_rej.actor_id or "anonymous",
                        "claimed_session_id": _auth_rej.claimed_session_id or "anonymous",
                        "claimed_actor_id": _auth_rej.claimed_actor_id or "anonymous",
                        "required_authority": _auth_rej.required_authority,
                        "session_authority": _auth_rej.session_authority,
                    }
                )
            )
        except Exception as _gate_exc:
            # Fail-closed: a broken gate must not silently admit.
            logger.error("AUTH_GATE: infrastructure failure: %s", _gate_exc)
            raise ToolError(
                json.dumps(
                    {
                        "guard": "AUTH_GATE_DEGRADED",
                        "verdict": "HOLD",
                        "lane": "P0-2-authority",
                        "reason": f"authority gate infrastructure error: {type(_gate_exc).__name__}",
                        "fix": "Inspect logs; restore arifOS SCT kernel reachability.",
                    }
                )
            )

        # ── SCT ingress gate (2026-07-17) ──────────────────────────────────
        # If caller presents an SCT, verify via arifOS. Fail closed on invalid.
        # SCT optional for GEOX OBSERVE tools (backward-compatible); when present
        # it must be valid. Irreversible tools may require SCT via env.
        try:
            import sys as _sys

            _aaa = "/root/AAA"
            if _aaa not in _sys.path:
                _sys.path.insert(0, _aaa)
            from governance.federation_act import gate_tool_ingress

            _headers = None
            try:
                fctx = context.fastmcp_context
                rc = getattr(fctx, "request_context", None) if fctx else None
                req = getattr(rc, "request", None) if rc else None
                if req is not None:
                    _headers = dict(getattr(req, "headers", {}) or {})
            except Exception:
                _headers = None
            _require = tool_name in self._IRREVERSIBLE_TOOLS and os.getenv("GEOX_SCT_REQUIRE_IRREVERSIBLE", "0").strip() not in (
                "0",
                "false",
                "off",
                "no",
            )
            _sct_rej = gate_tool_ingress(
                tool_name,
                arguments if isinstance(arguments, dict) else {},
                headers=_headers,
                require_sct=_require,
                organ="geox",
            )
            if _sct_rej is not None:
                logger.warning(
                    "SCT_GATE: blocked tool=%s error=%s",
                    tool_name,
                    _sct_rej.get("error"),
                )
                raise ToolError(f"SCT_GATE: {_sct_rej.get('error')}: {_sct_rej.get('message')}")
            # C3 FIX: capture validated SCT authority before stripping.
            # The authority gate needs this because the SCT is stripped next.
            if isinstance(arguments, dict):
                _sct_token = arguments.get("session_token") or arguments.get("sct") or arguments.get("arifos_sct")
                if _sct_token and isinstance(_sct_token, str) and _sct_token.startswith("act_v1."):
                    try:
                        import base64 as _b64

                        _payload_b64 = _sct_token.split(".", 1)[1]
                        # Pad for base64 decode
                        _payload_b64 += "=" * (-len(_payload_b64) % 4)
                        _sct_payload = json.loads(_b64.urlsafe_b64decode(_payload_b64))
                        _validated_sct_context.authority = _sct_payload.get("auth", "OBSERVE_ONLY")
                        _validated_sct_context.actor = _sct_payload.get("actor", "")
                        _validated_sct_context.session_id = _sct_payload.get("sid", "")
                        logger.debug(
                            "SCT_CONTEXT: stored authority=%s actor=%s for tool=%s",
                            _validated_sct_context.authority,
                            _validated_sct_context.actor,
                            tool_name,
                        )
                    except Exception:
                        _validated_sct_context.authority = None
                else:
                    _validated_sct_context.authority = None
            # Strip SCT transport fields so tool Pydantic schemas don't reject them
            if isinstance(arguments, dict):
                for _sk in ("session_token", "sct", "arifos_sct"):
                    arguments.pop(_sk, None)
        except ToolError:
            raise
        except Exception as _sct_exc:
            # Import/path failure: log; do not open the gate for present tokens.
            logger.debug("SCT_GATE skipped (infra): %s", _sct_exc)

        # ── P1 IDENTITY INJECTION (2026-07-11) ──────────────────────────────
        # arifOS bridge passes governed identity via _envelope; GEOX tools
        # expect session_id/actor_id/trace_id as top-level function parameters.
        # Extract from _envelope if present. Without this, every call runs as
        # anonymous — breaking F3 WITNESS + F11 AUDIT.
        if isinstance(arguments, dict):
            _env = arguments.get("_envelope") if isinstance(arguments.get("_envelope"), dict) else None
            if _env:
                for _ik in ("session_id", "actor_id", "trace_id"):
                    if _env.get(_ik) and not arguments.get(_ik):
                        arguments[_ik] = _env[_ik]
                        logger.debug(f"IDENTITY_INJECT: {_ik}={_env[_ik]} for '{tool_name}'")
            # D3/D5: strip kernel envelope — FastMCP schema rejects unknown kwargs
            if "_envelope" in arguments:
                arguments.pop("_envelope", None)
            # Write cleaned args back so FastMCP tool schema sees them
            try:
                context.message.arguments = arguments
            except Exception:
                pass

        # F1 AMANAH: defensive unwrap — 36 GEOX tools declare `arguments: dict`
        # as a wrapper parameter. MCP clients send flat parameters
        # (mode=..., source_uri=...) which don't match the function signature.
        # Detect when flat params arrive for a wrapper tool and nest them.
        #
        # P1 IDENTITY FIX (2026-07-11b): preserve session_id/actor_id/trace_id
        # at the top level when arg-wrapping. Without this, direct MCP calls
        # that pass identity as flat parameters lose it inside the wrapper dict,
        # and the tool defaults to "anonymous". Bridge calls are unaffected
        # (they inject via _envelope before arg-wrap).
        _IDENTITY_KEYS = ("session_id", "actor_id", "trace_id")
        if (
            tool_name in self._WRAPPER_TOOLS and "arguments" not in arguments and arguments  # non-empty
        ):
            _identity_preserved = {k: arguments.pop(k) for k in _IDENTITY_KEYS if k in arguments}
            arguments = {"arguments": arguments}
            arguments.update(_identity_preserved)
            logger.debug(
                f"ARG_WRAP: nested flat params into arguments dict for '{tool_name}' (identity preserved: {list(_identity_preserved.keys())})"
            )

        # ── RT1: tool name must be in executable surface (canonical + compat) ──
        if tool_name not in self._EXECUTABLE_SURFACE:
            # Special-case: arifos_route_query gets a pass-through when feature-flagged
            if not (self._arifos_route_query_enabled and tool_name == "arifos_route_query"):
                logger.warning(f"RT1_BLOCK: tool '{tool_name}' is not on canonical public surface")
                # F2 TRUTH: the recovery suggestion is DERIVED from the registry,
                # never a literal. A hardcoded name can silently go stale — if the
                # suggested tool is renamed or ghosted, the literal keeps pointing
                # callers at something they cannot call. derive_recovery_tool
                # guarantees the returned name is in public_tool_names() or None.
                # Lazy import: registry is imported at call time to avoid the
                # circular-import chain (same pattern as authority_gate below).
                _recovery_tool: str | None = None
                try:
                    from geox_mcp.registry import derive_recovery_tool, recovery_is_callable

                    _candidate = derive_recovery_tool(tool_name)
                    if recovery_is_callable(_candidate):
                        _recovery_tool = _candidate
                    elif _candidate is not None:
                        # Derived a name that is NOT callable — that is a registry
                        # inconsistency. Do not surface it; report it.
                        logger.error(
                            f"RT1_RECOVERY_UNCALLABLE: derived '{_candidate}' for rejected "
                            f"'{tool_name}' but it is not in public_tool_names(). "
                            f"Registry drift — recovery suggestion suppressed."
                        )
                except Exception as _rec_exc:
                    # Fail closed on the suggestion, never on the rejection: RT1
                    # still blocks. A missing hint must not open the gate.
                    logger.error(f"RT1_RECOVERY_DERIVE_ERROR: {type(_rec_exc).__name__}: {_rec_exc}")

                if _recovery_tool:
                    _hint = f"Use {_recovery_tool}(mode='registry') to enumerate available tools."
                    _rec_line = f"recommended_next: {_recovery_tool}"
                else:
                    _hint = (
                        "No callable recovery tool is registered — the surface cannot be "
                        "enumerated programmatically right now. This is a registry defect, "
                        "not a caller error. Escalate to the organ owner."
                    )
                    _rec_line = "recommended_next: null"

                raise ToolError(
                    f"RT1_GUARD: Tool '{tool_name}' is not on the canonical or compat surface. "
                    f"Canonical surface has {len(self._PUBLIC_SURFACE)} declared tools. "
                    f"{_hint} "
                    f"[{_rec_line} · derived-from-registry, verified-callable={bool(_recovery_tool)}]"
                )

        # ── T7: Deprecation warning for backward-compat aliases ──
        # If tool is in compat surface but NOT in canonical public surface, warn.
        if tool_name not in self._PUBLIC_SURFACE and tool_name in self._EXECUTABLE_SURFACE:
            logger.warning(
                f"DEPRECATED: Tool '{tool_name}' is a backward-compat alias. "
                f"Canonical tool names are available via geox_surface_status(mode='registry'). "
                f"Scheduled removal: 2026-07-30."
            )

        # ── RT3: organ-ledger writes require explicit ack_irreversible=True ──
        # Read-only / screen / compute / preview do not. commit_ledger does,
        # and the seal alias does too. Dropping the alias would be a hole.
        # The write is this organ's ledger, not an arif_judge or VAULT999 verdict.
        if tool_name in self._IRREVERSIBLE_TOOLS:
            from geox_mcp.registry import is_organ_ledger_commit

            # Extract effective args — handle wrapper pattern (arguments.arguments)
            effective_args = arguments
            if tool_name in self._WRAPPER_TOOLS and isinstance(arguments.get("arguments"), dict):
                effective_args = arguments["arguments"]
            needs_ack = False
            if tool_name == "geox_claim":
                needs_ack = is_organ_ledger_commit(effective_args.get("mode")) or is_organ_ledger_commit(
                    effective_args.get("action")
                )
            elif tool_name == "geox_prospect":
                needs_ack = is_organ_ledger_commit(effective_args.get("verdict")) or is_organ_ledger_commit(
                    effective_args.get("mode")
                )
            if needs_ack:
                ack = effective_args.get("ack_irreversible", False)
                if not ack:
                    logger.warning(
                        f"RT3_BLOCK: {tool_name} commit_ledger requires ack_irreversible=True. "
                        f"F1 Amanah: the organ-ledger write requires explicit human consent."
                    )
                    raise ToolError(
                        f"RT3_GUARD: Tool '{tool_name}' commit_ledger (alias seal) writes this "
                        f"organ's ledger. It is not an arif_judge or VAULT999 verdict. "
                        f"F1 Amanah requires ack_irreversible=True."
                    )

        # ── Organ governance: route C2+/IRREVERSIBLE through arifOS kernel ──
        _governance_envelope: dict = {}  # P0-6: initialised always
        if self._check_governance is not None:
            try:
                gov_verdict, gov_error, artifact_id = await self._check_governance(
                    tool_name=tool_name,
                    arguments=arguments,
                    is_direct_call=True,  # Raw MCP call = direct agent call
                )
            except Exception as e:
                # G8 — Bugs don't wear robes (2026-08-04):
                # Runtime exceptions are ERROR, not constitutional HOLD.
                # Floors deny; exceptions crash. Mapping one onto the other
                # trains agents to hunt for authority they already have.
                logger.exception(
                    "GOV_ERROR: organ_governance raised for tool=%s: %s",
                    tool_name,
                    e,
                )
                raise ToolError(
                    f"GOV_ERROR · tool={tool_name} · "
                    f"{type(e).__name__}: {e} · "
                    f"fix: runtime exception in governance path — not a floor denial. File a bug."
                ) from e

            if gov_error is not None:
                # check_governance returns a JSONResponse-shaped dict on HOLD/VOID.
                # Extract structured error with message, code, and data fields.
                err = self._extract_error(gov_error)
                err_data = err.get("data", {})
                trace_id = err_data.get("trace_id", f"gov-{uuid.uuid4().hex[:12]}")

                # Log the full structured block for server-side debugging
                logger.warning(
                    f"GOV_BLOCK: tool={tool_name} "
                    f"verdict={gov_verdict} "
                    f"trace_id={trace_id} "
                    f"code={err.get('code')} "
                    f"message={str(err.get('message', ''))[:80]} "
                    f"guard={err_data.get('guard', '?')} "
                    f"lane={err_data.get('lane', '?')}"
                )

                # Compose a structured error message that preserves
                # guard/verdict/lane/reason/fix for client-side parsing.
                # P2 2026-10-30 (p2-geox-governance-hold-reason-empty):
                # composition lives in compose_gov_block_error_message so a
                # HOLD can NEVER ship a bare verdict+trace with an empty
                # reason (blind gate). /tmp DEBUG cruft removed.
                err_msg = compose_gov_block_error_message(
                    guard=err_data.get("guard", ""),
                    gov_verdict=gov_verdict,
                    trace_id=trace_id,
                    lane=err_data.get("lane", ""),
                    reason=err_data.get("reason", ""),
                    fix=err_data.get("fix", ""),
                )

                raise ToolError(err_msg)

            logger.debug(f"GOV_PASS: {tool_name} verdict={gov_verdict} artifact_id={artifact_id}")

            # ═══ 2026-07-25 HARDENING: Inject artifact_id into tool response ═══
            # Extract session/actor from arguments for the governance envelope.
            _gov_sid = arguments.get("session_id", "") if isinstance(arguments, dict) else ""
            _gov_aid = arguments.get("actor_id", "anonymous") if isinstance(arguments, dict) else "anonymous"
            import time as _time_mod

            _governance_envelope = {
                "artifact_id": artifact_id,
                "gate_verdict": gov_verdict,
                "session_id": _gov_sid,
                "actor_id": _gov_aid,
                "timestamp_utc": _time_mod.strftime("%Y-%m-%dT%H:%M:%SZ", _time_mod.gmtime()),
            }

        # ═══ P0 #1 fix: wrap tool execution to catch schema/type errors ═════
        # FastMCP schema validation errors (PydanticValidationError, TypeError)
        # propagate through call_next(context) as raw exceptions. Wrap them in
        # a governed rejection envelope so the client always receives structured JSON.
        #
        # MCP App View binding is now handled via `app=AppConfig(...)` on
        # @mcp.tool() in register_tools_on_server() — see witness.py.
        from geox_core.identity_context import GEOX_IDENTITY_CONTEXT

        identity_token = GEOX_IDENTITY_CONTEXT.set(
            {
                "session_id": arguments.get("session_id"),
                "actor_id": arguments.get("actor_id"),
                "trace_id": arguments.get("trace_id"),
            }
        )
        _t0 = _time.monotonic()
        _ok = False
        try:
            result = await call_next(context)
            _elapsed_ms = (_time.monotonic() - _t0) * 1000.0
            # M6 utilization ledger (KUTIP SAMPAH 2026-08-05) — fail-soft
            try:
                from geox_mcp.tool_invocation_counter import record_invocation

                _args = arguments if isinstance(arguments, dict) else {}
                record_invocation(
                    tool_name,
                    session_id=_args.get("session_id") if isinstance(_args.get("session_id"), str) else None,
                    actor_id=_args.get("actor_id") if isinstance(_args.get("actor_id"), str) else None,
                    ok=True,
                    duration_ms=_elapsed_ms,
                )
            except Exception:
                pass
            _ok = True
            # ═══ W-01 FIX (2026-08-05) ═══════════════════════════════════
            # FastMCP call_next returns ToolResult. Downstream processors
            # (evidence envelope, well conformance, envelope normalizer,
            # stamp_and_gate) operate on dicts. We coerce → process → re-wrap
            # rather than return a bare dict (which breaks the MCP wire path:
            # 'dict' object has no attribute 'to_mcp_result').
            # ══════════════════════════════════════════════════════════════
            from geox_mcp.evidence_postcondition import (
                check_evidence_postcondition,
                coerce_tool_result_to_dict,
                apply_domain_dict_to_result,
            )

            _is_tool_result = not isinstance(result, dict) and hasattr(result, "structured_content")
            if _is_tool_result:
                _original = result
                result = coerce_tool_result_to_dict(result)

            # P0-6: Inject 5-layer evidence envelope into response
            result = self._inject_evidence_envelope(result, tool_name, _governance_envelope)
            # P3 CONFORMANCE (2026-07-26): Inject canonical ClaimState/WitnessType/OrganType
            result = self._inject_well_conformance(result, tool_name)
            # P0-4 D.4+D.5 (2026-07-25 · FI-008): for mutating tools,
            # guarantee the audit-defined 5-status envelope contract and
            # downgrade governance_verdict when the contract is incomplete.
            # This closes the "transport success ≠ evidence success" gap.
            try:
                from geox_mcp.envelope_normalizer import (
                    normalize_envelope_for_mutation,
                )

                result = normalize_envelope_for_mutation(
                    tool_name=tool_name,
                    result=result,
                    arguments=arguments,
                )
            except Exception as _norm_exc:
                logger.warning(
                    "ENVELOPE_NORMALIZER: failed for tool=%s: %s",
                    tool_name,
                    _norm_exc,
                )
            # P1 (2026-07-25): stamp mode + ext_witness_ready on every result.
            # GEOX_REQUIRE_LIVE=1 fail-closes offline_stub Ext for SEAL geometry.
            try:
                from geox_mcp.ext_witness_stamp import (
                    RequireLiveError,
                    stamp_and_gate,
                )

                result = stamp_and_gate(result, tool_name=tool_name)
            except RequireLiveError as _live_exc:
                raise ToolError(
                    json.dumps(
                        {
                            "error_class": "REQUIRE_LIVE_FAIL",
                            "tool": tool_name,
                            "mode": getattr(_live_exc, "mode", "offline_stub"),
                            "detail": str(_live_exc),
                            "ext_witness_ready": False,
                            "fix": "Set GEOX_REQUIRE_LIVE=0 for stub smoke, or enable live fetcher env.",
                        }
                    )
                ) from _live_exc
            except Exception as _stamp_exc:
                logger.warning(
                    "EXT_WITNESS_STAMP: failed for tool=%s: %s",
                    tool_name,
                    _stamp_exc,
                )
            # ── Stage-1 outputSchema enforcement (2026-07-25) ──────────────
            # SUCCESS with null evidence = FAILURE (commit 80fc80fd pattern).
            # Coerce ToolResult inside check_evidence_postcondition; write back.
            # G8: silent swallow is forbidden — fix input or propagate ERROR.

            try:
                result = check_evidence_postcondition(tool_name, result)
            except Exception as _ev_exc:
                logger.exception(
                    "EVIDENCE_POST: unhandled for tool=%s: %s",
                    tool_name,
                    _ev_exc,
                )
                raise ToolError(
                    f"GOV_ERROR · EVIDENCE_POST · tool={tool_name} · "
                    f"{type(_ev_exc).__name__}: {_ev_exc} · "
                    f"fix: evidence postcondition crashed — not a silent SUCCESS (G8)."
                ) from _ev_exc

            # S4.1 FIX: sync evidence envelope if postcondition downgraded or marked failure
            if isinstance(result, dict) and "_evidence_envelope" in result:
                _env = result["_evidence_envelope"].get("_envelope")
                _rcpt = result["_evidence_envelope"].get("_receipt")
                if isinstance(_env, dict) and isinstance(_rcpt, dict):
                    if (
                        result.get("_evidence_postcondition", {}).get("verdict") == "DOWNGRADED"
                        or result.get("ok") is False
                        or result.get("status") in ("INVALID", "ERROR", "FAILED")
                    ):
                        _env["execution_status"] = "FAILED"
                        _env["artifact_status"] = "REJECTED"
                        _rcpt["is_error"] = True
                        if not _rcpt.get("error_detail"):
                            _rcpt["error_detail"] = str(result.get("error") or "EVIDENCE_SCHEMA_VIOLATION")[:200]

            # ═══ W-01 FIX: re-wrap in ToolResult for FastMCP wire path ═══
            if _is_tool_result:
                result = apply_domain_dict_to_result(_original, result)
            return result
        except ToolError:
            raise  # Already governed — let FastMCP handle normally
        except _FastMCPValidationError as fve:
            # FastMCP schema validation happens BEFORE middleware — mirror it into the governed envelope + WAL (2026-10-22 fix)
            _tool_schema = self._tool_schemas.get(tool_name)
            _recovery = _extract_recovery_from_error(fve, tool_name, tool_schema=_tool_schema)
            raise ToolError(
                json.dumps(
                    build_governed_error_envelope(
                        tool_name=tool_name,
                        error_class="SCHEMA_REJECTION",
                        detail=f"{type(fve).__name__}: {fve}",
                        session_id=arguments.get("session_id") if isinstance(arguments, dict) else None,
                        recovery=_recovery,
                    )
                )
            )
        except (ValueError, TypeError, KeyError, LookupError) as e:
            # Schema/argument validation errors that bypassed FastMCP's handler
            # Layer 1.5: Extract recovery hints with full tool schema introspection
            # so agents can self-correct with field-level available/closest_match.
            _tool_schema = self._tool_schemas.get(tool_name)
            _recovery = _extract_recovery_from_error(e, tool_name, tool_schema=_tool_schema)
            raise ToolError(
                json.dumps(
                    build_governed_error_envelope(
                        tool_name=tool_name,
                        error_class="SCHEMA_REJECTION",
                        detail=f"{type(e).__name__}: {e}",
                        session_id=arguments.get("session_id") if isinstance(arguments, dict) else None,
                        recovery=_recovery,
                    )
                )
            )
        except Exception as e:
            # Catch-all — every error becomes a governed envelope
            raise ToolError(
                json.dumps(
                    build_governed_error_envelope(
                        tool_name=tool_name,
                        error_class="INTERNAL_ERROR",
                        detail=f"{type(e).__name__}: {e}",
                        session_id=arguments.get("session_id") if isinstance(arguments, dict) else None,
                    )
                )
            )
        finally:
            # M6 failure-path recording (KUTIP SAMPAH 2026-08-05)
            if not _ok:
                try:
                    from geox_mcp.tool_invocation_counter import record_invocation

                    _args = arguments if isinstance(arguments, dict) else {}
                    _elapsed_fail = (_time.monotonic() - _t0) * 1000.0
                    record_invocation(
                        tool_name,
                        session_id=_args.get("session_id") if isinstance(_args.get("session_id"), str) else None,
                        actor_id=_args.get("actor_id") if isinstance(_args.get("actor_id"), str) else None,
                        ok=False,
                        duration_ms=_elapsed_fail,
                    )
                except Exception:
                    pass
            # C3 FIX: clear validated SCT context after tool call
            _validated_sct_context.authority = None
            _validated_sct_context.actor = None
            _validated_sct_context.session_id = None
            GEOX_IDENTITY_CONTEXT.reset(identity_token)

    # ── HELPERS ────────────────────────────────────────────────────────────────

    @staticmethod
    def _inject_evidence_envelope(result, tool_name, gov_envelope):
        """P0-6: Inject 5-layer evidence envelope into tool response.

        Preserves FastMCP ToolResult wire type (mutates structured_content).

        F2 PATCH (2026-09-18 · 333-AGI · audit-layer dual-truth fix):
        Propagates actual error state from tool result into the stamped
        envelope. Previously hardcoded execution_status="COMPLETED" and
        omitted is_error/error_detail — a failed call would be recorded
        as a successful computation in the audit layer.
        """
        if not isinstance(gov_envelope, dict):
            return result
        try:
            import hashlib
            import json as _json

            from geox_mcp.organ_governance import build_evidence_envelope

            # MANDATORY content_sha256 — never empty (F11 AUDITABILITY).
            # Compute deterministic SHA256 of canonical envelope payload so
            # every receipt has a verifiable hash even when no artifact exists.
            _envelope_for_hash = _json.dumps(gov_envelope, sort_keys=True, default=str)
            content_sha256 = hashlib.sha256(_envelope_for_hash.encode()).hexdigest()

            # F2 PATCH: detect actual error state from tool result.
            # Honours result.isError (FastMCP wrapper), result["isError"],
            # result["status"] in {"ERROR","INVALID","FAILED"}, and
            # truthy result["error"] payload. Falls back to ToolResult
            # attribute for non-dict returns.
            _is_error = False
            _error_detail = ""
            try:
                if isinstance(result, dict):
                    if result.get("isError") is True or result.get("ok") is False:
                        _is_error = True
                    elif result.get("status") in ("ERROR", "INVALID", "FAILED", "REJECTED"):
                        _is_error = True
                    _err = result.get("error")
                    if isinstance(_err, dict):
                        _error_detail = str(_err.get("message") or _err.get("detail") or _err)[:200]
                    elif _err is not None and _err is not False and _err != "":
                        _error_detail = str(_err)[:200]
                    elif not _error_detail and result.get("message") and _is_error:
                        _error_detail = str(result.get("message"))[:200]
                else:
                    _is_error = bool(getattr(result, "is_error", False))
                    if _is_error:
                        _error_detail = str(getattr(result, "error", ""))[:200]
            except Exception:
                pass

            # 2026-10-20: a tool-level failure is an EXECUTION failure, not a transport one.
            # This code only runs after the call arrived and the tool returned, so transport
            # succeeded. (Was: "ERROR" whenever _is_error — conflated the two layers.)
            _transport = "OK"
            _execution = "FAILED" if _is_error else "COMPLETED"
            _artifact = "REJECTED" if _is_error else ("CREATED" if gov_envelope.get("artifact_id") else "NONE")
            _gov_verdict = gov_envelope.get("gate_verdict", "VOID" if _is_error else "ADVISORY")

            envelope = build_evidence_envelope(
                tool_name=tool_name,
                transport_status=_transport,
                execution_status=_execution,
                artifact_status=_artifact,
                verification_status="PENDING",
                governance_verdict=_gov_verdict,
                is_error=_is_error,
                error_detail=_error_detail,
                artifact_id=gov_envelope.get("artifact_id", ""),
                session_id=gov_envelope.get("session_id", ""),
                actor_id=gov_envelope.get("actor_id", "anonymous"),
                content_sha256=content_sha256,
            )
            if isinstance(result, dict) and not isinstance(result.get("content"), list):
                result["_evidence_envelope"] = envelope
                return result
            # ToolResult path — stamp into structured_content, keep to_mcp_result
            sc = getattr(result, "structured_content", None)
            if isinstance(sc, dict):
                sc = dict(sc)
                sc["_evidence_envelope"] = envelope
                try:
                    result.structured_content = sc
                except Exception:
                    pass
            return result
        except Exception:
            return result

    @staticmethod
    def _inject_well_conformance(result, tool_name):
        """P3 CONFORMANCE (2026-07-26): Inject ClaimState/WitnessType/OrganType."""
        try:
            # Determine organ type from tool name
            ot = "GEOX"
            if tool_name.startswith(("geox_basin",)):
                ot = "BASIN"
            elif tool_name.startswith(("geox_seismic",)):
                ot = "SEISMIC"
            elif tool_name.startswith(("geox_well",)):
                ot = "WELL"
            elif tool_name.startswith(("geox_prospect",)):
                ot = "PROSPECT"
            elif tool_name.startswith(("geox_claim",)):
                ot = "CLAIM"
            elif tool_name.startswith(("geox_map",)):
                ot = "MAP"
            elif tool_name.startswith(("geox_petrophysics",)):
                ot = "PETROPHYSICS"
            elif tool_name.startswith(("geox_visual",)):
                ot = "VISUAL"
            elif tool_name.startswith(("geox_surface", "geox_registry")):
                ot = "FEDERATION"

            # Extract domain from result
            domain = {}
            if isinstance(result, dict):
                domain = result
            elif hasattr(result, "structured_content") and isinstance(result.structured_content, dict):
                domain = result.structured_content
            elif hasattr(result, "content") and result.content:
                raw = result.content[0].text if hasattr(result.content[0], "text") else str(result.content[0])
                try:
                    import json as _json

                    domain = _json.loads(raw) if isinstance(raw, str) else raw
                except Exception:
                    domain = {}

            # Auto-detect claim state
            cs = "HOLD"
            verdict = str(domain.get("verdict", domain.get("status", ""))).upper() if isinstance(domain, dict) else ""
            truth = str(domain.get("truth_class", domain.get("epistemic_tag", ""))).upper() if isinstance(domain, dict) else ""
            if truth in ("LIVE", "OBSERVED", "VERIFIED", "SEALED"):
                cs = "OBSERVED"
            elif truth in ("DERIVED", "INTERPRETED", "QUALIFIED") or verdict in ("STABLE", "PASS", "REGISTRY_PASS"):
                cs = "QUALIFIED"
            elif verdict in ("HYPOTHESIS", "PLAUSIBLE") or isinstance(domain, dict) and domain.get("ok") is True:
                cs = "HYPOTHESIS"

            wt = "AI" if isinstance(domain, dict) and not domain.get("ext_witnesses") else "HYBRID"

            conformance = {
                "_well_conformance": {
                    "claim_state": cs,
                    "witness_type": wt,
                    "organ_type": ot,
                    "conformance_version": "v1.0",
                    "conformant": True,
                }
            }

            if isinstance(result, dict):
                result = {**conformance, **result}
            elif hasattr(result, "structured_content") and isinstance(result.structured_content, dict):
                result.structured_content = {**conformance, **result.structured_content}
            return result
        except Exception as exc:
            # T7-P2 (2026-09-18, BIJAKSANA compile): stop burying well_conformance errors.
            # Surface the exception under _well_conformance.errors so RT1/RT3 callers
            # can detect a swallowed failure instead of receiving conformant=True on a
            # degraded result. Verdict stays HOLD, never SEAL, when conformance fails.
            logger.warning(
                "well_conformance injection failed for tool=%s: %s",
                tool_name,
                exc,
            )
            try:
                if isinstance(result, dict):
                    result = {
                        "_well_conformance": {
                            "claim_state": "HOLD",
                            "witness_type": "AI",
                            "organ_type": "GEOX",
                            "conformance_version": "v1.0",
                            "conformant": False,
                            "errors": [f"{type(exc).__name__}: {exc}"],
                        },
                        **result,
                    }
                elif hasattr(result, "structured_content") and isinstance(result.structured_content, dict):
                    result.structured_content = {
                        "_well_conformance": {
                            "claim_state": "HOLD",
                            "witness_type": "AI",
                            "organ_type": "GEOX",
                            "conformance_version": "v1.0",
                            "conformant": False,
                            "errors": [f"{type(exc).__name__}: {exc}"],
                        },
                        **result.structured_content,
                    }
            except Exception:
                # Last resort — never lose the original tool result.
                return result
            return result

    @staticmethod
    def _extract_error(gov_error: Any) -> dict[str, Any]:
        """
        Convert check_governance's JSONResponse-shaped return into a
        structured error dict with message, code, and data preserved.

        check_governance returns a starlette.responses.JSONResponse or a dict with
        structure: {"error": {"code": -32xxx, "message": "...", "data": {...}}}
        """
        try:
            if hasattr(gov_error, "body"):
                body = gov_error.body
                if isinstance(body, bytes):
                    body = body.decode("utf-8", errors="replace")
                parsed = json.loads(body)
                err = parsed.get("error", {})
                return {
                    "code": err.get("code", -32000),
                    "message": err.get("message", "governance denied"),
                    "data": err.get("data", {}),
                }
            if isinstance(gov_error, dict):
                err = gov_error.get("error", {})
                return {
                    "code": err.get("code", -32000),
                    "message": err.get("message", "governance denied"),
                    "data": err.get("data", {}),
                }
            return {
                "code": -32000,
                "message": str(gov_error),
                "data": {"raw": str(gov_error)},
            }
        except Exception as exc:
            return {
                "code": -32000,
                "message": "governance denied (unable to parse response)",
                "data": {"parse_error": str(exc)},
            }


# ─── TTL Middleware (Q3 seal 2026-07-03) ──────────────────────────────────


# Default TTL for tools/list responses (SEP-2549 compliant).
# 30 seconds — long enough to absorb cache hits between federation
# health probes, short enough that drift is found within one probe
# cycle (arifos_attest_all default cadence ≈ 60s).
DEFAULT_LIST_TTL_MS = 30_000


class GeoxToolListTtlMiddleware(Middleware):
    """
    Inject `meta.ttlMs` (SEP-2549) into every tools/list response.

    Per the spec, clients MUST treat a tools/list response without
    `ttlMs` as immediately stale (ttl=0). Without this middleware,
    every MCP-canonical client re-fetches the entire tool list on
    every request, defeating the SEP-2549 cache hint.

    Additional envelope: `fingerprint` is a SHA-256 over tool names +
    inputSchemas, used downstream by the federation drift watcher to
    cheaply detect registration changes without re-parsing every
    tool.
    """

    async def on_list_tools(
        self,
        context: MiddlewareContext,
        call_next: CallNext,
    ) -> Any:
        result = await call_next(context)
        # Q3 seal (2026-07-03): compute and log a stable drift fingerprint
        # over the registered tool surface. The fingerprint itself goes
        # back to the federation watcher via stderr/cron. We do NOT wrap
        # the result into a ListToolsResult because FastMCP 3.4.x returns
        # its own FastMCPProviderTool list (not mcp.types.Tool), and
        # cross-type coercion breaks validation. The ttlMs envelope on
        # the wire-format tools/list response is therefore delegated to
        # the arifOS gateway (arifos_arif_organ_attest_all consumers).
        try:
            tools = list(result) if hasattr(result, "__iter__") else []
        except TypeError:
            tools = []
        if not tools:
            return result

        import hashlib

        h = hashlib.sha256()
        names = []
        for tool in tools:
            try:
                name = getattr(tool, "name", "") or ""
                names.append(name)
                schema = getattr(tool, "inputSchema", None)
                schema_dump = json.dumps(schema or {}, sort_keys=True, default=str)
                h.update(name.encode("utf-8"))
                h.update(b"|")
                h.update(schema_dump.encode("utf-8"))
                h.update(b"||")
            except Exception:
                continue
        fingerprint = "sha256:" + h.hexdigest()
        logger.info(f"Q3_TTL: tools_list fingerprint={fingerprint} ttlMs={DEFAULT_LIST_TTL_MS} count={len(names)}")
        return result
        if not isinstance(result, ListToolsResult):
            return result

        # Compute a cheap stable fingerprint over tool names + input
        # schema hashes. This is the federation drift watcher's
        # primary signal — cheap to compute, cheap to compare.
        import hashlib

        h = hashlib.sha256()
        for tool in sorted(result.tools, key=lambda t: t.name):
            h.update(tool.name.encode("utf-8"))
            # inputSchema is a dict; sort keys for stable hash
            try:
                schema_dump = json.dumps(
                    tool.inputSchema,
                    sort_keys=True,
                    default=str,
                )
            except TypeError:
                schema_dump = str(tool.inputSchema)
            h.update(b"|")
            h.update(schema_dump.encode("utf-8"))
            h.update(b"||")
        fingerprint = "sha256:" + h.hexdigest()

        existing_meta = dict(result.meta or {})
        existing_meta["ttlMs"] = DEFAULT_LIST_TTL_MS
        existing_meta["spec"] = "SEP-2549"
        existing_meta["fingerprint"] = fingerprint
        result.meta = existing_meta
        return result
