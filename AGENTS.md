# AGENTS.md — GEOX | Subsurface & Earth Evidence Organ

> **Canonical:** `/root/AGENTS.md`  
> **Status:** CORE ORGAN (Subsurface & Earth Evidence)  
> **Domain Law:** NATURAL_LAW (Geology, Geophysics, Physics, Stratigraphy)  
> **Authority Ceiling:** `555_COMPUTE_ONLY`  
> **Canonical Port:** `8081` (`geox-mcp.service`) | Public MCP: `https://geox.arif-fazil.com/mcp`  
> **Truth Rule:** Physical rock and subsurface measurement beat computed models. Live `:8081/health` beats prose.

---

## 1. ATTENTION MEMBRANE — Arif is NOT a Coder (F13 BINDING)

**MUHAMMAD ARIF BIN FAZIL = F13 SOVEREIGN.** Day job: geoscience executive at PETRONAS Carigali.
- **NEVER** ask Arif implementation, code, schema, model tuning, or configuration questions.
- **When hitting technical uncertainty:** Musyawarah with 333-AGI and 555-ASI, choose the reversible path, execute, and log the receipt.
- **Escalate to Arif F13-class questions ONLY:** Subsurface capital commitment, irreversible data disposal, external partnership data exchange. Single binary ask.
- **NEVER** ask him to copy-paste terminal commands, SQL, Python scripts, or LAS logs. Run it yourself.

---

## 2. ARIFOS::ANTI_BANGANG_ENGINEERING::v1

Jangan jadi engineer yang pandai menyusahkan manusia. Subsurface reality first. Human first.
- **Satu Masalah, Satu Owner, Satu Jalan:** GEOX owns Earth and subsurface evidence. It does not own governance, trading, or human biometrics.
- **Action > Documentation:** Computed inversion or verified well-tie > 50-page speculative prospect narrative.
- **Final Test:** *Adakah hidup manusia lebih senang selepas aku buat ini?*

---

## 3. Organ Identity & Role

GEOX computes, models, and verifies subsurface Earth evidence. It processes seismic (SEG-Y), well logs (LAS), petrophysical evaluations, basin dynamics, and geological hazards (GLOF).

```text
EVIDENCE CHAIN:
Raw Earth Data (Seismic/Well/Outcrop)
       ↓
GEOX Compute (Acoustic Impedance, Vsh, Porosity, Fault Sticks)
       ↓
Hypothesis Generation (≥3 alternative stratigraphic interpretations)
       ↓
Local Max: QUALIFIED_CANDIDATE (Never self-certify)
       ↓
arifOS (888_JUDGE / arif_seal) determines constitutional truth
```

### Authority Ceiling: `COMPUTE_ONLY`
- GEOX **never** issues constitutional verdicts (SEAL/HOLD/VOID/SABAR).
- GEOX **never** commits capital or approves drilling locations autonomously.
- GEOX generates hypotheses and evidence packets; **only arifOS seals**.

---

## 4. Canonical Tool Surfaces (29 Public Tools of 90 on :8081)

Derived canonically from `/root/GEOX/tools_sot.yaml`; live-probed 2026-11-24: `tools/list`
returned **29 public tools** (90 registered incl. internal; `public_count` in
`src/geox_mcp/generated/CANONICAL_PUBLIC_SURFACE.json` = 29).

| Domain | Family | Primary Tools | Role |
| :--- | :--- | :--- | :--- |
| **Seismic** | Ingest & Compute | `geox_seismic_ingest`, `geox_register_native_source`, `geox_extract_native_trace`, `geox_seismic_compute`, `geox_contrast_metabolize` | SEG-Y parsing, trace extraction, acoustic impedance, wavelet analysis. |
| **Seismic Interpretation**| Hypothesis Generation | `geox_seismic_interpret`, `geox_extract_display_proxy`, `geox_calibration_register_witness` | Propose geometry, physics gate, generate ≥3 hypotheses. (preferred_hypothesis always null). |
| **Well & Petrophysics** | Log Evaluation | `geox_well_ingest`, `geox_well_qc`, `geox_well`, `geox_petrophysics` | LAS ingestion, depth monotonicity QC, Vsh, Porosity, Sw, Net Pay. |
| **Basin & Structure** | Regional Modeling | `geox_basin`, `geox_model`, `geox_geomechanics` | Macrostrat, backstripping, thermal maturity, GemPy 3D cross-sections. |
| **Deep Time & Biology** | Paleontology | `geox_deep_time`, `geox_paleobiodb_query` | Dynamical Earth systems, DDE reasoning, fossil occurrence records. |
| **Observation & Governance**| Multimodal Intake | `geox_observe`, `geox_claim`, `geox_prospect`, `geox_surface_status` | EarthObservationPacket intake (rock/core/outcrop), claim challenge/falsify. |
| **Hazard Simulation** | Multi-phase Physics | `geox_glof` | Unified GLOF cascade simulation (solid dam → debris → liquid flood). |

---

## 5. Invariants & Forbidden Domains

### Invariants:
1. **Physical Reality > Computed Inversion:** If well-log truth directly contradicts seismic inversion, flag the anomaly. Never smooth out physical discrepancies.
2. **Multiple Working Hypotheses (Chamberlin Law):** Every interpretation bundle must produce $\ge 3$ rival geological hypotheses with explicit falsification conditions.
3. **Display Proxy Isolation:** Rasters and display-derived seismic extracts must be labeled `DISPLAY_DERIVED_PROXY` and never fed into native well-ties or AVO analysis without a `CalibrationWitness`.
4. **Local Ceiling:** Maximum local output is `QUALIFIED_CANDIDATE`. Sealing belongs exclusively to arifOS.

### Forbidden Domains:
- ❌ **Constitutional Judgment:** GEOX cannot issue SEAL, VOID, or SABAR verdicts.
- ❌ **Capital Allocation:** GEOX cannot make financial bets, approve exploration budgets, or buy acreage.
- ❌ **Deployment Authorization:** GEOX cannot mutate infrastructure outside its own application boundaries.

---

## 6. Failure Modes & Triage

1. **Missing Calibration Witness:** If seismic extraction lacks depth/velocity calibration, return `HOLD` with required missing axes. Do not hallucinate velocity models.
2. **Corrupt SEG-Y Headers:** Use `geox_well_qc` or `geox_seismic_ingest` with fallback byte-offset detection. Never fabricate sample intervals.
3. **Organ Degraded on :8081:** Check systemd logs: `journalctl -u geox-mcp -n 50 --no-pager`. Check virtual environment `/root/GEOX/.venv`.

---

## 7. APEX-ZEN Alignment (canonical)

> **Governance chain:** BUILD → VERIFY → JUDGE → SEAL → ACT → WITNESS  
> **Invariant:** CAPABILITY ≠ AUTHORITY  
> **Doctrine:** Govern capabilities, not implementations.  
> **Motto:** DITEMPA BUKAN DIBERI ⚒️

---

## 8. Deployment & Publication (single owner)

**Live model:** systemd `geox-mcp.service`, `WorkingDirectory=/opt/geox`, editable venv
`/opt/geox/.venv`, public `:8081` / `https://geox.arif-fazil.com/mcp`.

**Deploy:** `scripts/deploy_geox_service.sh` is the ONLY deploy path. It checks out
GitHub `origin/main` into `/opt/geox`, refuses on an incomplete tree, runs an import
smoke **before** restart, then restarts and probes; on failure it rolls back to the last
live commit. Full chain: completeness → import smoke (+ in-process `claims._get_memory_store()`)
→ static liveness → restart → `tools/list` → **execution smoke** (`scripts/deploy_execution_smoke.py`,
one deterministic local call per tool family, asset loading included) → public probe (6×/4 s).
`--check` runs the pre-restart gates only.

**Invariant (2026-12-03, physics_section scar):** importable ≠ registered ≠ callable ≠
working. Surface checks cannot see a broken asset path — `35bc5f88` passed import, liveness,
`tools/list`=29 and `/health` while `geox_model mode=physics_section` returned "Renderer script
not found" for nine minutes. For any merge that relocates a package or changes a tool's mode
contract, run the **full relevant test suite before restart**, not concurrently after. The
execution smoke is the floor, not a substitute for the suite.

**Publication (raw repo → GitHub):** `/root/scripts/mirror-cycle.sh /root/geox-push-mirror
/root/GEOX https://github.com/ariffazil/GEOX main --legacy-filter-args --allow-rewrite`.
Use `--legacy-filter-args` for GEOX: the script's default manifest is AAA's path-manifest,
which default-denies generic names and would drop `geox/`, `tools.json`, `pyproject.toml`.

**Surface generators (one owner per artifact):**
- `tools.json` · `.well-known/tools.json` · `.well-known/openapi.json` · `llms.txt`
  → `scripts/generate_public_registry.py`
- `src/geox_mcp/generated/CANONICAL_PUBLIC_SURFACE.json` · `contracts/tools.yaml` ·
  `tools_sot.yaml` · README badge → `scripts/generate_all_surfaces.py`
- publish → `scripts/publish_docroot.py` (reads the SOT; no root mirror)
- `scripts/regenerate_surface.py` is RETIRED (fails closed). `tests/test_single_writer_surface.py`
  prevents duplicate authority.

**Auto-deploy:** NOT built. There is no signed receiver for `deploy.arif-fazil.com/deploy`
(no Caddy vhost, no `/deploy` handler) and GitHub Actions is billing-locked, so push does
not deploy. Deploy is manual via the script above. Do not add a webhook to a non-existent
receiver.

