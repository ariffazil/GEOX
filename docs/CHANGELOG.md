# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
### Changed
- **Strict fail-closed Bearer authentication at `/mcp`** (`McpAuthMiddleware`, original stack position kept).
  A missing `Authorization` header is now `401`; when `GEOX_SECRET_TOKEN` is unset, every request to `/mcp`
  is `401` until a token is configured. `OPTIONS` preflight, non-`/mcp` paths and the stdio transport are
  unchanged. **Operator prerequisite:** set `GEOX_SECRET_TOKEN` before exposing `/mcp`; deploy tooling that
  calls `/mcp` without a Bearer header now fails closed.
### Security
- The `Mcp-Session-Id` transport header is the only source of an effective session id. Both
  Bearer→session-id fallbacks were removed, and `ANON-` was dropped from the trusted header prefixes
  (`act_v1.` and `SEAL-` only).
- A caller-supplied `ANON-*` session id (header or tool argument) is never trusted as identity: the server
  always mints a fresh anonymous id and preserves the caller's claim as `claimed_session_id` (UNVERIFIED,
  audit only; `None` when nothing was claimed). Anonymous rate limiting keeps its pre-change bucket key, and
  the anonymous actor label no longer defaults to a hard-coded person handle.
### Removed
- The stdio-mode detection heuristic in the HTTP server (a non-tty stdin without `--host`/`--port` used to
  disable authentication with a `stdio-bypass` token). The stdio transport never builds the ASGI app and
  needs no heuristic.

## [v2026.05.01] - 2026-05-01
### Added
- **Temporal Earth Dating**: Rebranded versioning to reflect aging earth date (2026.05.01).
- **Sovereign 13 Surface**: Consolidated 49 fragmented endpoints into 13 canonical tools.
- **Epistemic Anchorage**: Versioning now reflects planetary time, grounding the kernel in geological reality.
- **Alias Bridge**: Support for 40+ legacy names with `_meta.deprecation` metadata.
- **Fail-Closed Auth**: Server now aborts if `GEOX_SECRET_TOKEN` is missing.
- **LoopStructural Integration**: Implicit 3D modeling for `geox_subsurface_generate_candidates`.
- **Ensemble Petrophysics**: Min/Mid/Max Sw/Phi realization logic for Wells.
- **Hardened Health**: Non-empty `/health`, `/ready`, and `/status` endpoints.

### Changed
- **Entrypoint**: Unified at `control_plane/fastmcp/server.py`.
- **Registry**: Consolidated at `contracts/tools/unified_13.py`.
- **Manifests**: All 11 MCP App manifests updated to canonical tool names.
- **Naming Grammar**: Shifted to `geox_<domain>_<action>_<object>` underscores.

### Deprecated
- Legacy dotted names (e.g. `geox_well.compute_petrophysics`).
- Pre-refactor underscore names (e.g. `geox_well_qc_logs`).
- Removal scheduled for 2026-06-01.

### Security
- F1_AMANAH Compliance: Process fails closed on missing secrets.

### Migration Notes
- UI components must be updated to reference the new `primary_artifact` envelope.
- Check `llms.txt` for the updated agent reasoning map.
## [v2026.05.12] - 2026-05-12
### Added
- **ToAC v1 Perception Bridge**: `perception_class`, `evidence_tag`, `canon_9_touched`, `vertical_trend`, `litho_class`, `strat_standard` fields across all 16 tool output schemas.
- **EARTH.CANON_9 State Vector**: Nine invariant subsurface quantities (ρ, Vp, Vs, ρₑ, χ, k, P, T, φ) with `CANON9_TOOL_MAP` declaring tool-level dependencies.
- **Biostratigraphy Parsing**: `kernel/_biostrat.py` — NN zone parsing (regex + GPTS2020 lookup), GDE mapping (12-rule vocabulary), lithology classification. Exported via `_helpers.py` shim.
- **GDE Trend Mode**: `geox_section_interpret_correlation` gains `mode="gde_trend"` — 3-bin sliding window vertical paleoenvironment trend from GDE index stacks. Same algorithm as Kinabalu Basin 10 m biostrat workbook.
- **Strat Standard Parameter**: `geox_section_interpret_correlation` accepts `strat_standard` dict (scheme + reference_chart URI) for NN-anchored correlation.
- **MCP Completions Capability**: Declared `"completions": {}` for argument autocompletion support.
- **GDE Vocabulary and CANON_9 Discovery**: `geox://identity` resource now exposes `canon_9.tool_map`, `gde_vocabulary`, `strat_standards`, and `toac_version: "v1"`.
- **Schema Version Bump**: Universal output contract now `geox-output-v0.7`.

### Security
- All new fields flow through existing F2 Truth (enforce_claim_state) and F7 Humility (evidence_tag) gates.

## [v2026.05.13] - 2026-05-13
### Added
- **Well Stratigraphy Tools (4)**: `geox_well_compute_gr_bins` (L1 sensing), `geox_well_build_packages` (L2 packages), `geox_well_infer_seq_strat` (L3 systems tracts), `geox_well_analyze_sequence` (full pipeline).
- **Generalized Stratigraphy Pipeline (2)**: `geox_stratigraphy_run_pipeline` (config-driven multi-well L1-L3), `geox_stratigraphy_preview_config` (YAML validation).
- **`geox/well/stratigraphy/` Module**: 10-module pipeline engine (config, loader, sensing, packages, seqstrat, plot, excel, codec, pipeline orchestrator).
- **FEDERATION_TOOLS Manifest**: `GEOX_TOOL_MANIFEST` with cognitive_axis tags for all 21 tools.
- **SACRED_SURFACE Update**: Well + stratigraphy tools added to canonical surface (21 total).
- **Relaxed Auth**: stdio mode bypasses `GEOX_SECRET_TOKEN` (local VS Code use).

### Changed
- **Surface**: 15 → 21 canonical tools (15 original + 4 well + 2 pipeline).
- **Auth**: Fail-closed only for remote HTTP; stdio auto-detected.
- **Docs**: README.md, llms.txt, AGENTS.md updated to 21-tool surface.

### Security
- `GEOX_SECRET_TOKEN` no longer required for local stdio (detected automatically).

## [v2026.05.17] - 2026-05-16
### Added
- **Well-to-Seismic Tie Engine** (`geox/core/welltie.py`): Full welltie computation — Vp from sonic, AI, reflectivity, wavelet generation (Ricker/Ormsby/Klauder), synthetic trace, phase rotation, cross-correlation, tie quality assessment (EXCELLENT/GOOD/MODERATE/POOR tiers).
- **`mode=well_tie`** in `geox_section_interpret_correlation`: 11 new parameters (wavelet_mode, phase_degrees, polarity, depth_range, depth_unit, corr_threshold, quality_flags, confidence_weight, phase_range, phase_step, corr_step).
- **Anomalous Contrast Detection** (`geox_contrast_report`): Rolling 14-day baseline, z-score anomaly detection, severity tiers (NORMAL/WATCH/CONCERN/CRITICAL), pattern-matched biological hypotheses, W-floor guard routing.
- **`geox-output-v0.8` Schema**: Schema version bumped across all tool outputs.

### Changed
- **`get_standard_envelope` claim_state fix**: Error branches now pass `claim_state` as explicit kwarg instead of embedding in `primary_artifact` dict (prevents INGESTED default from overriding NO_VALID_EVIDENCE).
- **`ExecutionStatus` enum**: Added `RECOVERABLE_ERROR` status.
- **Blocked response enrichment**: `missing_inputs_schema`, `confidence_policy`, `suggested_tool`, `can_auto_retry` fields on all blocked responses; `session_id/trace_id/parent_trace_id/constitution_hash` propagated in all responses.

### Fixed
- **`geox_prospect_evaluate` blocked response**: All agentic patterns now included in blocked output.
- **Contrast severity CRITICAL threshold**: Requires simultaneous well_score degradation AND violations acceleration (not just one or the other).

### Security
- All contrast outputs are HYPOTHESIS-tagged; recommended_action is advisory only.

---

⬡ DITEMPA BUKAN DIBERI — 999 SEAL ALIVE ⬡
