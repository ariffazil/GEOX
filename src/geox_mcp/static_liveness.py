"""Static liveness probe — catches undefined-name defects an import smoke cannot.

FAILURE CLASS (2026-12-01): ``geox_claim`` raised ``NameError: name 'os' is not
defined`` in production for 20 days while ``geox_surface_status`` reported
``healthy``. The module imported cleanly, the registry enumerated 29/29 tools,
and the smoke test passed — because importing a module never executes a
function body. The body only ran on a real call.

This probe runs ``ruff check --select F821`` (undefined name = guaranteed
``NameError`` when that line executes) over the package and keeps only errors
that can actually execute:

  * annotation-only names in a file with ``from __future__ import annotations``
    are never evaluated at runtime → ignored;
  * statements after an unconditional top-level ``return``/``raise`` in the
    same function body are unreachable → ignored.

Everything left is a live defect. This module REPORTs; it never fixes, judges
or seals. Authority: 555_COMPUTE_ONLY.

CLI (used by the deploy gate):

    python -m geox_mcp.static_liveness     # exit 1 if any LIVE error exists
"""

from __future__ import annotations

import ast
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

_PKG_DIR = Path(__file__).resolve().parent
_CACHE: dict[str, Any] = {"at": 0.0, "value": None}
_TTL_SECONDS = 300.0


def _now() -> str:
    return _dt.datetime.now(_dt.UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _find_ruff() -> str | None:
    env = os.environ.get("GEOX_RUFF_BIN")
    if env and Path(env).exists():
        return env
    return shutil.which("ruff")


def _has_future_annotations(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            if any(alias.name == "annotations" for alias in node.names):
                return True
    return False


def _terminates(stmt: ast.stmt) -> bool:
    """Conservative: True only if this statement always exits (return/raise)."""
    if isinstance(stmt, (ast.Return, ast.Raise)):
        return True
    if isinstance(stmt, ast.With):  # async-with is ast.AsyncWith, handled below
        return _sequence_terminates(stmt.body)
    if isinstance(stmt, ast.AsyncWith):
        return _sequence_terminates(stmt.body)
    if isinstance(stmt, ast.If):
        return _sequence_terminates(stmt.body) and _sequence_terminates(stmt.orelse)
    if isinstance(stmt, ast.Try):
        handlers = stmt.handlers or []
        return _sequence_terminates(stmt.body) and all(_sequence_terminates(h.body) for h in handlers)
    return False


def _sequence_terminates(body: list[ast.stmt]) -> bool:
    return any(_terminates(s) for s in body)


def _function_spans(tree: ast.Module) -> list[dict[str, Any]]:
    """Every function/method with its header end and first guaranteed exit."""
    spans: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = [s for s in node.body if not isinstance(s, ast.Expr) or not isinstance(s.value, ast.Constant)]
        body_start = body[0].lineno if body else (node.end_lineno or node.lineno) + 1
        dead_from: int | None = None
        for stmt in body:
            if _terminates(stmt):
                dead_from = stmt.end_lineno or stmt.lineno
                break
        spans.append(
            {
                "name": node.name,
                "start": node.lineno,
                "end": node.end_lineno or node.lineno,
                "body_start": body_start,
                "dead_from": dead_from,
            }
        )
    return spans


def _classify(err: dict[str, Any], spans: list[dict[str, Any]], future_annotations: bool) -> str:
    row = int(err["location"]["row"])
    enclosing = [s for s in spans if s["start"] <= row <= s["end"]]
    if not enclosing:
        return "live"  # module-level or decorator: evaluated on import/call
    fn = max(enclosing, key=lambda s: s["start"])  # innermost
    if future_annotations and row < fn["body_start"]:
        return "annotation_only"  # never evaluated at runtime
    if fn["dead_from"] is not None and row >= fn["dead_from"]:
        return "unreachable"  # after an unconditional return/raise
    return "live"


def static_liveness(paths: list[str] | None = None, *, refresh: bool = False) -> dict[str, Any]:
    """Return PASS / FAIL / UNKNOWN plus the errors that can actually execute."""
    if not refresh and _CACHE["value"] is not None:
        age = _dt.datetime.now(_dt.UTC).timestamp() - float(_CACHE["at"])
        if age < _TTL_SECONDS:
            return dict(_CACHE["value"])

    result: dict[str, Any] = {
        "state": "UNKNOWN",
        "source": "ruff F821 + ast reachability",
        "checked_at_utc": _now(),
        "errors_total": None,
        "errors_live": None,
        "live": [],
        "note": "",
    }

    ruff = _find_ruff()
    if ruff is None:
        result["note"] = "ruff not found — static liveness UNWITNESSED (not green)"
        return result

    target = paths or [str(_PKG_DIR)]
    try:
        proc = subprocess.run(
            [ruff, "check", "--no-cache", "--select", "F821", "--output-format", "json", *target],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as exc:  # fail closed — never green on a broken probe
        result["note"] = f"ruff probe failed ({type(exc).__name__}: {exc}) — UNWITNESSED"
        return result

    try:
        errors = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        result["note"] = "ruff returned unparseable JSON — UNWITNESSED"
        return result

    ast_cache: dict[str, tuple[list[dict[str, Any]], bool]] = {}
    live: list[dict[str, Any]] = []
    for err in errors:
        filename = err["filename"]
        try:
            if filename not in ast_cache:
                tree = ast.parse(Path(filename).read_text(encoding="utf-8"))
                ast_cache[filename] = (_function_spans(tree), _has_future_annotations(tree))
            spans, future_annotations = ast_cache[filename]
            kind = _classify(err, spans, future_annotations)
        except Exception:
            kind = "live"  # unreadable/unparseable → do not excuse it
        if kind == "live":
            live.append(
                {
                    "file": str(Path(filename).relative_to(_PKG_DIR.parent.parent))
                    if str(filename).startswith(str(_PKG_DIR.parent.parent))
                    else filename,
                    "line": err["location"]["row"],
                    "column": err["location"]["column"],
                    "name": err.get("message", ""),
                }
            )

    result.update(
        {
            "state": "PASS" if not live else "FAIL",
            "errors_total": len(errors),
            "errors_live": len(live),
            "live": live,
            "note": (
                "no undefined name can execute"
                if not live
                else f"{len(live)} undefined name(s) can execute at call time — guaranteed NameError"
            ),
        }
    )
    _CACHE["at"] = _dt.datetime.now(_dt.UTC).timestamp()
    _CACHE["value"] = dict(result)
    return result


def main() -> int:
    report = static_liveness(refresh=True)
    print(json.dumps(report, indent=2))
    return 1 if report["state"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
