"""
geox_petrophysics — Unified Petrophysics Computation (Phase 3)
══════════════════════════════════════════════════════════════
Absorbs: geox_lem_predict, geox_subsurface_generate_candidates,
         geox_subsurface_verify_integrity, STOIIP feed from geox_wealth_feed,
         causal_closure (B1+B2+B3 bridges to restoration), sv_integration (B4)

Modes: generate, verify, lem_inference, stoip_feed, well_curves,
       causal_closure, sv_integration, multi_mineral

DITEMPA BUKAN DIBERI — Forged, Not Given.
Phase 3 (2026-07-30): Petrophysics↔Restoration causal closure bridges.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

import numpy as np

logger = logging.getLogger("geox.petrophysics")


async def geox_petrophysics(
    mode: Literal[
        "generate",
        "verify",
        "lem_inference",
        "stoip_feed",
        "well_curves",
        "causal_closure",
        "sv_integration",
        "multi_mineral",
        "multi_mineral_zone",
    ] = "generate",
    # ── subsurface_generate_candidates params ──
    target_class: str | None = None,
    evidence_refs: list[str] | None = None,
    realizations: int = 3,
    gr_clean: float = 15,
    gr_shale: float = 150,
    vsh_method: str = "linear",
    matrix_density: float = 2.65,
    fluid_density: float = 1.0,
    sw_model: str = "archie",
    rw: float = 0.05,
    archie_a: float = 1,
    archie_m: float = 2,
    archie_n: float = 2,
    vsh_cutoff: float = 0.5,
    phi_cutoff: float = 0.1,
    sw_cutoff: float = 0.6,
    rt_cutoff: float = 2,
    zone_top_m: float | None = None,
    zone_base_m: float | None = None,
    basin_context: str | None = None,
    canon9_profile: str = "malay_basin",
    target_depth_m: float | None = None,
    cube_inline: dict[str, Any] | None = None,
    use_synth_cube: bool = True,
    lmr_inline: dict[str, Any] | None = None,
    # ── subsurface_verify_integrity params ──
    candidate_ref: str | None = None,
    domain: str | None = None,
    # ── lem_predict params ──
    well_id: str | None = None,
    curves: dict[str, Any] | None = None,
    depth_m: list[float] | None = None,
    depth_top_m: float | None = None,
    depth_bot_m: float | None = None,
    target_properties: list[str] | None = None,
    basin: str | None = None,
    rw_ohm_m: float | None = None,
    rho_matrix_g_cc: float | None = None,
    rho_fluid_g_cc: float | None = None,
    patch_size_m: float = 0.5,
    # ── STOIIP feed params ──
    cell_states: list[dict[str, Any]] | None = None,
    areal_extent_m2: float = 1e6,
    pay_zone_thickness_m: float = 50.0,
    formation_volume_factor: float = 1.3,
    water_saturation: float = 0.30,
    oil_density_kg_m3: float = 850.0,
    recovery_factor: float = 0.30,
    # ── causal_closure params (B1+B2+B3: petrophysics↔restoration bridges) ──
    stratigraphic_tops: list[dict[str, Any]] | None = None,
    predicted_lithology: str = "sandstone",
    # ── sv_integration params (B4: density log → overburden stress) ──
    rhob_curve_g_cm3: list[float] | None = None,
    water_depth_m: float = 0.0,
    water_density_kg_m3: float = 1025.0,
    # ── multi_mineral params (X3: Chemistry9 multi-mineral solver) ──
    mineral_names: list[str] | None = None,
    gr_api_value: float | None = None,
    dt_value: float | None = None,
    nphi_value: float | None = None,
    rhob_value: float | None = None,
) -> dict[str, Any]:
    """Unified petrophysics — Vsh, porosity, Sw, permeability, net pay, LEM inference,
    and causal closure (petrophysics↔restoration bridges).

    Modes:
      generate        - Subsurface candidates (REQUIRES target_class + evidence_refs)
      verify          - Integrity check (REQUIRES candidate_ref + domain — not multi-well list)
      lem_inference   - Curve-based physics-prior (REQUIRES well_id + curves + depth_m)
      stoip_feed      - STOIIP ranking feed for WEALTH organ
      well_curves     - Direct Vsh/phi/Sw from passed curves with no store lookup
      causal_closure  - Full loop: measured phi → burial path → predicted phi → residual (REQUIRES well_id + curves + depth_m + stratigraphic_tops)
      sv_integration  - Density log integration → overburden stress profile (REQUIRES depth_m + rhob_curve_g_cm3)

    CLAIM (runtime): there is no mode='qc' on this tool — use geox_well_qc.
    CLAIM (runtime): well_id is a single string, not a multi-well array.
    For exploratory Archie/Vsh/phi on curves without evidence store, use lem_inference.
    """
    # F2 PATCH (2026-09-18 · 333-AGI): mode-requirements validator.
    # If well_id is provided without target_class/evidence_refs and mode is 'generate',
    # auto-switch to 'well_curves' mode.
    if mode == "generate" and well_id and not target_class and not evidence_refs:
        mode = "well_curves"

    # Auto-hydrate curves for well_curves mode if well_id provided but curves/depth_m missing
    if mode == "well_curves" and well_id and (curves is None or depth_m is None):
        try:
            from geox_mcp.tools.integration_well import _load_well_curves_for_ui

            loaded = _load_well_curves_for_ui(well_id)
            if loaded.get("status") == "OK" or loaded.get("curves"):
                if curves is None and loaded.get("curves"):
                    curves = loaded.get("curves")
                if depth_m is None:
                    depth_m = loaded.get("depths") or loaded.get("depth_m")
        except Exception:
            pass

    # Previously the signature advertised params (well_id, curves, depth_m, ...)
    # that were silently dropped when mode="generate" (the default). Now we
    # validate mode-vs-required-params BEFORE any work, and emit a single
    # explicit INVALID listing what's missing — no silent param drops.
    _MODE_REQUIREMENTS: dict[str, tuple[str, ...]] = {
        "generate": ("target_class", "evidence_refs"),
        "verify": ("candidate_ref", "domain"),
        "lem_inference": ("well_id", "curves", "depth_m"),
        "stoip_feed": ("cell_states",),
        "well_curves": ("well_id", "curves", "depth_m"),
        "causal_closure": ("well_id", "curves", "depth_m", "stratigraphic_tops"),
        "sv_integration": ("depth_m", "rhob_curve_g_cm3"),
        "multi_mineral": ("mineral_names",),
        "multi_mineral_zone": ("mineral_names",),
    }
    _required = _MODE_REQUIREMENTS.get(mode)
    if _required is None:
        return {
            "status": "INVALID",
            "errors": [f"unknown mode={mode!r}. Valid: {', '.join(sorted(_MODE_REQUIREMENTS))}"],
        }
    _missing = [n for n in _required if locals().get(n) is None]
    if _missing:
        _cure = None
        if "curves" in _required or "curves" in _missing:
            _cure = {
                "minimal_curves": {
                    "GR": "gamma ray (API)",
                    "RT": "deep resistivity (ohm.m)",
                    "RHOB": "bulk density (g/cm3)",
                    "NPHI": "neutron porosity (v/v)",
                    "DT": "compressional slowness (us/ft)",
                },
                "example_payload": {
                    "well_id": "EXAMPLE-1",
                    "depth_m": [1500.0, 1500.5, 1501.0],
                    "curves": {
                        "GR": [45.0, 48.0, 52.0],
                        "RT": [2.1, 2.3, 2.5],
                        "RHOB": [2.31, 2.28, 2.25],
                        "NPHI": [0.21, 0.19, 0.18],
                        "DT": [78.0, 80.0, 82.0],
                    },
                },
                "note": "Provide these curves (or ingest a LAS file) to proceed; units above are the expected input.",
            }
        return {
            "status": "INVALID",
            "mode": mode,
            "errors": [f"mode={mode!r} requires: {', '.join(_required)}. Missing: {', '.join(_missing)}"],
            "cure": _cure,
            "_mode_requirements_satisfied": False,
        }

    if mode == "lem_inference":
        if not well_id or not curves or not depth_m:
            return {"status": "INVALID", "errors": ["well_id, curves, and depth_m required for lem_inference mode"]}
        from geox_mcp.tools.lem_predict import LEMPredictRequest, geox_lem_predict as _impl

        req = LEMPredictRequest(
            well_id=well_id,
            curves=curves,
            depth_m=depth_m,
            depth_top_m=depth_top_m,
            depth_bot_m=depth_bot_m,
            target_properties=target_properties or ["porosity", "sw"],
            basin=basin,
            rw_ohm_m=rw_ohm_m,
            rho_matrix_g_cc=rho_matrix_g_cc,
            rho_fluid_g_cc=rho_fluid_g_cc,
            patch_size_m=patch_size_m,
        )
        return await _impl(req)

    if mode == "well_curves":
        # ── FORGED 2026-07-27 (FI-008 · GEOX petrophysics hydration fix) ──
        # Direct Vsh / phi_d / phi_e / Sw computation from passed curves.
        # No artifact-store lookup required — caller supplies the curves
        # dict + depth array (or we hydrate from artifact_ref via well_view).
        # Reversible: revert at geox-<next-identity> to disable.
        import sys as _sys

        print(
            f"[FI-008.well_curves] well_id={well_id} curves_keys={list(curves.keys()) if curves else None} depth_m_len={len(depth_m) if depth_m else None}",
            file=_sys.stderr,
            flush=True,
        )
        if not well_id or not curves or not depth_m:
            # Fallback: try to hydrate from the artifact store if artifact_ref given
            return {
                "status": "INVALID",
                "errors": [
                    "well_id, curves, and depth_m required for well_curves mode. "
                    "Example: mode='well_curves', well_id='P-130', curves={'GR':[...], 'RHOB':[...], 'NPHI':[...], 'RT':[...]}, depth_m=[...]"
                ],
            }
        # Compute inline
        try:
            import sys as _sys2

            print(f"[FI-008.well_curves] entering compute, depth.size will be {len(depth_m)}", file=_sys2.stderr, flush=True)
            gr = np.asarray(curves.get("GR") or curves.get("gr") or [], dtype=float)
            rhob = np.asarray(curves.get("RHOB") or curves.get("rhob") or [], dtype=float)
            nphi = np.asarray(curves.get("NPHI") or curves.get("nphi") or curves.get("NPHI_SAN") or [], dtype=float)
            rt = np.asarray(
                curves.get("RT")
                or curves.get("rt")
                or curves.get("RES")
                or curves.get("res")
                or curves.get("M2R9")
                or curves.get("ILD")
                or [],
                dtype=float,
            )
            depth = np.asarray(depth_m, dtype=float)
            # Mask out NULL (-999.25 typical for LAS)
            null = -999.25
            gr = np.where(gr <= null, np.nan, gr)
            rhob = np.where(rhob <= null, np.nan, rhob)
            nphi = np.where(nphi <= null, np.nan, nphi)
            rt = np.where(rt <= null, np.nan, rt)
            # Vshale (linear, GR 75-150 default — caller should override)
            vsh = np.clip((gr - gr_clean) / max(gr_shale - gr_clean, 1e-6), 0, 1)
            # Density porosity (Wyllie) - resolve matrix and fluid density fallbacks
            r_mat = rho_matrix_g_cc if rho_matrix_g_cc is not None else matrix_density
            r_fl = rho_fluid_g_cc if rho_fluid_g_cc is not None else fluid_density
            phi_d = np.clip((r_mat - rhob) / max(r_mat - r_fl, 1e-6), 0, 0.4)
            # Shale-corrected effective porosity
            phi_e = phi_d * (1 - vsh)
            # Archie Sw with clipping detection
            rw_eff = rw_ohm_m if rw_ohm_m is not None else rw
            raw_sw_sq = (archie_a * rw_eff) / (phi_e**archie_m * rt + 1e-6)
            if not (archie_n and archie_n > 0):
                return {"status": "INVALID", "errors": [f"archie_n must be > 0, got {archie_n!r}"]}
            # FI-002 2026-12-13: was np.sqrt (fixed n=2) — archie_n was silently ignored while provenance said OBS.
            raw_sw = np.power(np.maximum(raw_sw_sq, 0), 1.0 / float(archie_n))
            sw_clipped_flag = bool(np.any(raw_sw > 1.0))
            sw = np.clip(raw_sw, 0, 1.0)
            shc = 1.0 - sw
            # Net pay flags (Vsh<0.5, phi>phi_cutoff, Sw<sw_cutoff)
            vsh_flag = vsh < vsh_cutoff
            phi_flag = phi_e > phi_cutoff
            sw_flag = sw < sw_cutoff
            net_pay = vsh_flag & phi_flag & sw_flag

            # Input provenance tracking for petrophysics parameters.
            # F02 (2026-11-24): provenance previously inspected only the
            # rw_ohm_m ALIAS, so a caller passing rw=<value> was labelled
            # DEFAULT although rw_eff used that value. Provenance must describe
            # what the computation actually consumed — including the case where
            # the effective value came from the companion scalar default.
            input_provenance = {
                "rw_ohm_m": "OBS" if (rw_ohm_m is not None or rw != 0.05) else "DEFAULT",
                "rho_matrix_g_cc": "OBS" if (rho_matrix_g_cc is not None or matrix_density != 2.65) else "DEFAULT",
                "rho_fluid_g_cc": "OBS" if (rho_fluid_g_cc is not None or fluid_density != 1.0) else "DEFAULT",
                "gr_clean": "OBS" if gr_clean != 15 else "DEFAULT",
                "gr_shale": "OBS" if gr_shale != 150 else "DEFAULT",
                "archie_a": "OBS" if archie_a != 1 else "DEFAULT",
                "archie_m": "OBS" if archie_m != 2 else "DEFAULT",
                "archie_n": "OBS" if archie_n != 2 else "DEFAULT",
                "vsh_cutoff": "OBS" if vsh_cutoff != 0.5 else "DEFAULT",
                "phi_cutoff": "OBS" if phi_cutoff != 0.1 else "DEFAULT",
                "sw_cutoff": "OBS" if sw_cutoff != 0.6 else "DEFAULT",
            }
            # Explicit list of parameters that fell back to a default, so a
            # consumer does not have to scan the dict to know.
            defaults_applied = sorted(k for k, v in input_provenance.items() if v == "DEFAULT")
            # The values the equations actually used (post-alias resolution).
            resolved_values = {
                "rw_ohm_m_used": float(rw_eff),
                "rho_matrix_g_cc_used": float(r_mat),
                "rho_fluid_g_cc_used": float(r_fl),
            }

            computation_notes = []
            if sw_clipped_flag:
                computation_notes.append(
                    "sw_clipped_at_1.0: one or more Archie Sw samples exceeded 1.0 (unphysical water saturation) and were clipped to 1.0."
                )
            if nphi.size > 0 and not np.all(np.isnan(nphi)):
                computation_notes.append(
                    "nphi_unused_in_wyllie: NPHI curve supplied but unused in density-porosity (Wyllie) calculation."
                )

            # Stats
            def pct(a, p):
                a = a[~np.isnan(a)]
                return float(np.percentile(a, p)) if a.size else None

            def nanmean(a):
                a = a[~np.isnan(a)]
                return float(np.mean(a)) if a.size else None

            res = {
                "status": "OK",
                "well_id": well_id,
                "mode": "well_curves",
                "n_samples": int(len(depth)),
                "depth_range_m": [float(depth[0]) if depth.size else 0, float(depth[-1]) if depth.size else 0],
                "vsh": {
                    "method": vsh_method,
                    "p10": pct(vsh, 10),
                    "p50": pct(vsh, 50),
                    "p90": pct(vsh, 90),
                    "mean": nanmean(vsh),
                },
                "phi_d": {"p10": pct(phi_d, 10), "p50": pct(phi_d, 50), "p90": pct(phi_d, 90), "mean": nanmean(phi_d)},
                "phi_e": {"p10": pct(phi_e, 10), "p50": pct(phi_e, 50), "p90": pct(phi_e, 90), "mean": nanmean(phi_e)},
                "sw": {"p10": pct(sw, 10), "p50": pct(sw, 50), "p90": pct(sw, 90), "mean": nanmean(sw)},
                "shc": {"p10": pct(shc, 10), "p50": pct(shc, 50), "p90": pct(shc, 90), "mean": nanmean(shc)},
                "net_pay": {
                    "n_samples": int(net_pay.sum()),
                    "thickness_m": float(net_pay.sum() * (depth[1] - depth[0]) if depth.size > 1 else 0.0),
                    "avg_phi_e": float(np.nanmean(phi_e[net_pay])) if net_pay.any() else None,
                    "avg_sw": float(np.nanmean(sw[net_pay])) if net_pay.any() else None,
                },
                "params": {
                    "gr_clean": gr_clean,
                    "gr_shale": gr_shale,
                    "rho_matrix_g_cc": r_mat,
                    "rho_fluid_g_cc": r_fl,
                    "rw_ohm_m": rw_eff,
                    "archie_a": archie_a,
                    "archie_m": archie_m,
                    "archie_n": archie_n,
                    "vsh_cutoff": vsh_cutoff,
                    "phi_cutoff": phi_cutoff,
                    "sw_cutoff": sw_cutoff,
                },
                "input_provenance": input_provenance,
                "defaults_applied": defaults_applied,
                "resolved_values": resolved_values,
                "computation_notes": computation_notes,
                "sw_clipped_flag": sw_clipped_flag,
                "band": "DERIVED",
                "epistemic": {
                    "evidence_layer": "WELL",
                    "source": "geox_petrophysics.well_curves",
                    "reversible": True,
                    "authority_claim": "ADVISORY",
                },
            }
            return res
        except Exception as _exc:
            import sys as _sys3
            import traceback as _tb

            print(f"[FI-008.well_curves] EXCEPTION: {type(_exc).__name__}: {_exc}", file=_sys3.stderr, flush=True)
            _tb.print_exc(file=_sys3.stderr)
            return {
                "status": "INVALID",
                "errors": [f"well_curves computation failed: {type(_exc).__name__}: {_exc}"],
            }

    if mode == "verify":
        if not candidate_ref or not domain:
            return {"status": "INVALID", "errors": ["candidate_ref and domain required for verify mode"]}
        from geox_mcp.tools.petrophysics import geox_subsurface_verify_integrity as _impl

        return await _impl(candidate_ref=candidate_ref, domain=domain)

    if mode == "stoip_feed":
        from geox_mcp.tools.integration_wealth import WealthFeedRequest
        from geox_mcp.tools.integration_wealth import geox_wealth_feed as _impl

        req = WealthFeedRequest(
            cell_states=cell_states or [],
            areal_extent_m2=areal_extent_m2,
            pay_zone_thickness_m=pay_zone_thickness_m,
            formation_volume_factor=formation_volume_factor,
            water_saturation=water_saturation,
            oil_density_kg_m3=oil_density_kg_m3,
            recovery_factor=recovery_factor,
        )
        return (await _impl(req)).model_dump(mode="json")

    # ── causal_closure — Petrophysics↔Restoration Scientific Closure Loop ──
    if mode == "causal_closure":
        if not well_id or not curves or not depth_m:
            return {
                "status": "INVALID",
                "errors": ["well_id, curves, and depth_m required for causal_closure mode"],
            }
        if not stratigraphic_tops:
            return {
                "status": "INVALID",
                "errors": [
                    "stratigraphic_tops required for causal_closure mode. "
                    "Format: [{'top_depth_m': 1500.0, 'age_ma': 23.0, 'lithology': 'sandstone'}, ...]"
                ],
            }

        from geox_mcp.tools.kernel._petrophysics_bridge import (
            _build_burial_path_from_stratigraphy,
            _compare_measured_vs_predicted,
            _predict_porosity_forward,
        )

        # Step 1: Run well_curves to get measured petrophysics
        petro_result = await geox_petrophysics(
            mode="well_curves",
            well_id=well_id,
            curves=curves,
            depth_m=depth_m,
            gr_clean=gr_clean,
            gr_shale=gr_shale,
            vsh_method=vsh_method,
            rho_matrix_g_cc=rho_matrix_g_cc,
            rho_fluid_g_cc=rho_fluid_g_cc,
            rw_ohm_m=rw_ohm_m,
            archie_a=archie_a,
            archie_m=archie_m,
            archie_n=archie_n,
            vsh_cutoff=vsh_cutoff,
            phi_cutoff=phi_cutoff,
            sw_cutoff=sw_cutoff,
        )

        if petro_result.get("status") != "OK":
            return {
                "status": "INVALID",
                "errors": [f"petrophysics computation failed: {petro_result.get('errors', ['unknown'])}"],
            }

        measured_phi = petro_result.get("phi_e", {}).get("mean") or petro_result.get("phi_d", {}).get("mean")
        measured_phi_p10 = petro_result.get("phi_e", {}).get("p10") or petro_result.get("phi_d", {}).get("p10")
        measured_phi_p90 = petro_result.get("phi_e", {}).get("p90") or petro_result.get("phi_d", {}).get("p90")

        if measured_phi is None:
            return {"status": "INVALID", "errors": ["could not extract porosity from petrophysics result"]}

        # Step 2: B1 — Build burial path from stratigraphic tops
        burial = _build_burial_path_from_stratigraphy(
            depth_m=depth_m,
            stratigraphic_tops=stratigraphic_tops,
        )
        if "error" in burial:
            return {"status": "INVALID", "errors": [f"B1 burial path failed: {burial['error']}"]}

        # Step 3: B2 — Forward predict porosity from burial
        prediction = _predict_porosity_forward(
            burial_history=burial,
            lithology=predicted_lithology,
        )
        if "error" in prediction:
            return {"status": "INVALID", "errors": [f"B2 porosity prediction failed: {prediction['error']}"]}

        predicted_phi = prediction["predicted_phi_fraction"]

        # Step 4: B3 — Compare measured vs predicted (the scientific closure)
        max_depth = max(depth_m) if depth_m else None
        comparison = _compare_measured_vs_predicted(
            measured_phi_fraction=measured_phi,
            predicted_phi_fraction=predicted_phi,
            measured_phi_p10=measured_phi_p10,
            measured_phi_p90=measured_phi_p90,
            measured_depth_m=max_depth,
            lithology=predicted_lithology,
            burial_max_depth_m=prediction.get("max_burial_depth_m"),
        )

        return {
            "status": "OK",
            "mode": "causal_closure",
            "well_id": well_id,
            "petrophysics": {
                "measured_phi": round(measured_phi, 4),
                "measured_phi_p10": measured_phi_p10,
                "measured_phi_p90": measured_phi_p90,
                "vsh_mean": petro_result.get("vsh", {}).get("mean"),
                "sw_mean": petro_result.get("sw", {}).get("mean"),
                "net_pay_m": petro_result.get("net_pay", {}).get("thickness_m"),
            },
            "burial_history": {
                "ages_ma": burial.get("ages_ma", []),
                "depths_m": burial.get("depths_m", []),
                "n_tops": burial.get("n_tops", 0),
                "method": burial.get("method", ""),
            },
            "forward_porosity_prediction": {
                "predicted_phi": round(predicted_phi, 4),
                "phi0": prediction["phi0"],
                "c_m_inv": prediction["c_m_inv"],
                "max_burial_depth_m": prediction["max_burial_depth_m"],
                "max_burial_age_ma": prediction["max_burial_age_ma"],
                "equation": prediction["equation"],
            },
            "causal_closure": comparison,
            "epistemic": {
                "evidence_layer": "WELL + BURIAL + FORWARD_MODEL",
                "source": "geox_petrophysics.causal_closure",
                "reversible": True,
                "authority_claim": "ADVISORY",
                "method": "B1(strat→burial) + B2(burial→phi_pred) + B3(compare)",
            },
        }

    # ── sv_integration — Density Log → Overburden Stress (B4 bridge) ──
    if mode == "sv_integration":
        if not depth_m or not rhob_curve_g_cm3:
            return {
                "status": "INVALID",
                "errors": ["depth_m and rhob_curve_g_cm3 required for sv_integration mode"],
            }

        from geox_mcp.tools.kernel._petrophysics_bridge import _compute_sv_from_density_log

        result = _compute_sv_from_density_log(
            depth_m=depth_m,
            rhob_g_cm3=rhob_curve_g_cm3,
            water_depth_m=water_depth_m,
            water_density_kg_m3=water_density_kg_m3,
        )

        if "error" in result:
            return {"status": "INVALID", "errors": [f"sv_integration failed: {result.get('error')}"]}

        return {
            "status": "OK",
            "mode": "sv_integration",
            **result,
        }

    # ── multi_mineral — Single-point Chemistry9 Multi-Mineral Solver (X3) ──
    if mode == "multi_mineral":
        if rhob_value is None or nphi_value is None or gr_api_value is None:
            return {
                "status": "INVALID",
                "errors": ["rhob_value, nphi_value, and gr_api_value required for multi_mineral mode"],
            }

        from geox_mcp.tools.kernel._petrophysics_bridge import (
            _multi_mineral_solve,
        )

        mvs = _multi_mineral_solve(
            rhob=rhob_value,
            nphi=nphi_value,
            gr=gr_api_value,
            dt=dt_value,
            mineral_names=mineral_names,
            gr_clean=gr_clean,
            gr_shale=gr_shale,
        )

        return {
            "status": "OK",
            "mode": "multi_mineral",
            "mineralogy": mvs,
            "input": {
                "rhob_gcc": rhob_value,
                "nphi_vv": nphi_value,
                "gr_api": gr_api_value,
                "dt_us_ft": dt_value,
            },
            "epistemic": {
                "evidence_layer": "WELL",
                "source": "geox_petrophysics.multi_mineral",
                "reversible": True,
                "authority_claim": "ADVISORY",
            },
        }

    # ── multi_mineral_zone — Zone-level multi-mineral with P10/P50/P90 stats ──
    if mode == "multi_mineral_zone":
        if not depth_m or not curves:
            return {
                "status": "INVALID",
                "errors": [
                    "depth_m and curves required for multi_mineral_zone mode",
                    "curves must contain 'rhob', 'nphi', 'gr' as lists of floats",
                    "optional curves: 'dt', 'pef', 'rt'",
                ],
            }

        rhob_arr = curves.get("rhob", [])
        nphi_arr = curves.get("nphi", [])
        gr_arr = curves.get("gr", [])
        dt_arr = curves.get("dt")
        pef_arr = curves.get("pef")
        rt_arr = curves.get("rt")

        if not rhob_arr or not nphi_arr or not gr_arr:
            return {
                "status": "INVALID",
                "errors": ["curves must include 'rhob', 'nphi', 'gr' as non-empty lists"],
            }

        from geox_mcp.tools.kernel._petrophysics_bridge import (
            _multi_mineral_zone,
        )

        zone_result = _multi_mineral_zone(
            depth_m=list(depth_m),
            rhob=list(rhob_arr),
            nphi=list(nphi_arr),
            gr=list(gr_arr),
            dt=list(dt_arr) if dt_arr else None,
            pef=list(pef_arr) if pef_arr else None,
            rt=list(rt_arr) if rt_arr else None,
            mineral_names=mineral_names,
            gr_clean=gr_clean,
            gr_shale=gr_shale,
            well_id=well_id or "unknown",
            zone_name=basin_context or "zone",
            depth_top_m=depth_top_m,
            depth_base_m=depth_bot_m,
        )

        if zone_result.get("status") == "INVALID":
            return zone_result

        return {
            "status": "OK",
            "mode": "multi_mineral_zone",
            "well_id": zone_result.get("well"),
            "zone": zone_result.get("zone"),
            "depth_range": {
                "top_m": zone_result.get("depth_top_m"),
                "base_m": zone_result.get("depth_base_m"),
            },
            "n_samples": zone_result.get("n_samples"),
            "n_valid": zone_result.get("n_valid"),
            "mineralogy": zone_result.get("mineralogy"),
            "matrix_density_gcc": zone_result.get("matrix_density_gcc"),
            "porosity": zone_result.get("phie"),
            "clay": {
                "avg_fraction": zone_result.get("avg_clay_fraction"),
                "dominant_type": zone_result.get("dominant_clay_type"),
                "avg_cec_meq_100g": zone_result.get("avg_cec_meq_100g"),
            },
            "saturation": {
                "model": zone_result.get("sw_model"),
                "method": zone_result.get("sw_method"),
                "confidence": zone_result.get("sw_confidence"),
            },
            "solver": {
                "residual": zone_result.get("solver_residual"),
                "confidence": zone_result.get("solver_confidence"),
                "distribution": zone_result.get("confidence_distribution"),
            },
            "warnings": zone_result.get("warnings", []),
            "epistemic": zone_result.get(
                "epistemic",
                {
                    "evidence_layer": "WELL",
                    "source": "geox_petrophysics.multi_mineral_zone",
                    "reversible": True,
                    "authority_claim": "ADVISORY",
                },
            ),
        }

    # Default: generate
    if not target_class or not evidence_refs:
        return {"status": "INVALID", "errors": ["target_class and evidence_refs required for generate mode"]}
    from geox_mcp.tools.petrophysics import geox_subsurface_generate_candidates as _impl

    return await _impl(
        target_class=target_class,
        evidence_refs=evidence_refs,
        realizations=realizations,
        gr_clean=gr_clean,
        gr_shale=gr_shale,
        vsh_method=vsh_method,
        matrix_density=matrix_density,
        fluid_density=fluid_density,
        sw_model=sw_model,
        rw=rw,
        archie_a=archie_a,
        archie_m=archie_m,
        archie_n=archie_n,
        vsh_cutoff=vsh_cutoff,
        phi_cutoff=phi_cutoff,
        sw_cutoff=sw_cutoff,
        rt_cutoff=rt_cutoff,
        zone_top_m=zone_top_m,
        zone_base_m=zone_base_m,
        basin_context=basin_context,
        canon9_profile=canon9_profile,
        target_depth_m=target_depth_m,
        cube_inline=cube_inline,
        use_synth_cube=use_synth_cube,
        lmr_inline=lmr_inline,
    )
