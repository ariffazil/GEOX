"""Regression: geox_petrophysics(mode="well_curves") must honour archie_n.

Found 2026-12-13 (FI-002 MCP audit): Sw was computed with a fixed sqrt (n=2) so archie_n was silently ignored
while input_provenance still labelled it OBS. Oracle is the textbook Archie equation, independent of the tool:
    Sw = min(1, (a*Rw / (phi_e**m * Rt)) ** (1/n))
Synthetic single-value well; no registry/LAS side effects beyond the in-memory well_curves registry.
"""
from __future__ import annotations

import asyncio

import pytest

from geox_mcp.tools._helpers import _registry
from geox_mcp.tools.petrophysics_unified import geox_petrophysics


def _oracle(phi: float, rt: float, rw: float, a: float, m: float, n: float) -> float:
    return min(1.0, (a * rw / (phi**m * rt)) ** (1.0 / n))


def _find(obj, key):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                return v
            r = _find(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _find(v, key)
            if r is not None:
                return r
    return None


def _sw_mean(res: dict) -> float:
    sw = _find(res, "sw")
    if sw is None:
        sw = _find(res, "water_saturation")
    if isinstance(sw, dict):
        return float(sw["mean"])
    if isinstance(sw, list):
        return sum(sw) / len(sw)
    return float(sw)


def _run(phi: float, rt: float, rw: float, a: float, m: float, n: float) -> dict:
    rhob = 2.65 - phi * (2.65 - 1.0)  # Wyllie inverse with GR=gr_clean => Vsh=0 => phi_e == phi
    return asyncio.run(
        geox_petrophysics(
            mode="well_curves",
            well_id="SYNTH-ARCHIE-N-REGRESSION",
            curves={"GR": [15.0] * 3, "RHOB": [rhob] * 3, "NPHI": [phi] * 3, "RT": [rt] * 3},
            depth_m=[1000.0, 1001.0, 1002.0],
            rw=rw,
            archie_a=a,
            archie_m=m,
            archie_n=n,
        )
    )


@pytest.fixture(autouse=True)
def _clear_registry():
    _registry._well_curves_registry.clear()
    yield
    _registry._well_curves_registry.clear()


@pytest.mark.parametrize(
    "phi,rt,rw,a,m,n",
    [
        (0.20, 5.0, 0.05, 1, 2, 2),  # textbook
        (0.18, 10.0, 0.04, 1, 1.8, 2),  # m != 2
        (0.20, 5.0, 0.05, 1, 2, 3),  # n != 2  <- failed before the fix (tool 0.50, oracle 0.62996)
        (0.20, 5.0, 0.05, 1, 2, 1.5),  # n < 2
        (0.22, 8.0, 0.06, 0.62, 2.15, 2),  # Humble-style a, m
        (0.05, 1.0, 0.10, 1, 2, 2),  # Sw > 1 clipped
    ],
)
def test_sw_matches_independent_archie_oracle(phi, rt, rw, a, m, n):
    res = _run(phi, rt, rw, a, m, n)
    assert abs(_sw_mean(res) - _oracle(phi, rt, rw, a, m, n)) < 1e-3


@pytest.mark.parametrize("bad_n", [0, -1.0])
def test_non_positive_archie_n_is_rejected_not_silently_defaulted(bad_n):
    res = _run(0.20, 5.0, 0.05, 1, 2, bad_n)
    assert res.get("status") == "INVALID" or _find(res, "status") == "INVALID"
