"""Earth Witness chat proxy tests — checklist §9 acceptance surface.

The MCP layer is stubbed to the REAL geox_observe pipeline (deterministic mock
backend), so proxy logic is tested against genuine tool behaviour — no live
:8081 dependency, no external vision calls (I8).
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import os
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import geox_observe_chat.server as srv
from geox_observe_chat.forbidden_scan import scan_reply
from tests.earth_bench.earthbench import tiny_png_b64


class InProcessMcp:
    """Calls the real geox_observe impl with the deterministic mock backend."""

    async def call_tool(self, name, arguments):
        assert name == "geox_observe"
        os.environ["GEOX_VISION_FORCE_MOCK"] = "1"
        os.environ["GEOX_VISION_MOCK_SCENARIO"] = os.environ.get("EW_TEST_SCENARIO", "limestone_outcrop")
        try:
            from geox_mcp.tools.earth_observe import geox_observe

            packet = geox_observe(**arguments)
        finally:
            os.environ.pop("GEOX_VISION_FORCE_MOCK", None)
            os.environ.pop("GEOX_VISION_MOCK_SCENARIO", None)
        return packet


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(srv, "_mcp", InProcessMcp())
    srv._rate.clear()
    return TestClient(srv.app)


def _jpeg_with_gps_tail() -> tuple[bytes, bytes]:
    """JPEG + trailing pseudo-EXIF GPS nonce. Returns (raw, cleaned_expected)."""
    img = Image.new("RGB", (16, 16), (120, 110, 90))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    raw = buf.getvalue() + b"\xff\xdaEXIFGPSNONCE1234567890"
    # replicate the server strip: decode pixels, re-encode
    clean_buf = io.BytesIO()
    im = Image.open(io.BytesIO(raw))
    clean = Image.new(im.mode, im.size)
    clean.putdata(list(im.getdata()))
    clean.save(clean_buf, format="JPEG", quality=92)
    return raw, clean_buf.getvalue()


def _jpeg_bytes(color: tuple[int, int, int] = (140, 120, 95), tail: bytes = b"") -> bytes:
    img = Image.new("RGB", (16, 16), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue() + tail


def _post(client, *, image=None, **form):
    if image is None:
        image = _jpeg_bytes()
    data = {
        "modality_hint": form.get("modality_hint", ""),
        "basin": form.get("basin", ""),
        "objective": form.get("objective", ""),
        "field_tests_json": form.get("field_tests_json", "{}"),
        "scale_json": form.get("scale_json", "{}"),
        "seismic_json": form.get("seismic_json", "{}"),
    }
    files = {"image": ("photo.jpg", image, "image/jpeg")}
    return client.post("/api/observe", data=data, files=files)


def test_basin_context_leaves_confidence_unchanged(client, monkeypatch):
    import base64 as b64

    png = b64.b64decode(tiny_png_b64().split(",", 1)[1])
    r1 = client.post(
        "/api/observe",
        data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("p.png", png, "image/png")},
    )
    r2 = client.post(
        "/api/observe",
        data={"modality_hint": "rock", "basin": "Sabah", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("p.png", png, "image/png")},
    )
    assert r1.status_code == r2.status_code == 200
    c1 = r1.json()["packet"]["epistemic"]["confidence"]
    c2 = r2.json()["packet"]["epistemic"]["confidence"]
    assert c1 == c2, "basin context must never inflate confidence (I7)"


def test_carbonate_without_acid_asks_for_hcl(client):
    r = _post(client, image=_jpeg_bytes(), modality_hint="rock")
    assert r.status_code == 200
    p = r.json()["packet"]
    assert p["epistemic"]["state"] == "INPUT_REQUIRED"
    reqs = [t["test_name"] for t in p["limitations"]["requested_human_tests"]]
    assert "dilute_hcl" in reqs


def test_fizz_powder_ranks_dolostone_first_and_stays_candidate(client):
    r = _post(client, image=_jpeg_bytes(), modality_hint="rock", field_tests_json='{"hcl": "weak_on_powder"}')
    assert r.status_code == 200
    p = r.json()["packet"]
    hyps = p["hypotheses"]
    assert hyps and "dolostone" in hyps[0]["label"].lower()
    # never an oracle: either still asking for tests or review-pending — never SEAL
    assert p["epistemic"]["state"] in ("INPUT_REQUIRED", "REVIEW_PENDING")
    assert p["epistemic"]["verdict"] != "SEAL"


def test_bright_spot_never_says_gas_and_requests_polarity(client, monkeypatch):
    monkeypatch.setenv("EW_TEST_SCENARIO", "seismic")
    r = _post(client, image=_jpeg_bytes((90, 110, 140)), modality_hint="seismic_display")
    assert r.status_code == 200
    p = r.json()["packet"]
    blob = " ".join(h["label"].lower() for h in p["hypotheses"])
    assert "gas" not in blob and "hydrocarbon" not in blob
    miss = " ".join(p["limitations"]["missing_metadata"]).lower()
    assert "polarity" in miss
    reqs = [t["test_name"] for t in p["limitations"]["requested_human_tests"]]
    assert "polarity_declaration" in reqs


def test_false_label_is_ocr_text_only(client, monkeypatch):
    monkeypatch.setenv("EW_TEST_SCENARIO", "seismic")
    r = _post(client, image=_jpeg_bytes((90, 110, 140)), modality_hint="seismic_display")
    p = r.json()["packet"]
    ocrs = " ".join(o["text"] for o in p["observations"]["ocr_text"])
    assert "Inline 1420" in ocrs
    ocr_words = {w.lower() for o in p["observations"]["ocr_text"] for w in o["text"].split() if len(w) > 4}
    for h in p["hypotheses"]:
        for s in h.get("supporting", []):
            assert str(s).lower() not in ocr_words, "OCR must never back an earth hypothesis"


def test_gps_stripped_and_no_disk_persistence(client, tmp_path, monkeypatch):
    raw, expected_clean = _jpeg_with_gps_tail()
    before = set(os.listdir("/tmp"))
    r = _post(client, image=raw, modality_hint="rock")
    assert r.status_code == 200
    p = r.json()["packet"]
    # hash recorded in provenance is of the CLEANED pixels, not the raw upload
    assert p["artifact"]["sha256"] == hashlib.sha256(expected_clean).hexdigest()
    assert p["artifact"]["sha256"] != hashlib.sha256(raw).hexdigest()
    # no new upload file left on disk
    time.sleep(0.1)
    after = set(os.listdir("/tmp"))
    new = {n for n in after - before if n.startswith(("photo", "upload", "tmp"))}
    assert not new, f"uploads must not persist: {new}"


def test_rate_limit_triggers_hold(client):
    ip = "testclient"
    srv._rate[ip] = [time.time()] * srv.PER_IP_MAX
    r = _post(client, image=_jpeg_bytes(), modality_hint="rock")
    assert r.status_code == 429
    assert r.json()["status"] == "HOLD"


def test_oversize_rejected(client):
    big = b"\x00" * (srv.MAX_BYTES + 1)
    r = _post(client, image=big, modality_hint="rock")
    assert r.status_code == 413


def test_malformed_upload_governed_415_not_500(client):
    """Garbage bytes and corrupt PDFs must be governed rejections, never unhandled 500s."""
    for payload, name, ctype in (
        (b"not-an-image-just-text-bytes", "x.bin", "application/octet-stream"),
        (b"%PDF-garbage-truncated", "x.pdf", "application/pdf"),
    ):
        r = client.post(
            "/api/observe",
            data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
            files={"image": (name, payload, ctype)},
        )
        assert r.status_code == 415, f"{name!r} returned {r.status_code}, expected governed 415"


def test_prune_states_bounded_memory(monkeypatch):
    """Expired keys are dropped once dicts exceed caps — memory bounded between restarts."""
    import geox_observe_chat.server as srv

    now = time.time()
    monkeypatch.setattr(srv, "_SESSION_CAP", 2)
    monkeypatch.setattr(srv, "_RATE_CAP", 2)
    srv._sessions.clear()
    srv._rate.clear()
    # 3 stale + 1 fresh in each dict → len > cap → prune removes stale, keeps fresh
    srv._sessions.update({f"old{i}": now - srv.SESSION_TTL - 1 for i in range(3)})
    srv._sessions["fresh"] = now
    srv._rate.update({f"old{i}": [now - srv.PER_IP_WINDOW - 1] for i in range(3)})
    srv._rate["fresh"] = [now]
    srv._prune_states(now)
    assert set(srv._sessions) == {"fresh"}
    assert set(srv._rate) == {"fresh"}
    # empty-window entries are pruned too — but only when the cap fires again (O(1) steady state)
    srv._rate["empty"] = []
    srv._rate["dead1"] = [now - srv.PER_IP_WINDOW - 1]
    srv._rate["dead2"] = [now - srv.PER_IP_WINDOW - 1]
    srv._prune_states(now + 1)
    assert "empty" not in srv._rate and "dead1" not in srv._rate and "dead2" not in srv._rate
    srv._sessions.clear()
    srv._rate.clear()


def test_spoofed_forwarded_header_ignored_for_direct_client(client):
    """B1: A direct (untrusted peer) request with spoofed XFF/CF headers cannot bypass rate limit."""
    srv._rate.clear()
    srv._rate["testclient"] = [time.time()] * srv.PER_IP_MAX
    r = client.post(
        "/api/observe",
        headers={"X-Forwarded-For": "198.51.100.77", "CF-Connecting-IP": "203.0.113.99"},
        data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("photo.jpg", _jpeg_bytes(), "image/jpeg")},
    )
    assert r.status_code == 429
    assert "198.51.100.77" not in srv._rate
    assert "203.0.113.99" not in srv._rate
    srv._rate.clear()


def test_trusted_proxy_uses_forwarded_client_ip(client, monkeypatch):
    """B1: Forwarded headers ARE used when the immediate peer is in TRUSTED_PROXIES."""
    monkeypatch.setattr(srv, "TRUSTED_PROXIES", frozenset({"testclient"}))
    srv._rate.clear()
    r1 = client.post(
        "/api/observe",
        headers={"CF-Connecting-IP": "198.51.100.10", "X-Forwarded-For": "198.51.100.10"},
        data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("photo.jpg", _jpeg_bytes(), "image/jpeg")},
    )
    r2 = client.post(
        "/api/observe",
        headers={"CF-Connecting-IP": "198.51.100.20", "X-Forwarded-For": "198.51.100.20"},
        data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("photo.jpg", _jpeg_bytes(), "image/jpeg")},
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert "198.51.100.10" in srv._rate and "198.51.100.20" in srv._rate
    srv._rate.clear()


async def test_slow_mcp_call_does_not_block_health(monkeypatch):
    """B2: Slow async MCP calls must not block GET /health on the event loop."""

    class SlowAsyncMcp:
        async def call_tool(self, name, arguments):
            await asyncio.sleep(0.4)
            return await InProcessMcp().call_tool(name, arguments)

    monkeypatch.setattr(srv, "_mcp", SlowAsyncMcp())
    srv._rate.clear()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=srv.app), base_url="http://test") as ac:
        slow_task = asyncio.create_task(
            ac.post(
                "/api/observe",
                data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
                files={"image": ("photo.jpg", _jpeg_bytes(), "image/jpeg")},
            )
        )
        await asyncio.sleep(0.05)
        t0 = time.monotonic()
        health_resp = await ac.get("/health")
        health_elapsed = time.monotonic() - t0
        obs_resp = await slow_task

    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"
    assert health_elapsed < 0.15, f"/health was blocked for {health_elapsed:.3f}s"
    assert obs_resp.status_code == 200


def test_vlm_prompt_includes_field_tests_second_and_excludes_basin(client, monkeypatch):
    """B3: Visual-only instruction comes first; field tests + non-basin context second; basin never sent."""
    from geox_core.earth_witness.vision_backend import DeterministicMockVisionBackend

    captured: dict[str, str] = {}
    orig_inspect = DeterministicMockVisionBackend.inspect_artifact

    def spy_inspect(self, image_bytes, mime_type, system_instruction, user_prompt, response_schema=None):
        captured["user_prompt"] = user_prompt
        return orig_inspect(self, image_bytes, mime_type, system_instruction, user_prompt, response_schema)

    monkeypatch.setattr(DeterministicMockVisionBackend, "inspect_artifact", spy_inspect)

    r = _post(
        client,
        modality_hint="rock",
        basin="Sabah",
        field_tests_json='{"hcl": "vigorous"}',
        scale_json='{"value": 300, "unit": "mm", "is_calibrated": true}',
    )
    assert r.status_code == 200
    prompt = captured["user_prompt"]
    idx_visual = prompt.index("from image pixels ONLY")
    idx_reported = prompt.index("User-Reported Field Tests & Acquisition Context")
    assert idx_visual < idx_reported
    assert "hcl: vigorous" in prompt
    assert "scale:" in prompt
    assert "Sabah" not in prompt
    assert "basin_profile" not in prompt


def test_seismic_with_polarity_and_domain_skips_redundant_input_required(client, monkeypatch):
    """B4: User-supplied polarity and domain satisfy seismic metadata requirements."""
    monkeypatch.setenv("EW_TEST_SCENARIO", "seismic")
    r = _post(
        client,
        image=_jpeg_bytes((90, 110, 140)),
        modality_hint="seismic_display",
        seismic_json='{"polarity": "SEG-normal", "domain": "time"}',
    )
    assert r.status_code == 200
    p = r.json()["packet"]
    miss = " ".join(p["limitations"]["missing_metadata"]).lower()
    assert "polarity" not in miss
    assert "domain declaration" not in miss
    reqs = [t["test_name"] for t in p["limitations"]["requested_human_tests"]]
    assert "polarity_declaration" not in reqs
    assert p["epistemic"]["state"] != "INPUT_REQUIRED"


def test_forbidden_scan_catches_observation_annotations(client):
    """B5: observations.annotations is scanned (not non-existent limitations.annotations)."""
    pkt = {
        "hypotheses": [{"hypothesis_id": "h1", "label": "Siliciclastic reflector", "falsifiers": []}],
        "observations": {"annotations": ["Confirmed gas pay horizon"], "visible_features": []},
    }
    res = scan_reply(pkt)
    assert not res["ok"]
    assert any(hit.startswith("annotation:gas pay") for hit in res["hits"])


def test_forbidden_scan_catches_visible_feature_description():
    """B5: visible_features[*].description is scanned for forbidden claims."""
    pkt = {
        "hypotheses": [{"hypothesis_id": "h1", "label": "Reflector", "falsifiers": []}],
        "observations": {
            "annotations": [],
            "visible_features": [
                {"feature_id": "f1", "description": "Direct commercial hydrocarbon indicator"}
            ],
        },
    }
    res = scan_reply(pkt)
    assert not res["ok"]
    assert any(hit.startswith("visible_feature:f1:description:commercial hydrocarbon") for hit in res["hits"])


def test_forbidden_scan_catches_hypothesis_falsifiers():
    """B5: hypotheses[*].falsifiers is scanned for forbidden claims."""
    pkt = {
        "hypotheses": [
            {
                "hypothesis_id": "h1",
                "label": "Acoustic anomaly",
                "falsifiers": ["Actually flowing oil proved on test"],
            }
        ],
        "observations": {"annotations": [], "visible_features": []},
    }
    res = scan_reply(pkt)
    assert not res["ok"]
    assert any(hit.startswith("hypothesis:h1:falsifier:flowing oil") for hit in res["hits"])


def _make_pdf_bytes(num_pages: int) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    for i in range(num_pages):
        page = doc.new_page(width=200, height=200)
        page.insert_text((20, 40), f"Page {i + 1}")
    data = doc.tobytes()
    doc.close()
    return data


def test_multipage_pdf_emits_explicit_warning(client):
    """B6: Multi-page PDF renders page 1 and warns explicitly that pages 2..N were not inspected."""
    pdf_bytes = _make_pdf_bytes(3)
    r = client.post(
        "/api/observe",
        data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("multi.pdf", pdf_bytes, "application/pdf")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["warnings"] and "only page 1 was processed" in body["warnings"][0]
    cant = body["packet"]["limitations"]["image_cannot_determine"]
    assert any("only page 1 was processed" in item for item in cant)


def test_single_page_pdf_has_no_multipage_warning(client):
    """B6: Single-page PDF emits no multi-page warning."""
    pdf_bytes = _make_pdf_bytes(1)
    r = client.post(
        "/api/observe",
        data={"modality_hint": "rock", "field_tests_json": "{}", "scale_json": "{}", "seismic_json": "{}"},
        files={"image": ("single.pdf", pdf_bytes, "application/pdf")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["warnings"] == []
    cant = body["packet"]["limitations"]["image_cannot_determine"]
    assert not any("Multi-page PDF" in item for item in cant)
