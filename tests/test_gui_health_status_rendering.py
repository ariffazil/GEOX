"""GUI ``/health`` rendering — organ ``status`` is primary, kernel verdict is a separate field.

Why this test exists
--------------------
``/health`` ALWAYS answers HTTP 200 (``health_handler`` in ``src/geox_mcp/server.py`` has no
5xx path), so ``response.ok`` carries no organ-state information. ``status`` (organ) and
``kernel_verdict`` (kernel posture) are derived INDEPENDENTLY in
``src/geox_mcp/health_probe.py::probe_health_fields``; a body such as
``{"status": "degraded", "kernel_verdict": "SEAL"}`` is real — the registry / static-liveness /
unwitnessed / dependency degradations do not consult the verdict. A page that keys its colour on
the verdict, or on ``response.ok`` alone, paints a degraded service green.

Both pages embed a pure renderer: ``renderHealth`` in ``static/index.html`` and
``renderAgentsHealth`` in ``static/agents.html``. The node-backed tests below extract each
function byte-for-byte from the shipped page and execute it, so the assertion runs against the
real code rather than a Python re-implementation. They are SKIPPED (never failed) where ``node``
is absent; the static-markup tests run everywhere.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "static" / "index.html"
AGENTS = ROOT / "static" / "agents.html"
NODE = shutil.which("node")

needs_node = pytest.mark.skipif(NODE is None, reason="node not available: GUI renderer asserts execute the shipped JS under node")


def _extract_function(path: Path, name: str) -> str:
    """Return the exact source of ``function <name>(…) { … }`` as written in ``path``."""
    src = path.read_text(encoding="utf-8")
    m = re.search(r"^([ \t]*)function " + re.escape(name) + r"\(", src, re.M)
    assert m, f"{name}() not found in {path.name}"
    closing = "\n" + m.group(1) + "}\n"
    end = src.index(closing, m.start()) + len(closing)
    return src[m.start() : end]


def _render_under_node(fn_src: str, fn_name: str, cases: list, tmp_path: Path) -> list:
    program = tmp_path / "render.js"
    program.write_text(
        fn_src
        + "\nconst cases = "
        + json.dumps(cases)
        + ";\n"
        + "process.stdout.write(JSON.stringify(cases.map((c) => "
        + fn_name
        + "(c))));\n",
        encoding="utf-8",
    )
    proc = subprocess.run([NODE, str(program)], cwd=str(tmp_path), capture_output=True, text=True, timeout=30, check=False)
    assert proc.returncode == 0, f"node exited {proc.returncode}\n{proc.stderr}"
    return json.loads(proc.stdout)


# ── static/index.html ──────────────────────────────────────────────────────────────────────

INDEX_CASES = [
    # (/health body, expected tone on chip + #k-status, expected #k-status text)
    pytest.param(
        {"status": "degraded", "kernel_verdict": "SEAL", "registry_state": "FAIL", "cause": "REGISTRY", "version": "1.2.3"},
        "warn",
        "DEGRADED",
        id="degraded-under-SEAL",
    ),
    pytest.param(
        {"status": "degraded", "kernel_verdict": "UNKNOWN", "cause": "STATIC_LIVENESS"},
        "warn",
        "DEGRADED",
        id="degraded-under-UNKNOWN",
    ),
    pytest.param(
        {"status": "degraded", "kernel_verdict": "HOLD", "cause": "DEPENDENCY"}, "warn", "DEGRADED", id="degraded-under-HOLD"
    ),
    pytest.param({"status": "healthy", "kernel_verdict": "HOLD"}, "hold", "HEALTHY", id="healthy-under-HOLD"),
    pytest.param({"status": "healthy", "kernel_verdict": "SEAL"}, "ok", "HEALTHY", id="healthy-under-SEAL"),
    pytest.param({"status": "healthy"}, "ok", "HEALTHY", id="healthy-no-verdict"),
    pytest.param({}, "bad", "UNKNOWN", id="missing-status-fails-closed"),
]


@needs_node
@pytest.mark.parametrize("body,tone,k_text", INDEX_CASES)
def test_index_renderer_tone_follows_service_status(tmp_path, body, tone, k_text):
    out = _render_under_node(_extract_function(INDEX, "renderHealth"), "renderHealth", [body], tmp_path)[0]
    assert out["kText"] == k_text, out
    assert out["kClass"] == ("v" if tone == "ok" else "v " + tone), out
    assert out["chipClass"].split()[-1] == tone, out
    st = str(body.get("status", "unknown")).upper()
    kv = str(body.get("kernel_verdict", "")).upper()
    green_expected = st == "HEALTHY" and kv != "HOLD"
    assert ("ok" in out["chipClass"].split()) is green_expected, out


@needs_node
def test_index_renderer_reports_both_fields_separately(tmp_path):
    body = {
        "status": "degraded",
        "kernel_verdict": "SEAL",
        "registry_state": "FAIL",
        "cause": "REGISTRY",
        "version": "1.2.3",
        "kernel_floors_failing": ["F6"],
        "kernel_floors_unmeasured": [],
    }
    out = _render_under_node(_extract_function(INDEX, "renderHealth"), "renderHealth", [body], tmp_path)[0]
    assert out["chipText"] == "Status: DEGRADED · Kernel: SEAL", out
    assert out["kSub"].startswith("Kernel: SEAL · Registry: FAIL · Version: 1.2.3"), out
    assert "failing: [F6]" in out["kSub"] and "unmeasured: []" in out["kSub"], out
    assert "Transport" not in out["kSub"], "organ `status` must not be relabelled as a transport field"


def test_index_initial_chip_is_not_green_before_health_resolves():
    src = INDEX.read_text(encoding="utf-8")
    m = re.search(r'<span class="([^"]*)" id="hdr-status">', src)
    assert m, "hdr-status chip missing"
    assert "ok" not in m.group(1).split(), f"pre-fetch chip must not claim green: {m.group(1)!r}"
    assert "Transport: " not in src, "organ `status` must not be relabelled as a transport field"


def test_index_css_defines_every_tone_the_renderer_can_emit():
    css = INDEX.read_text(encoding="utf-8")
    for tone in ("ok", "hold", "warn", "bad"):
        assert re.search(r"\.chip\." + tone + r"\b", css), f".chip.{tone} missing"
    # `ok` is the bare base state (the renderer emits class "v", no modifier), so it needs the base
    # `.v` rule rather than a `#k-status.ok` modifier; every non-ok tone needs an explicit modifier.
    assert re.search(r"\.v\s*[,{]", css), "base .v rule missing (ok tone renders as bare 'v')"
    for tone in ("hold", "warn", "bad"):
        assert re.search(r"#k-status\." + tone + r"\b", css), f"#k-status.{tone} missing"


# ── static/agents.html ─────────────────────────────────────────────────────────────────────

AGENTS_CASES = [
    # (/health body, expected card class, expected card text)
    pytest.param(
        {"status": "degraded", "kernel_verdict": "SEAL", "cause": "REGISTRY", "canonical_tools": 29},
        "degraded",
        "DEGRADED · REGISTRY · Kernel: SEAL · 29 tools",
        id="degraded-under-SEAL",
    ),
    pytest.param(
        {"status": "degraded", "cause": "STATIC_LIVENESS", "tools": 29},
        "degraded",
        "DEGRADED · STATIC_LIVENESS · 29 tools",
        id="degraded-no-verdict",
    ),
    pytest.param(
        {"status": "degraded", "kernel_verdict": "HOLD", "cause": "DEPENDENCY", "tools": 29},
        "degraded",
        "DEGRADED · DEPENDENCY · Kernel: HOLD · 29 tools",
        id="degraded-under-HOLD",
    ),
    pytest.param(
        {"status": "healthy", "kernel_verdict": "HOLD", "canonical_tools": 29, "kernel_floors_unmeasured": ["F6"]},
        "hold",
        "HOLD · 29 tools · unmeasured F6",
        id="healthy-under-HOLD",
    ),
    pytest.param(
        {"status": "healthy", "kernel_verdict": "SEAL", "canonical_tools": 29},
        "online",
        "ONLINE · 29 tools",
        id="healthy-under-SEAL",
    ),
    pytest.param({}, "degraded", "DEGRADED · UNKNOWN · — tools", id="missing-status-fails-closed"),
]


@needs_node
@pytest.mark.parametrize("body,cls,text", AGENTS_CASES)
def test_agents_renderer_never_green_when_degraded(tmp_path, body, cls, text):
    out = _render_under_node(_extract_function(AGENTS, "renderAgentsHealth"), "renderAgentsHealth", [body], tmp_path)[0]
    assert out["cls"] == cls, out
    assert out["text"] == text, out
    healthy = str(body.get("status", "")).upper() == "HEALTHY"
    green_expected = healthy and str(body.get("kernel_verdict", "")).upper() != "HOLD"
    assert (out["cls"] == "online") is green_expected, out
    if not healthy:
        assert "ONLINE" not in out["text"], out
        assert " live" not in out["live"], out
        assert out["bg"] == "var(--amber-earth)" and out["glow"] == "none", out


def test_agents_r_ok_branch_delegates_to_the_renderer():
    src = AGENTS.read_text(encoding="utf-8")
    assert re.search(r"if \(r\.ok\) \{\s*const j = await r\.json\(\);\s*const v = renderAgentsHealth\(j\);", src), (
        "the r.ok branch must route through renderAgentsHealth(): /health is always HTTP 200"
    )


def test_agents_css_and_per_poll_reset_cover_the_degraded_state():
    src = AGENTS.read_text(encoding="utf-8")
    assert ".health-card.degraded .dot" in src, "degraded dot styling missing"
    reset = re.search(r"card\.classList\.remove\(([^)]*)\)", src)
    assert reset and '"degraded"' in reset.group(1), "per-poll reset must clear the degraded class"
