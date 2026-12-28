"""Failing-first tests for GEOX prospect decompose & screen honesty (Defect #2)."""
from __future__ import annotations

import asyncio
import inspect

import pytest

from geox_mcp.tools.prospect import geox_prospect_evaluate, pos_decompose
from geox_mcp.tools.prospect_unified import geox_prospect


def test_geox_prospect_exposes_five_chance_factors():
    sig = inspect.signature(geox_prospect)
    for name in ("source", "migration", "reservoir", "trap", "seal"):
        assert name in sig.parameters, f"Missing factor parameter on geox_prospect: {name}"


def test_pos_decompose_partial_returns_null_and_missing():
    res = pos_decompose(source=0.5)
    assert res["factors"]["source"] == 0.5
    for k in ("migration", "reservoir", "trap", "seal"):
        assert res["factors"][k] is None
    assert res["pos"] is None
    assert res["missing"] == ["migration", "reservoir", "trap", "seal"]
    assert res["complete"] is False


def test_pos_decompose_empty_returns_all_null():
    res = pos_decompose()
    assert res["pos"] is None
    assert len(res["missing"]) == 5
    assert all(v is None for v in res["factors"].values())


def test_pos_decompose_all_five_exact_math():
    res = pos_decompose(source=0.5, migration=0.8, reservoir=0.7, trap=0.6, seal=0.9)
    assert res["pos"] == 0.1512
    assert res["missing"] == []
    assert res["complete"] is True


def test_evaluate_decompose_unknown_factor_key_errors():
    env = asyncio.run(
        geox_prospect_evaluate(
            prospect_ref="TEST-UNK",
            mode="decompose",
            structural_map_inline={"chance_factors": {"source": 0.5, "bogus": 0.9}},
        )
    )
    art = env.get("primary_artifact", env)
    assert art.get("error_code") == "UNKNOWN_PARAMETER"
    assert env.get("execution_status") != "SUCCESS"


def test_screen_fake_evidence_ref_rejected_no_fake_pos():
    env = asyncio.run(
        geox_prospect_evaluate(
            prospect_ref="TEST-FAKE",
            mode="screen",
            evidence_refs=["nonexistent-fake-id-999"],
        )
    )
    art = env.get("primary_artifact", env)
    assert art.get("pos") is None
    assert art.get("stoiip_p50") is None
    assert art.get("error_code") == "EVIDENCE_REF_NOT_FOUND"
    assert env.get("execution_status") != "SUCCESS"


def test_screen_no_evidence_no_fake_pos():
    env = asyncio.run(
        geox_prospect_evaluate(
            prospect_ref="TEST-EMPTY",
            mode="screen",
            evidence_refs=[],
        )
    )
    art = env.get("primary_artifact", env)
    assert art.get("pos") is None
    assert art.get("stoiip_p50") is None
