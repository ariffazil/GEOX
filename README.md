<!-- SOT-MANIFEST
owner: Muhammad Arif bin Fazil (F13 SOVEREIGN)
federation_release: v2026.11.04
last_verified: 2026-11-25T14:00:00Z
organ: GEOX
role: Earth — physics_grounded_earth_intelligence
public_mcp: https://geox.arif-fazil.com/mcp
federation_topology: "1 of 12 Public MCP Doors in the arifOS federation (Earth). arifFlow is the box-only metabolism engine."
canonical_tools_expected: 29
observed_tools_live: 29 public · 40 internal · 91 runtime + 2 backward-compat
  (live import log 2026-11-25: "29 public + 40 internal = 91 runtime"; SACRED_SURFACE
  has 91 entries). Public count is the discovery surface; 91 is the runtime total.
  Do not conflate the two scopes.
mcp_tools_live: dynamic_from_tools_list
truth_rule: live :8081/health + tools/list beat any static count in prose
-->

<p align="center">
  <img src="docs/assets/geox-hero.png" alt="GEOX — subsurface uncertainty in, physics-grounded labelled evidence out, governed handoff to the judge (compute only)" width="100%">
</p>

# GEOX

### Evidence before verdict.

**GEOX is a physics-grounded earth intelligence organ.** It turns subsurface data — seismic, well logs, basin models, rock images — into labelled, falsifiable geological evidence and hands it to the federation's judge. It never seals anything itself.

[What works](#what-works-today) · [30-second proof](#30-second-proof) · [What GEOX does](#what-geox-does) · [Connect](#connect-an-mcp-client) · [Current verified state](#current-verified-state) · [Known gaps](#evidence--gaps) · [Security](#license--security)

| Earth team | Agent / A2A | Developer | Institution / auditor | Researcher |
|---|---|---|---|---|
| A specialist that keeps uncertainty labelled — competing hypotheses with falsifiers, never "the" answer | MCP evidence tools only: no publish, no field control, no silent escalation | Clone → `uv sync` → local organ on port 18081; every surface generated from one registry | A bounded subsurface organ: physics in, evidence out, provenance-scanned data packs, [gaps published](#evidence--gaps) | Deep time, paleobiology (PBDB), basin packs — every claim labelled `OBS`/`DER`/`INT`/`SPEC`/`UNKNOWN` |

**Declared** [![License: BSL-1.1](https://img.shields.io/badge/license-BSL--1.1-blue?style=flat-square)](./LICENSE) [![GEOX-29 Canonical Tools](https://img.shields.io/badge/GEOX-29_Canonical_Tools-0b7285?style=flat-square)](#current-verified-state) [![Authority: COMPUTE_ONLY](https://img.shields.io/badge/authority-555__COMPUTE__ONLY-6b7280?style=flat-square)](#what-geox-does)

**Checked by machines** [![surface drift](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/surface-drift-gate.yml?branch=main&label=surface%20drift&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/surface-drift-gate.yml) [![CI](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/geox-ci.yml?branch=main&label=CI&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/geox-ci.yml) [![agentic CI](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/agentic-ci.yml?branch=main&label=agentic%20CI&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/agentic-ci.yml) [![domain CI](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/domain-ci.yml?branch=main&label=domain%20CI&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/domain-ci.yml) [![governance gate](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/governance-gate.yml?branch=main&label=governance%20gate&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/governance-gate.yml) [![boundary ratchet](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/09-boundary-ratchet.yml?branch=main&label=boundary%20ratchet&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/09-boundary-ratchet.yml) [![uv lock](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/ci-uv-lock-invariant.yml?branch=main&label=uv%20lock&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/ci-uv-lock-invariant.yml) [![scorecards](https://img.shields.io/github/actions/workflow/status/ariffazil/GEOX/scorecards.yml?branch=main&label=scorecards&style=flat-square)](https://github.com/ariffazil/GEOX/actions/workflows/scorecards.yml) [![Public health](https://img.shields.io/website?url=https%3A%2F%2Fgeox.arif-fazil.com%2Fhealth&label=public%20health&style=flat-square)](https://geox.arif-fazil.com/health)

**Repository activity** [![Issues](https://img.shields.io/github/issues/ariffazil/GEOX?style=flat-square)](https://github.com/ariffazil/GEOX/issues) [![Pull requests](https://img.shields.io/github/issues-pr/ariffazil/GEOX?style=flat-square)](https://github.com/ariffazil/GEOX/pulls) [![Last commit](https://img.shields.io/github/last-commit/ariffazil/GEOX/main?style=flat-square)](https://github.com/ariffazil/GEOX/commits/main) [![Commits per month](https://img.shields.io/github/commit-activity/m/ariffazil/GEOX?style=flat-square)](https://github.com/ariffazil/GEOX/commits/main)

<sub>Declared badges state a licence, a design limit, or a count that CI checks against the registry; they are not live measurements. The rest are read live from GitHub or the public health endpoint. The licence badge is static because GitHub does not recognise BSL-1.1. Red and grey stay visible on purpose.</sub>

## In 30 seconds

| | |
|---|---|
| **The problem** | Subsurface data is uncertain, and a confident single answer hides that. |
| **What GEOX does** | Turns seismic, well, basin and rock-image data into labelled evidence with competing hypotheses and stated ways to be wrong. |
| **Who decides** | arifOS judges and the human decides. GEOX computes; it never approves a drilling or capital decision. |
| **Try it** | Point an MCP client at `https://geox.arif-fazil.com/mcp` (evidence tools only, no mutation). |
| **What is not proven yet** | Maturity is prototype: no external users and one public benchmark dataset. See [What is not yet proven](#what-is-not-yet-proven). |

<!-- Badge note: the GEOX-NN Canonical Tools badge is GENERATED from registry.py and CI-gated by surface-drift-gate.yml — do not hand-edit its count. -->

> **Maturity: prototype.** 0 external users · 0 paying customers · 1 public benchmark
> dataset (Volve). The value today is the physics gate and the labelling discipline, not
> adoption. Roadmap and honest scorecard: [FUTURE.md](./FUTURE.md).
>
> **It computes. It does not adjudicate. It does not seal.**
> Authority ceiling `555_COMPUTE_ONLY` · domain law: natural law (geology, geophysics, physics, stratigraphy) · [BSL-1.1](#license--security) (evaluation use free; production needs a license).

---

## Where GEOX sits in the loop

The federation loop is: human purpose, [arifOS](https://github.com/ariffazil/arifOS#how-the-federation-works) judges, [A-FORGE](https://github.com/ariffazil/A-FORGE#the-loop-with-arifos) executes, then [FRAME](https://github.com/ariffazil/FRAME#where-frame-sits-in-the-loop) and [CHRON](https://chron.arif-fazil.com/) check what happened. GEOX supplies the earth evidence that goes into the proposal before arifOS judges it. It does not execute and it does not close the loop itself.

Observed on the host, 2026-12-13 (`/health`): status `degraded`, cause `DEPENDENCY`. The registry check passes; the degradation comes from the kernel it depends on, which reported `degraded` with verdict `HOLD` at the same time. GEOX is not the failing part.

## What works today

- **A golden benchmark, not a smoke test.** [`tests/test_golden_volve.py`](./tests/test_golden_volve.py)
  scores GEOX against the published Volve answer key (Sodir STOIIP 18.70 ×10⁶ Sm³,
  recoverable 10.17, PVT STAT550B Pb 235.5 bar / Bo 1.388) with functional cases, an explicit
  `UNMEASURED` set, a conflict register, and negative tests. A missing statistical dependency
  now fails loud (`SAF_UNAVAILABLE:DEPENDENCY_MISSING`) instead of silently skipping five
  analyses. Audited externally; see [FUTURE.md](./FUTURE.md).
- **Seismic interpretation bundles with physics gates.** Every bundle carries ≥3 rival stratigraphic hypotheses with explicit falsifiers; `preferred_hypothesis` is always `null` — GEOX qualifies candidates, arifOS seals ([contracts/tools.yaml](./contracts/tools.yaml)).
- **Petrophysics behind QC.** LAS ingest → depth/physical-range QC → Vsh, porosity, Sw, net-pay. Logs that fail physical range checks are refused, not interpreted.
- **Earth Witness v1 — image evidence (`geox_observe`).** Rock / core / outcrop / fossil / seismic-display image → governed `EarthObservationPacket`: competing hypotheses **with their falsifiers**, and `INPUT_REQUIRED` when diagnostics (scale, acid test, polarity) are missing — never a guess. EarthBench 7/7, forbidden-claim rate 0 ([report](./reports/earth_witness/04_earthbench.md)).
- **Surface honesty is gated, not hoped.** CI regenerates every published surface from `registry.py` and compares on each push ([surface-drift-gate.yml](./.github/workflows/surface-drift-gate.yml)); the live organ's `/drift` measured canonical == live at the probe below.
- **Refusals are real outputs.** Oversized map bboxes, Macrostrat 500s, and empty basin envelopes come back as refusals — empty `ok: true` is not permitted.
- **Deterministic Evidence-to-Decision Chain (`geox_core.evidence_chain`).** Schema-governed evidence objects (`schemas/earth/evidence_chain.schema.json`) with spatial CRS, vertical datum, and explicit $\pm \sigma$ uncertainty envelopes. Performs mathematical model discrimination and kill tests (PASS/FAIL/INDETERMINATE) with tri-witness hash ledger (`ARTIFACT_IDENTITY`, `EXECUTION_WITNESS`, `SCIENTIFIC_WARRANT`). Known-answer tested against North Borneo Moho constraint (Sidek et al. 2016; Madon 2025).

## What is not yet proven

- **No external user has ever run GEOX on their own data.** No paying customer, no
  independent case study. Until that happens the market value is zero, regardless of code.
- **No real seismic cube is held inside the system.** Interpretation paths are exercised on
  synthetic or fixture data; structure in our own reports is built from well picks only.
- **Provenance was mislabelled until 2026-11-24.** A supplied `Rw` was tagged `DEFAULT`
  because provenance inspected an alias rather than the effective value. Fixed, with
  `defaults_applied[]` now explicit. Assume older outputs under-report which parameters
  were actually supplied.
- External security evaluation — none published ([SECURITY.md](./SECURITY.md)).
- Earth Witness chat is local-only; public exposure is a pending Class-B decision.
- Five public tools belong to no capability pack — callable but undiscoverable ([gap row](#evidence--gaps)).
- GitHub may still serve dangling pre-rewrite commit SHAs from the 2026-10-08 history purge (follow-up open).
- Whether `geox_temporal` production analytics belong to WEALTH or GEOX — a held federation-policy decision.
- **The physical-reality graph is a contract, not a capability.** `EarthGraph` (`src/geox/egs/models/entities.py`) is instantiated at startup and has never been mutated: the runtime log reads `EGS state initialized: graph v1, claims=0, provenance_chains=0` at every start, and the tools that would fill it are not registered (`server.py` has `# register_egs_tools(mcp)` commented out). Census: 111 typed nodes, 92 edges, **0** binding an entity to another entity. See `scripts/earth_graph_census.py` and the [Physical Reality Graph contract](./docs/PHYSICAL-REALITY-GRAPH-CONTRACT.md).
- **The federation edges are transport-proven, not semantics-proven.** arifOS probes 11 declared edges (both GEOX directions included) and reports `reachable 11/11, semantically_proven 0/11` — the hop carries traffic but session/actor/trace/receipt propagation is not yet demonstrated to GEOX. See `scripts/federation_conformance.py`.
- **MCP protocol era.** The kernel's epoch is `2026-07-28`; a client asking GEOX for that era is answered `2025-11-25` because the installed `fastmcp` is 3.4.7 (eras ≤ 2025-06-18) while `pyproject.toml` pins `fastmcp[apps,tasks]==4.1.4`, which does carry the era. The pin is right; the venv is stale. The fix is a venv sync inside the deploy — no source change.
- **arifOS's own MCP dispatch is degraded** (12–19 s per `/mcp` tools/call while its plain `/health` answers in 8 ms; event-loop lag up to 17 s, 503s, "No response returned"). That is arifOS's to repair. GEOX's side is contained: the constitutional probe now runs under one total wall-clock budget (`ARIFOS_TOTAL_BUDGET_S`, default 3 s) and answers HOLD/UNKNOWN instead of inheriting the delay. See `scripts/kernel_latency_probe.py`.

Every row, with evidence and why it is held: [Evidence & gaps](#evidence--gaps). We publish what passed, what failed, and what remains unknown — we do not claim maturity beyond our evidence.

---

## 30-second proof

One read-only command against the public organ (verified live 2026-10-16; exact transcript = the block below):

```bash
curl -s https://geox.arif-fazil.com/health | python3 -m json.tool | head -n 12
```

```json
{
    "status": "healthy",
    "kernel_verdict": "HOLD",
    "service": "geox-unified",
    "version": "v2026.10.03",
    "federation_schema_version": "2.0.0",
    "profile": "full",
    "identity": {
        "algorithm": "sha256",
        "value": "geox-70d84f7d",
        "git_version": "geox-70d84f7d",
        "verified": true,
```

What this proves: the organ answers on the **public wire** (`status`), it identifies itself against its own git version (`identity.verified`), and its constitutional posture is `kernel_verdict: HOLD` — GEOX issues signals, judgment belongs to arifOS. Full dev transcript: [docs/QUICKSTART.md](./docs/QUICKSTART.md).

---

## What GEOX does

Five jobs, one rule: **uncertainty labelled at every step**.

| Job | What happens | Tools |
|---|---|---|
| **Seismic evidence** | SEG-Y ingest → native traces → impedance / AVO physics → structural interpretation behind physics gates, ≥3 rival hypotheses (Chamberlin). Raster display extracts stay quarantined as `DISPLAY_DERIVED_PROXY` — never fed to AVO or well-ties without a calibration witness. | `geox_seismic_ingest` · `geox_extract_native_trace` · `geox_seismic_compute` · `geox_seismic_interpret` · `geox_contrast_metabolize` · `geox_extract_display_proxy` · `geox_calibration_register_witness` · `geox_register_native_source` · `geox_list_registered_sources` |
| **Wells & petrophysics** | LAS ingest → QC (depth monotonicity, physical ranges) → Vsh · porosity · Sw · net-pay. QC before interpretation, always. | `geox_well_ingest` · `geox_well_qc` · `geox_well` · `geox_petrophysics` |
| **Basin & deep time** | Macrostrat / ICS context, backstripping, thermal maturity, paleobiology (PBDB), GLOF hazard cascade — "no data" is returned as "no data", never as a fabricated column. | `geox_basin` · `geox_source` · `geox_deep_time` · `geox_paleobiodb_query` · `geox_glof` · `geox_model` · `geox_geomechanics` |
| **Prospect & production math** | Volumetrics, POS, EVOI, decline/RRR as **DER/SPEC advisory ranges with uncertainty** — never booked resources (booking is a WEALTH + human institution act). | `geox_prospect` · `geox_temporal` · `geox_spatial` · `geox_map` |
| **Claims & image evidence** | Claim lifecycle (create → challenge → falsify) and governed image observation: hypotheses + falsifiers + demanded human tests. | `geox_claim` · `geox_observe` · `geox_surface_status` |

Machine surface: [`tools.json`](./tools.json) · per-tool authority: [`contracts/tools.yaml`](./contracts/tools.yaml) · full name inventory: `tools_sot.yaml` — all generated from `registry.py`.

---

## Connect an MCP client

**Endpoint (authenticated):** `https://geox.arif-fazil.com/mcp` — Caddy enforces `P3_AUTH_LITE`: full connectors do OAuth 2.1 + DPoP; simple connectors (Claude.ai, ChatGPT, Cloudflare Workers) send a pre-registered `X-MCP-Client-Id` validated against `oauth/static_clients.yaml`. There is no anonymous `tools/list`. Loopback `127.0.0.1:8081` is unauthenticated on the host only.

```json
{
  "mcpServers": {
    "geox": {
      "url": "https://geox.arif-fazil.com/mcp",
      "headers": { "X-MCP-Client-Id": "<your-registered-client-id>" }
    }
  }
}
```

Every response is an evidence envelope — competing hypotheses **with falsifiers**, explicit `INPUT_REQUIRED` instead of a guess, provenance on every step (real `geox_observe` run, abbreviated):

```json
"hypotheses": [
  { "label": "Limestone (Micrite)", "confidence": 0.72,
    "falsifiers": ["no effervescence with dilute HCl"] },
  { "label": "Dolostone", "confidence": 0.65,
    "falsifiers": ["effervescence on cold unpowdered rock"] }
],
"epistemic": { "claim_tag": "INTERPRET", "state": "INPUT_REQUIRED", "verdict": "PARTIAL",
  "provenance": [ { "step": "geox_observe_intake", "hash": "…" } ] }
```

---

## Current verified state

**Observed at: 2026-10-16T08:49:38Z** · method: `curl -s http://127.0.0.1:8081/health` (runtime self-measurement; the same endpoint is served publicly at `https://geox.arif-fazil.com/health` — probed separately at 08:57Z, same values).

- Organ `geox-unified` reported **healthy**; identity `sha256:geox-70d84f7d` **verified** against its own `git_version`.
- Authority ceiling measured on the wire: `555_COMPUTE_ONLY` — the runtime agrees with its constitution.
- Surface drift `ok: true` (canonical == live, drift 0) — measured via `:8081/drift` at the same probe.
- Probe freshness: `fresh` (age 0 s at probe time).
- `kernel_verdict: HOLD` at probe time — GEOX signals, arifOS adjudicates; GEOX adjudicates nothing itself.

<!-- GEOX:GENERATED:STATUS:START -->
<!-- GENERATED by scripts/generate_readme_status.py — 2026-12-31T01:39Z. Probe beats this snapshot; regenerate rather than hand-edit. -->

- Canonical surface: **29** tools (`registry.py::CANONICAL_PUBLIC_TOOLS` — gate-enforced SOT)
- Live organ (`:8081/drift`): canonical **29** · live **29** · drift **0** · gap **0** · ok **true**
- Runtime commit: `geox-5b0da063e` · source HEAD `f849f4dd` (`kimi-kvm4/readme-state-20261231`) · `main` at `bef6802e` — runtime commit not on the current source lineage — verify deploy lineage before trusting source↔runtime claims
- Discovery profiles: default **15** · specialist **21** · research **22** (pack policy, not the gate)
- Internal (hidden, executable in-process): **40** names — `registry.py::INTERNAL_TOOLS`, never on `tools/list`
- Surface attestation: `ok=True` · public_count 29 == target 29 (31-target phantom retired 2026-10-03, commit 78604549)
- Generated surfaces in sync: **run `scripts/generate_all_surfaces.py --check`** (CI-gated; this block is not one of them)
<!-- GEOX:GENERATED:STATUS:END -->

Dynamic state is generated by probe. If this section conflicts with the live endpoint, the endpoint wins.

---

## How it works

```
   seismic · wells · basins · outcrops · images     (raw earth data)
                        │
                        ▼
   ┌────────────────────────────────────────────┐
   │  GEOX compute · 555_COMPUTE_ONLY            │
   │  OBS → DER → INT → SPEC → UNKNOWN           │  physics gates · ≥3 rival
   │  uncertainty labelled at every step         │  hypotheses · falsifiers
   └───────────────────────┬────────────────────┘
                           │ evidence envelope (MCP)
                           ▼
        arifOS judges (SEAL/HOLD/VOID) → A-FORGE executes → VAULT999 receipt
```

### Epistemic labels

Every artifact carries one — confusing speculation with observation is how dry holes and fake seals are born:

| `OBS` | `DER` | `INT` | `SPEC` | `UNKNOWN` |
|---|---|---|---|---|
| observed from data | derived via known physics | interpreted | hypothesis awaiting falsification | no data — GEOX says so instead of guessing |

Cross-system mapping to the federation's `primary_artifact` keys: [pre-doctrine archive](./docs/archive/README-2026-10-16-pre-doctrine.md#epistemic-labels).

### Physics limits GEOX will not pretend away

Non-uniqueness (returns the candidate set with falsifiers, never "the" answer) · resolution/tuning (thin beds below tuning are invisible, not absent) · time ≠ depth (unconverted depth claims refused) · fluid ambiguity (amplitude ≠ hydrocarbon — enforced in code) · equifinality (different processes, identical geology — GEOX names which could produce the observation) · sparse wells (between wells is DER/SPEC, never OBS) · erased time at unconformities (absence of record is not evidence of absence). Full table: [pre-doctrine archive](./docs/archive/README-2026-10-16-pre-doctrine.md#what-geox-refuses-and-what-it-cannot-know). A reply claiming to overcome any of these has failed the constitution.

### Boundaries

No publish to federation databases · no field control (no actuator surfaces) · no authority above `555_COMPUTE_ONLY` · no silent escalation — every call carries provenance. **Writes, precisely:** two tools mutate *local* state only — `geox_well_ingest(overwrite=true)` writes the local ingest workspace, and `geox_claim(mode='commit_ledger')` records an organ-local claim-ledger transition (`mode='seal'` remains a gated alias). Bookkeeping, not an `arif_judge` or VAULT999 verdict. Full write policy: [pre-doctrine archive](./docs/archive/README-2026-10-16-pre-doctrine.md#authority-floor).

### Images & multimodal

**Image ≠ Specimen ≠ Measurement ≠ Earth.** A photo records surface reflectance and display transforms — never the subsurface entity. `geox_observe` returns evidence only; hypotheses need field tests or petrophysics to survive; the local verdict ceiling is `QUALIFIED_CANDIDATE`. Design canon: `contracts/IMAGE_METABOLIZER_DESIGN.md` §10.

---

## Evidence & gaps

Known, held, not papered over.

| Gap | State | Why it is held |
|---|---|---|
| Internal well-evaluation data once committed (Kinabalu pack, 2026-10-01) | **PURGED 2026-10-08 (F13 sovereign decision)** — values removed from tree and git history; wells de-identified (DW-A, INB-1..n); synthesis retained | Residual: GitHub may serve dangling pre-rewrite commit SHAs until a support-side cache purge — **follow-up open**; originals + identity ledger in a private VPS store outside all repos |
| 5 witness-spine tools | In pack `earth_witness`, profile `earth_witness` | Operator-gated. Not in default, specialist, or research. Unlisted there by design |
| `/health.arifos_deployment_drift` | arifOS tree only | Renamed 2026-11-11. `/health.geox_source_drift` compares `/opt/geox` HEAD with that repo's origin/main |
| Runtime vs source currency | See the generated runtime-commit line above | Operational, not a code defect — redeploy from `main` closes it |
| `geox_temporal` (decline/RRR) vs WEALTH ownership | HELD decision | Which organ owns production-analytics is a federation-policy call, not a code fix |
| `capability_registry.yaml` prose drift (stale profile counts in comments) | Observed 2026-10-08 | Read by no Python; trivial fix living next to canonical logic |
| Pre-existing full-suite test failures | Baseline 12 (2026-10-01); targeted battery **55/55 green** (surface gates, RT1, Earth Witness, fastmcp, live parity, EarthBench, chat) | Full-suite count is CI's job, not this README's |

*(Resolved 2026-10-03: the 31-target phantom count retired, `surface_attestation()` returns `ok=True`; the `09-boundary-ratchet.yml` conflict-marker breakage fixed. Full defect history: [pre-doctrine archive](./docs/archive/README-2026-10-16-pre-doctrine.md#open-defects-known-held-not-papered-over).)*

### Data provenance & confidentiality

| Pack | Provenance | Status |
|---|---|---|
| Macrostrat · PBDB · ICS charts | Public APIs | CC / public domain |
| Malay Basin · NW Borneo · Sabah · Dangerous Grounds families | Public literature + enterprise synthesis relay; internal references de-referenced 2026-10-08 | ⚠ scan-flagged relay signatures — review before external use |
| Kinabalu Basin | Internal well-evaluation values **purged 2026-10-08 (F13)**; synthesis and reasoning retained | Originals + identity ledger: private store outside all repos |
| Earth Witness fixtures / EarthBench | Synthetic (deterministic mock) | Clean — zero confidential data |

Full file-by-file scan: [`reports/readme_harden/2026-10-03_confidentiality_scan.md`](./reports/readme_harden/2026-10-03_confidentiality_scan.md). **Read it before relying on any basin pack for external work.**

---

## Development

```bash
git clone https://github.com/ariffazil/GEOX.git
cd GEOX && uv sync
uv run python -m geox_mcp.server --host 127.0.0.1 --port 18081   # dev port; 8081 is the production organ
curl -s http://127.0.0.1:18081/health
uv run python scripts/generate_all_surfaces.py --check          # CI-equivalent; exit 0 = in sync
PYTHONPATH=src pytest tests/ -q --tb=short
```

**Add a tool →** `src/geox_mcp/registry.py` first; `scripts/generate_all_surfaces.py` regenerates every published surface (`tools.json`, `tools_sot.yaml`, `llms.txt`, `contracts/tools.yaml`, plus this README's generated tool-count badge). Hand-editing a generated surface is how a repository comes to disagree with itself while every file still looks authoritative. `registry.py::CANONICAL_PUBLIC_TOOLS` is the only truth about the tool surface.

**Status block →** `PYTHONPATH=src python3 scripts/generate_readme_status.py` (needs the organ reachable). **Redeploy** (procedure, verification, rollback): [DEPLOYMENT.md](./DEPLOYMENT.md) — verification is two checks, `/drift` *and* runtime commit vs intended source commit. **RT1 recovery** suggestions are derived from the registry at call time, never hardcoded (`tests/test_rt1_recovery_derivation.py`). Changelog: [CHANGELOG.md](./CHANGELOG.md).

### Operational gates

| Gate | Workflow |
|---|---|
| Published surfaces match `registry.py` | [surface-drift-gate.yml](./.github/workflows/surface-drift-gate.yml) |
| Test CI | [geox-ci.yml](./.github/workflows/geox-ci.yml) |
| Federation governance gate | [governance-gate.yml](./.github/workflows/governance-gate.yml) |
| Boundary ratchet | [09-boundary-ratchet.yml](./.github/workflows/09-boundary-ratchet.yml) |
| OpenSSF Scorecards | [scorecards.yml](./.github/workflows/scorecards.yml) |
| Repo hygiene (weekly) | [repo-hygiene-weekly.yml](./.github/workflows/repo-hygiene-weekly.yml) |

### Machine-readable surfaces

`llms.txt` · [`tools.json`](./tools.json) · `tools_sot.yaml` · [`AGENTS.md`](./AGENTS.md) · `.well-known/agent-card.json` (A2A card) — generated from `registry.py`, CI-gated on the round-trip.

### Runnable instruments (read-only, no restart, no mutation)

| Script | Answers | Live finding 2026-11-12 |
|---|---|---|
| `scripts/earth_graph_census.py` | What does the physical reality graph actually hold? | 111 nodes · 92 edges · **0** entity bindings · 9/87 claims carry a falsifier · 0 registered native sources |
| `scripts/federation_conformance.py` | Is GEOX federated under the kernel and AAA, and on which MCP era? | AAA **FUSED** (`geox`, active, trustGrade B) · arifOS kernel **PARTIAL** (both edge directions declared; aggregate published; per-edge list not) · own surface **PARTIAL** (`/federation`, `/flow` absent on the live tree) · era **NOT_ALIGNED** |
| `scripts/kernel_latency_probe.py` | Is a slow tool call GEOX's fault or inherited? | **UPSTREAM_DEGRADED** — arifOS `/mcp` 12–19 s, `/health` 8 ms; GEOX `tools/list` 23 ms |

Each names one owner per gap and exits non-zero on a real defect.

---

## License & security

- **License — Business Source License 1.1.** Change Date **2029-06-29**, Change License **Apache-2.0**. Additional Use Grant: non-production / evaluation / academic use. Production use in commercial undertakings (including petroleum exploration, CCS, geothermal, SaaS) requires a separate paid commercial license (arifbfazil@gmail.com). [LICENSE](./LICENSE)
- **Security reporting:** [SECURITY.md](./SECURITY.md). No external security evaluation has been published — we say so rather than imply one.
- **Confidentiality:** Earth data packs are screened by provenance scan (above); uploads to the local-only Earth Witness chat are stripped of EXIF/GPS and never persisted.

---

## Federation identity

<!-- FEDERATION-STANDARD v2026-10-15 START :: 333-AGI audit :: source: organs.yaml + git + live probes :: regenerate: re-run audit -->
| Field | Value |
|---|---|
| Organ | `geox` · CORE · domain_evidence |
| Ports | 8081 |
| Unit | geox-mcp.service |
| Authority ceiling | COMPUTE_ONLY |
| Live (SOT probe @audit) | UP |
| Repo HEAD @audit | `d69a6374 2026-10-14` |
| Public MCP | https://geox.arif-fazil.com/mcp |
| Rollback | — |
| Flow graph | [FEDERATION_CONTRACT.md](https://github.com/ariffazil/arifOS/blob/main/FEDERATION_CONTRACT.md) section 4 authority chain and section 2 organ map (ratified, public). The older link to AAA's own map was not publicly readable (checked 2026-12-31). |
<!-- FEDERATION-STANDARD v2026-10-15 END -->

---

## Forge additions (2026-09-29 — `forge/amplitude-gates-a-family`)

Branch `forge/amplitude-gates-a-family` carries 8 commits (since `cc643e2e`). Per truth-rule above, the live `/health` endpoint is the SOT — these are the additions pending F13 SOVEREIGN SEAL before merge to `main`.

### Capability contracts v1.0 (commit `d8ab1129`)

Stable capability contracts (replaceable implementations). `VolumeManifest`, `DerivedVolumeManifest`, `QCReceipt`, `VOI`, `VoxelMask`, `Polyline`, `Polygon`, `SurfaceMesh`, `PointSet`, `PolarityPhaseRegister`. With parent/children DAG for supersession lineage. Claim lifecycles: `CANDIDATE → ACTIVE → CONTESTED → SUPERSEDED → DORMANT → DELIBERATELY_OPEN → REVOKED → FORGOTTEN`.

### 9 new MCP tools

| Tool | evidence_class | claim_ceiling | Purpose |
|---|---|---|---|
| `geox_seismic_polarity_register.v1` | OBSERVATION | REGISTRATION | Polarity/phase declaration with kurtosis_max + amplitude_spectrum_max |
| `geox_seismic_artifact_get.v1` | OBSERVATION | READ | Universal artifact reader (6 schema kinds) |
| `geox_seismic_attribute_compute.v1` | OBSERVATION | HYPOTHESIS | 13 L0 attributes via single MCP dispatch by capability_id |
| `geox_seismic_display_trace.v1` | DISPLAY_PROXY | GEOMETRY | PNG → Polyline via color mask + Chaikin smoothing |
| `geox_seismic_age_assign.v1` | OBSERVATION | HYPOTHESIS | Morley 2023 ages + thickness gate (>400 ms → HOLD) |
| `geox_seismic_render_publication.v1` | DISPLAY_PROXY | GEOMETRY | Deterministic render, label collision avoidance |
| `geox_seismic_alternative_interpret.v1` | DISPLAY_PROXY | HYPOTHESIS | ≥3 hypothesis cards (all HOLD, no auto-verdict) |
| `geox_seismic_volume_register.v1` | OBSERVATION | REGISTRATION | SEG-Y Rev 2 → VolumeManifest (segyio-backed) |
| `geox_seismic_horizon_track.v1` | OBSERVATION | HYPOTHESIS | Seed-based 3D tracker → SurfaceMesh with per-vertex confidence |
| `geox_seismic_display_spectral_character.v1` | DISPLAY_PROXY | CHARACTER (cannot promote) | PNG → ordinal zone table; no absolute Hz; refuses PETRONAS on VPS |

### 5 new resources

`geox://conventions/seismic_display`, `geox://stratigraphy/nw_sabah/surfaces`, `geox://discriminators/north_sabah/diapir_thrust_miiec`, `geox://survey_segments/registry`, `geox://conventions/colormaps/registry`.

### 5 Copilot prototype fixtures

At `tests/fixtures/copilot_prototypes/`: v3 (geometrical) → v4 (interpretation) → v5 (horizons + thickness gate) → v6 (frequency proxy) → v7 (RGB blend + sweetness). Public synthetic data only.

### Validation

- **179 unit tests** pass (45 contracts + 20 polarity/artifact + 34 attribute + 29 section-image + 13 bridge + 29 display-spectral + 1 exit integration + 8 cross-cutting)
- **Hermes witness**: claim `hc-221fe039` — verdict PASS, evidence SUPPORTED, rung SOURCED_CHECKABLE
- **Pre-commit gates**: 5/5 LSP clean, 12 supply-chain pins, MUSYAWARAH ~3,961 dry-run violations NOT enforced (F13 2026-09-15 OBSERVE_ONLY policy), F2 TRUTH/F4 ΔS≤0/Scar-001 all guarded
- **AAA flow**: hermes_handoff_package(target=arifOS) returned OK; arif_observe blocked on MCP streamable_http transport SYNCHRONIZATION_FAULT (out of session authority)

### HOLD gates (out of forge session authority)

- F13 SOVEREIGN "SAH" → production deployment
- PETRONAS data residency Path A/B decision → real Block H 3D
- Public F3 SEG-Y download → real-data validation
- hermes-gateway.service restart (FAILED 17h)
- Calibrated thresholds (chaos cut-off, rim/core ratio, shell radius)

### Artifacts (separate from GEOX repo)

- `/root/AAA/specs/mcp-2026-07-28/GEOX-MCP-SOT-2026-09-29.md` — source-of-truth
- `/root/AAA/specs/mcp-2026-07-28/REALITY-GRAPH-2026-09-29.md` — machine-readable graph
- `/root/AAA/specs/mcp-2026-07-28/AGI-ASI-APEX-LOOP-RECEIPT.md` — chain witness
- `/root/AAA/specs/mcp-2026-07-28/CLOSE-OUT-2026-09-29.md` — final close-out
- `/root/AAA/specs/mcp-2026-07-28/madon2022_figure4_edo.png` + `madon2022_figure7_edo.png` — Madon 2022 figure reinterpretations

---

## Documentation

- [SOT audit 2026-09-06](docs/SOT_AUDIT_2026-09-06.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Deployment](DEPLOYMENT.md)
- [Changelog](CHANGELOG.md)
- [Security](SECURITY.md)
- **GeoSOT post-forge**: `/root/AAA/specs/mcp-2026-07-28/GEOX-MCP-SOT-2026-09-29.md`

Siblings: [arifOS](https://github.com/ariffazil/arifOS) (judge) · [A-FORGE](https://github.com/ariffazil/A-FORGE) (execution) · [WEALTH](https://wealth.arif-fazil.com/) (capital, private repo) · [WELL](https://github.com/ariffazil/WELL) (vitality) · [AAA](https://aaa.arif-fazil.com/) (attention, private repo) · [arifFlow](https://github.com/ariffazil/arifFlow) (receipts) · [HERMES](https://hermes.arif-fazil.com/) (gateway, private repo) · [FRAME](https://github.com/ariffazil/FRAME) (observer). Contract: [FEDERATION_CONTRACT.md](./FEDERATION_CONTRACT.md).

DITEMPA BUKAN DIBERI — Forged, Not Given.

---

## External Footprint & Discovery

GEOX is the geoscience evidence organ of the arifOS federation.

- **Discoverable:** YES (GitHub repository, public MCP door at `geox.arif-fazil.com/mcp`)
- **Installable / Callable:** YES (Governed MCP endpoint, live health at :18081)
- **Inspectable & Forkable:** YES
- **Independent Validation:** NOT YET ESTABLISHED

### Upstream public data GEOX consumes

| Source | What GEOX takes | Licence |
|---|---|---|
| [Macrostrat](https://macrostrat.org) | Geologic maps (tiles), stratigraphic columns and units, map units, intervals/timescales, the geologic lexicon | CC-BY 4.0 — attribution carried in every Macrostrat-backed answer |
| [Paleobiology Database](https://paleobiodb.org) | Fossil occurrences and biozones matched to Macrostrat units | Public domain |

Macrostrat answers what is *mapped*; GEOX answers what is *measured*. The two are complements, not
duplicates: Macrostrat's geology is regional surface geology at map scale, and GEOX says so out loud —
every Macrostrat-backed answer carries a `coverage_class` (`unit_polygon` / `map_polygon` / `none`)
and the upstream build that produced it, so a zero is never read as "no bedrock here".
Canonical Witness Ledger: [EXTERNAL_WITNESS_LEDGER.md](https://github.com/ariffazil/arifOS/blob/main/docs/EXTERNAL_WITNESS_LEDGER.md)

